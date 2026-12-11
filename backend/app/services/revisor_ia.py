"""
Revisao do curriculo com LLM e tool calling.

Fluxo de uma revisao:

1. Abre uma conversa com o modelo, passando as instrucoes e a descricao
   das ferramentas disponiveis.
2. Envia o curriculo (e a vaga, se houver).
3. Se o modelo pedir ferramentas, executa cada uma aqui no Python e manda
   os resultados de volta. Repete enquanto ele pedir, ate MAXIMO_RODADAS.
4. Quando o modelo responde em texto, valida esse texto como JSON no
   formato RevisaoModelo e devolve.
"""

import json
from collections.abc import Callable
from typing import Any

from pydantic import ValidationError

from app.schemas.curriculo import CurriculoEntrada
from app.schemas.revisao import RevisaoModelo, RevisaoSaida
from app.services.ferramentas_revisao import (
    analisar_secoes,
    comparar_com_curriculo,
    extrair_palavras_chave,
)
from app.services.llm import (
    ChamadaFerramenta,
    ClienteLLM,
    DefinicaoFerramenta,
    ErroLLM,
    ResultadoFerramenta,
)

# Limite de idas e voltas com o modelo. Sem ele, um modelo que insiste em
# chamar ferramentas prenderia a requisicao (e gastaria cota) para sempre.
MAXIMO_RODADAS = 5


class RespostaInvalidaLLM(ErroLLM):
    """O modelo respondeu, mas fora do formato combinado."""


INSTRUCAO_SISTEMA = """\
Voce revisa curriculos brasileiros de tecnologia e sugere melhorias curtas e \
praticas no resumo profissional e nas descricoes de experiencia.

Como trabalhar:
- Chame analisar_secoes antes de sugerir qualquer coisa, para saber quais \
secoes estao vazias ou curtas.
- Se houver descricao de vaga, chame extrair_palavras_chave com o texto da \
vaga e use o resultado para apontar palavras-chave que faltam no curriculo.
- Nao invente experiencias, tecnologias, numeros ou resultados. Sugira o que \
a pessoa pode detalhar, sem escrever por ela fatos que voce nao conhece.
- No maximo 3 sugestoes para o resumo e 2 por experiencia, cada uma com uma \
ou duas frases, em portugues.

Resposta final: APENAS um objeto JSON, sem Markdown e sem texto em volta, \
neste formato:
{"sugestoes_resumo": ["..."],
 "sugestoes_experiencias": [{"indice": 0, "empresa": "...", "sugestao": "..."}],
 "palavras_chave_ausentes": ["..."]}
"indice" e a posicao da experiencia na lista recebida, comecando em 0. \
Sem vaga, devolva palavras_chave_ausentes vazio.\
"""


# ---------------------------------------------------------------------------
# Ferramentas expostas ao modelo
# ---------------------------------------------------------------------------

Executor = Callable[[dict[str, Any], CurriculoEntrada], dict[str, Any]]


def _executar_analisar_secoes(
    argumentos: dict[str, Any], curriculo: CurriculoEntrada
) -> dict[str, Any]:
    # O curriculo vem da requisicao, nao do modelo: ele nao precisa (nem
    # deve) reenviar os dados, o que evita que altere algo no caminho.
    return analisar_secoes(curriculo)


def _executar_extrair_palavras_chave(
    argumentos: dict[str, Any], curriculo: CurriculoEntrada
) -> dict[str, Any]:
    texto_vaga = argumentos.get("texto_vaga")
    if not isinstance(texto_vaga, str) or not texto_vaga.strip():
        return {"erro": "Informe texto_vaga com a descricao da vaga."}
    palavras = extrair_palavras_chave(texto_vaga)
    return {"palavras_chave": palavras, **comparar_com_curriculo(palavras, curriculo)}


ANALISAR_SECOES = DefinicaoFerramenta(
    nome="analisar_secoes",
    descricao=(
        "Analisa o curriculo enviado e lista as secoes vazias ou curtas demais, "
        "como resumo curto, experiencia sem descricao ou poucas habilidades."
    ),
    parametros={"type": "object", "properties": {}},
)

EXTRAIR_PALAVRAS_CHAVE = DefinicaoFerramenta(
    nome="extrair_palavras_chave",
    descricao=(
        "Extrai as palavras-chave de uma descricao de vaga e informa quais "
        "aparecem e quais faltam no curriculo."
    ),
    parametros={
        "type": "object",
        "properties": {
            "texto_vaga": {"type": "string", "description": "Texto completo da vaga"},
        },
        "required": ["texto_vaga"],
    },
)

FERRAMENTAS: dict[str, tuple[DefinicaoFerramenta, Executor]] = {
    ANALISAR_SECOES.nome: (ANALISAR_SECOES, _executar_analisar_secoes),
    EXTRAIR_PALAVRAS_CHAVE.nome: (EXTRAIR_PALAVRAS_CHAVE, _executar_extrair_palavras_chave),
}


def executar_ferramenta(
    chamada: ChamadaFerramenta, curriculo: CurriculoEntrada
) -> dict[str, Any]:
    """
    Executa a ferramenta pedida pelo modelo.

    Nome desconhecido nao derruba a revisao: o erro volta para o modelo como
    resultado, e ele tem a chance de corrigir na proxima rodada.
    """
    registro = FERRAMENTAS.get(chamada.nome)
    if registro is None:
        return {"erro": f"Ferramenta desconhecida: {chamada.nome}"}
    _, executor = registro
    return executor(chamada.argumentos, curriculo)


# ---------------------------------------------------------------------------
# Loop de tool calling
# ---------------------------------------------------------------------------


def _montar_mensagem(curriculo: CurriculoEntrada, texto_vaga: str | None) -> str:
    # Dados pessoais (email, telefone, links) ficam de fora: nao ajudam
    # na revisao e nao ha motivo para mandar ao provedor do LLM.
    dados = curriculo.model_dump(mode="json", exclude={"dados_pessoais"})
    mensagem = "Revise este curriculo:\n" + json.dumps(dados, ensure_ascii=False)
    if texto_vaga:
        mensagem += "\n\nDescricao da vaga:\n" + texto_vaga
    else:
        mensagem += "\n\nNao ha descricao de vaga."
    return mensagem


def _interpretar_resposta(texto: str | None) -> RevisaoModelo:
    if not texto:
        raise RespostaInvalidaLLM("O modelo nao devolveu texto na resposta final.")

    # Mesmo pedindo JSON puro, modelos as vezes cercam a resposta com ```json.
    limpo = texto.strip().removeprefix("```json").removeprefix("```").removesuffix("```")
    try:
        return RevisaoModelo.model_validate(json.loads(limpo))
    except (json.JSONDecodeError, ValidationError) as e:
        raise RespostaInvalidaLLM(f"Resposta do modelo fora do formato: {e}") from e


def revisar_curriculo(
    cliente: ClienteLLM, curriculo: CurriculoEntrada, texto_vaga: str | None = None
) -> RevisaoSaida:
    # Sem vaga, a ferramenta de palavras-chave nao tem o que fazer:
    # nem oferecemos, para o modelo nao tentar usa-la.
    ferramentas = [ANALISAR_SECOES]
    if texto_vaga:
        ferramentas.append(EXTRAIR_PALAVRAS_CHAVE)

    conversa = cliente.iniciar_conversa(INSTRUCAO_SISTEMA, ferramentas)
    resposta = conversa.enviar_mensagem(_montar_mensagem(curriculo, texto_vaga))
    ferramentas_usadas: list[str] = []
    rodadas = 0

    # Enquanto o modelo pedir ferramentas, executa e devolve os resultados.
    while resposta.chamadas:
        if rodadas == MAXIMO_RODADAS:
            raise ErroLLM(f"O modelo nao concluiu a revisao em {MAXIMO_RODADAS} rodadas.")
        rodadas += 1

        resultados = [
            ResultadoFerramenta(chamada=c, resultado=executar_ferramenta(c, curriculo))
            for c in resposta.chamadas
        ]
        ferramentas_usadas.extend(c.nome for c in resposta.chamadas)
        resposta = conversa.enviar_resultados(resultados)

    revisao = _interpretar_resposta(resposta.texto)
    # Descarta sugestao apontando para uma experiencia que nao existe.
    validas = [
        s for s in revisao.sugestoes_experiencias if s.indice < len(curriculo.experiencias)
    ]
    return RevisaoSaida(
        sugestoes_resumo=revisao.sugestoes_resumo,
        sugestoes_experiencias=validas,
        palavras_chave_ausentes=revisao.palavras_chave_ausentes,
        ferramentas_usadas=ferramentas_usadas,
    )
