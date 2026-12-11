"""
Camada de acesso ao LLM.

O resto do codigo conversa com o modelo so por meio dos tipos e protocolos
deste arquivo: ClienteLLM, ConversaLLM, RespostaLLM e companhia. Nada fora
daqui importa o SDK do Gemini. Isso permite duas coisas:

- trocar de provedor escrevendo so uma nova implementacao destes protocolos;
- testar o loop de tool calling com um cliente falso, sem chamar API nenhuma.

Configuracao via .env:
- GOOGLE_API_KEY: chave do Google AI Studio
- GEMINI_MODEL: modelo (padrao gemini-2.5-flash)
"""

import os
from dataclasses import dataclass, field
from typing import Any, Protocol

from google import genai
from google.genai import errors, types

_MODELO_PADRAO = "gemini-2.5-flash"


# ---------------------------------------------------------------------------
# Erros
# ---------------------------------------------------------------------------


class ErroLLM(Exception):
    """Falha ao conversar com o modelo (rede, resposta invalida, etc)."""


class LLMNaoConfigurado(ErroLLM):
    """A chave da API nao esta no ambiente."""


class LimiteDeUsoLLM(ErroLLM):
    """O provedor recusou por cota ou excesso de requisicoes."""


# ---------------------------------------------------------------------------
# Tipos neutros, que nao dependem de provedor
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DefinicaoFerramenta:
    """Como a ferramenta e descrita para o modelo: nome, para que serve e parametros."""

    nome: str
    descricao: str
    parametros: dict[str, Any]  # JSON Schema dos argumentos


@dataclass(frozen=True)
class ChamadaFerramenta:
    """Pedido do modelo para executar uma ferramenta."""

    nome: str
    argumentos: dict[str, Any]
    id: str | None = None


@dataclass(frozen=True)
class ResultadoFerramenta:
    """O que a ferramenta devolveu, para ser mandado de volta ao modelo."""

    chamada: ChamadaFerramenta
    resultado: dict[str, Any]


@dataclass(frozen=True)
class RespostaLLM:
    """
    Uma rodada de resposta do modelo.

    Ou o modelo pede ferramentas (chamadas preenchido), ou responde em
    texto. Quando nao ha chamadas, o texto e a resposta final.
    """

    texto: str | None = None
    chamadas: list[ChamadaFerramenta] = field(default_factory=list)


class ConversaLLM(Protocol):
    """Uma conversa em andamento: guarda o historico entre as rodadas."""

    def enviar_mensagem(self, texto: str) -> RespostaLLM: ...

    def enviar_resultados(self, resultados: list[ResultadoFerramenta]) -> RespostaLLM: ...


class ClienteLLM(Protocol):
    """Ponto de entrada: abre uma conversa ja com instrucoes e ferramentas."""

    def iniciar_conversa(
        self, instrucao_sistema: str, ferramentas: list[DefinicaoFerramenta]
    ) -> ConversaLLM: ...


# ---------------------------------------------------------------------------
# Implementacao com o Google Gemini
# ---------------------------------------------------------------------------


class ConversaGemini:
    def __init__(
        self, cliente: genai.Client, modelo: str, config: types.GenerateContentConfig
    ) -> None:
        self._cliente = cliente
        self._modelo = modelo
        self._config = config
        self._historico: list[types.Content] = []

    def enviar_mensagem(self, texto: str) -> RespostaLLM:
        self._historico.append(
            types.Content(role="user", parts=[types.Part.from_text(text=texto)])
        )
        return self._gerar()

    def enviar_resultados(self, resultados: list[ResultadoFerramenta]) -> RespostaLLM:
        partes = [
            types.Part.from_function_response(
                name=r.chamada.nome, response=r.resultado, id=r.chamada.id
            )
            for r in resultados
        ]
        self._historico.append(types.Content(role="user", parts=partes))
        return self._gerar()

    def _gerar(self) -> RespostaLLM:
        try:
            resposta = self._cliente.models.generate_content(
                model=self._modelo, contents=self._historico, config=self._config
            )
        except errors.APIError as e:
            if e.code == 429:
                raise LimiteDeUsoLLM("Limite de uso da IA atingido.") from e
            raise ErroLLM(f"Erro na API do Gemini: {e.message}") from e

        # O conteudo da resposta volta inteiro para o historico: no Gemini 2.5
        # ele carrega a "assinatura" do raciocinio do modelo, que precisa ser
        # reenviada junto com o resultado das ferramentas.
        if resposta.candidates and resposta.candidates[0].content:
            self._historico.append(resposta.candidates[0].content)

        chamadas = [
            ChamadaFerramenta(nome=c.name or "", argumentos=dict(c.args or {}), id=c.id)
            for c in (resposta.function_calls or [])
        ]
        texto = None if chamadas else resposta.text
        return RespostaLLM(texto=texto, chamadas=chamadas)


class ClienteGemini:
    def __init__(self, chave_api: str, modelo: str = _MODELO_PADRAO) -> None:
        self._cliente = genai.Client(api_key=chave_api)
        self._modelo = modelo

    def iniciar_conversa(
        self, instrucao_sistema: str, ferramentas: list[DefinicaoFerramenta]
    ) -> ConversaGemini:
        declaracoes = [
            types.FunctionDeclaration(
                name=f.nome, description=f.descricao, parameters_json_schema=f.parametros
            )
            for f in ferramentas
        ]
        config = types.GenerateContentConfig(
            system_instruction=instrucao_sistema,
            tools=[types.Tool(function_declarations=declaracoes)],
            # O SDK consegue executar as funcoes sozinho, mas desligamos isso:
            # o loop fica explicito no nosso codigo, onde da para testar e
            # controlar quantas rodadas o modelo pode fazer.
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )
        return ConversaGemini(self._cliente, self._modelo, config)


def obter_cliente_llm() -> ClienteLLM:
    """
    Dependencia do FastAPI que entrega o cliente configurado.

    Nos testes ela e trocada por um cliente falso via dependency_overrides.
    """
    chave = os.getenv("GOOGLE_API_KEY")
    if not chave:
        raise LLMNaoConfigurado(
            "GOOGLE_API_KEY nao configurada. Veja backend/.env.example."
        )
    return ClienteGemini(chave, os.getenv("GEMINI_MODEL", _MODELO_PADRAO))
