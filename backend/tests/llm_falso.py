"""
Cliente LLM falso para os testes.

Implementa os mesmos protocolos de app.services.llm, mas em vez de chamar
um modelo devolve respostas roteirizadas, uma por rodada, e guarda tudo o
que recebeu para o teste conferir depois.
"""

import json
from typing import Any

from app.services.llm import (
    ChamadaFerramenta,
    DefinicaoFerramenta,
    RespostaLLM,
    ResultadoFerramenta,
)


class ConversaFalsa:
    def __init__(self, respostas: list[RespostaLLM]) -> None:
        self._respostas = respostas
        self.mensagens: list[str] = []
        self.resultados_recebidos: list[ResultadoFerramenta] = []

    def enviar_mensagem(self, texto: str) -> RespostaLLM:
        self.mensagens.append(texto)
        return self._proxima()

    def enviar_resultados(self, resultados: list[ResultadoFerramenta]) -> RespostaLLM:
        self.resultados_recebidos.extend(resultados)
        return self._proxima()

    def _proxima(self) -> RespostaLLM:
        if not self._respostas:
            raise AssertionError("O loop pediu mais rodadas do que o roteiro previa.")
        return self._respostas.pop(0)


class ClienteLLMFalso:
    def __init__(self, respostas: list[RespostaLLM]) -> None:
        self.conversa = ConversaFalsa(respostas)
        self.instrucao: str | None = None
        self.ferramentas: list[DefinicaoFerramenta] = []

    def iniciar_conversa(
        self, instrucao_sistema: str, ferramentas: list[DefinicaoFerramenta]
    ) -> ConversaFalsa:
        self.instrucao = instrucao_sistema
        self.ferramentas = ferramentas
        return self.conversa


def pede_ferramenta(nome: str, **argumentos: Any) -> RespostaLLM:
    return RespostaLLM(chamadas=[ChamadaFerramenta(nome=nome, argumentos=argumentos, id=nome)])


def responde_json(conteudo: dict[str, Any]) -> RespostaLLM:
    return RespostaLLM(texto=json.dumps(conteudo, ensure_ascii=False))


REVISAO_EXEMPLO: dict[str, Any] = {
    "sugestoes_resumo": ["Cite o tipo de sistema em que voce trabalhou com FastAPI."],
    "sugestoes_experiencias": [
        {"indice": 0, "empresa": "Empresa Exemplo", "sugestao": "Diga quais endpoints criou."}
    ],
    "palavras_chave_ausentes": ["docker"],
}
