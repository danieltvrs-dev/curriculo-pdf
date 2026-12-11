"""
Ferramentas que o LLM pode chamar durante a revisao do curriculo.

Sao funcoes Python comuns e deterministicas: nao chamam nenhuma IA. A ideia
do tool calling e justamente essa: o modelo decide QUANDO precisa de um dado,
mas o dado vem de codigo nosso, que e previsivel e testavel. Contar
caracteres ou comparar listas de palavras e trabalho para codigo, nao para
um modelo de linguagem.
"""

import re
import unicodedata
from collections import Counter
from typing import Any

from app.schemas import CurriculoEntrada

# Abaixo destes tamanhos a secao e considerada curta. Valores escolhidos
# olhando curriculos reais: um resumo com menos de 150 caracteres costuma
# ter uma frase so, e uma descricao de experiencia com menos de 80 nao
# explica o que a pessoa fez.
TAMANHO_MINIMO_RESUMO = 150
TAMANHO_MINIMO_DESCRICAO = 80
QUANTIDADE_MINIMA_HABILIDADES = 5

MAXIMO_PALAVRAS_CHAVE = 15

# Palavras muito comuns em descricoes de vaga que nao dizem nada sobre a
# competencia pedida. Comparadas ja sem acento.
_PALAVRAS_IGNORADAS = {
    "a", "ao", "aos", "as", "com", "como", "da", "das", "de", "do", "dos",
    "e", "em", "na", "nas", "no", "nos", "o", "os", "ou", "para", "pela",
    "pelo", "por", "que", "se", "sem", "sua", "seu", "um", "uma", "voce",
    "sera", "ser", "ter", "nosso", "nossa", "nossos", "nossas", "mais",
    "muito", "bem", "sobre", "entre", "ate", "tambem", "isso", "esta",
    "estar", "vaga", "vagas", "empresa", "time", "equipe", "pessoa",
    "candidato", "candidata", "buscamos", "procuramos", "requisitos",
    "desejavel", "desejaveis", "diferencial", "diferenciais", "atividades",
    "responsabilidades", "conhecimento", "conhecimentos", "experiencia",
    "experiencias", "area", "trabalhar", "atuar", "atuacao", "beneficios",
    "the", "and", "with", "for", "you", "our", "are", "will", "have",
}

# Mantem simbolos que fazem parte de nomes de tecnologia: c++, c#, node.js.
_PADRAO_TOKEN = re.compile(r"[a-z0-9][a-z0-9+#.]*")


def _normalizar(texto: str) -> str:
    """Minusculas e sem acento, para 'Programação' e 'programacao' baterem."""
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore")
    return sem_acento.decode("ascii").lower()


def analisar_secoes(curriculo: CurriculoEntrada) -> dict[str, Any]:
    """
    Aponta as secoes do curriculo que estao vazias ou curtas demais.

    Devolve uma lista com uma entrada por problema encontrado. Secoes sem
    problema nao aparecem, para a resposta ao modelo ficar enxuta.
    """
    problemas: list[dict[str, Any]] = []

    tamanho_resumo = len(curriculo.resumo_profissional)
    if tamanho_resumo < TAMANHO_MINIMO_RESUMO:
        problemas.append({
            "secao": "resumo_profissional",
            "situacao": "curta",
            "detalhe": f"{tamanho_resumo} caracteres, o ideal e pelo menos {TAMANHO_MINIMO_RESUMO}",
        })

    if not curriculo.experiencias:
        problemas.append({"secao": "experiencias", "situacao": "vazia"})
    for indice, experiencia in enumerate(curriculo.experiencias):
        tamanho = len(experiencia.descricao)
        if tamanho < TAMANHO_MINIMO_DESCRICAO:
            problemas.append({
                "secao": "experiencias",
                "indice": indice,
                "empresa": experiencia.empresa,
                "situacao": "curta",
                "detalhe": f"descricao com {tamanho} caracteres",
            })
        if not experiencia.tecnologias:
            problemas.append({
                "secao": "experiencias",
                "indice": indice,
                "empresa": experiencia.empresa,
                "situacao": "sem_tecnologias",
            })

    if len(curriculo.habilidades) < QUANTIDADE_MINIMA_HABILIDADES:
        problemas.append({
            "secao": "habilidades",
            "situacao": "curta",
            "detalhe": f"{len(curriculo.habilidades)} habilidades listadas",
        })

    for secao in ("projetos", "idiomas", "certificacoes"):
        if not getattr(curriculo, secao):
            problemas.append({"secao": secao, "situacao": "vazia"})

    return {"problemas": problemas}


def extrair_palavras_chave(texto_vaga: str) -> list[str]:
    """
    Extrai as palavras mais relevantes da descricao de uma vaga.

    Criterio simples e explicavel: tira palavras comuns e muito curtas e
    ordena pela frequencia no texto. Em empate, vale a ordem em que a
    palavra apareceu primeiro, para o resultado ser sempre o mesmo.
    """
    tokens = [
        token.rstrip(".")
        for token in _PADRAO_TOKEN.findall(_normalizar(texto_vaga))
    ]
    relevantes = [
        token
        for token in tokens
        if len(token) >= 2
        and token not in _PALAVRAS_IGNORADAS
        and not token.isdigit()
    ]

    contagem = Counter(relevantes)
    primeira_posicao = {token: relevantes.index(token) for token in contagem}
    ordenadas = sorted(contagem, key=lambda t: (-contagem[t], primeira_posicao[t]))
    return ordenadas[:MAXIMO_PALAVRAS_CHAVE]


def comparar_com_curriculo(
    palavras_chave: list[str], curriculo: CurriculoEntrada
) -> dict[str, list[str]]:
    """Separa as palavras-chave da vaga entre presentes e ausentes no curriculo."""
    partes = [
        curriculo.resumo_profissional,
        " ".join(curriculo.habilidades),
        *(e.descricao + " " + " ".join(e.tecnologias) for e in curriculo.experiencias),
        *(p.descricao + " " + " ".join(p.tecnologias) for p in curriculo.projetos),
        *(c.nome for c in curriculo.certificacoes),
    ]
    tokens_curriculo = {
        token.rstrip(".") for token in _PADRAO_TOKEN.findall(_normalizar(" ".join(partes)))
    }

    presentes = [p for p in palavras_chave if p in tokens_curriculo]
    ausentes = [p for p in palavras_chave if p not in tokens_curriculo]
    return {"presentes_no_curriculo": presentes, "ausentes_no_curriculo": ausentes}
