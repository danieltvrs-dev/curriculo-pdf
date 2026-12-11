"""
Testes da implementacao Gemini da camada de LLM.

O genai.Client e trocado por um objeto falso que devolve respostas montadas
com os proprios tipos do SDK. Assim da para conferir como o historico da
conversa e montado sem chamar a API de verdade.
"""

from typing import Any

import pytest
from google.genai import errors, types

from app.services import llm
from app.services.llm import (
    ChamadaFerramenta,
    ClienteGemini,
    DefinicaoFerramenta,
    ErroLLM,
    LimiteDeUsoLLM,
    LLMNaoConfigurado,
    ResultadoFerramenta,
    obter_cliente_llm,
)

FERRAMENTA = DefinicaoFerramenta(
    nome="analisar_secoes",
    descricao="Analisa as secoes",
    parametros={"type": "object", "properties": {}},
)


def _resposta_com_chamada() -> types.GenerateContentResponse:
    chamada = types.FunctionCall(name="analisar_secoes", args={}, id="chamada-1")
    conteudo = types.Content(role="model", parts=[types.Part(function_call=chamada)])
    return types.GenerateContentResponse(candidates=[types.Candidate(content=conteudo)])


def _resposta_com_texto(texto: str) -> types.GenerateContentResponse:
    conteudo = types.Content(role="model", parts=[types.Part.from_text(text=texto)])
    return types.GenerateContentResponse(candidates=[types.Candidate(content=conteudo)])


class _ModelosFalsos:
    """Imita client.models: devolve as respostas da fila e guarda cada pedido."""

    def __init__(self, respostas: list[Any]) -> None:
        self._respostas = respostas
        self.pedidos: list[dict[str, Any]] = []

    def generate_content(self, **kwargs: Any) -> types.GenerateContentResponse:
        # Copia a lista: o historico real continua crescendo depois do pedido.
        self.pedidos.append({**kwargs, "contents": list(kwargs["contents"])})
        resposta = self._respostas.pop(0)
        if isinstance(resposta, Exception):
            raise resposta
        return resposta


@pytest.fixture
def modelos(monkeypatch: pytest.MonkeyPatch) -> _ModelosFalsos:
    falsos = _ModelosFalsos([])

    class _ClienteFalso:
        def __init__(self, api_key: str) -> None:
            self.models = falsos

    monkeypatch.setattr(llm.genai, "Client", _ClienteFalso)
    return falsos


def test_configura_ferramentas_e_desliga_execucao_automatica(
    modelos: _ModelosFalsos,
) -> None:
    modelos._respostas.append(_resposta_com_texto("ok"))

    conversa = ClienteGemini("chave", "modelo-x").iniciar_conversa("instrucao", [FERRAMENTA])
    conversa.enviar_mensagem("oi")

    pedido = modelos.pedidos[0]
    config: types.GenerateContentConfig = pedido["config"]
    assert pedido["model"] == "modelo-x"
    assert config.system_instruction == "instrucao"
    assert config.tools[0].function_declarations[0].name == "analisar_secoes"
    assert config.automatic_function_calling.disable is True


def test_converte_chamada_de_ferramenta_e_devolve_resultado(
    modelos: _ModelosFalsos,
) -> None:
    modelos._respostas.extend([_resposta_com_chamada(), _resposta_com_texto("final")])
    conversa = ClienteGemini("chave").iniciar_conversa("instrucao", [FERRAMENTA])

    primeira = conversa.enviar_mensagem("revise")
    assert primeira.texto is None
    assert primeira.chamadas == [
        ChamadaFerramenta(nome="analisar_secoes", argumentos={}, id="chamada-1")
    ]

    resultado = ResultadoFerramenta(chamada=primeira.chamadas[0], resultado={"problemas": []})
    segunda = conversa.enviar_resultados([resultado])

    assert segunda.texto == "final"
    assert segunda.chamadas == []
    # Segundo pedido: mensagem do usuario, chamada do modelo e resposta da ferramenta.
    historico = modelos.pedidos[1]["contents"]
    assert [c.role for c in historico] == ["user", "model", "user"]
    resposta_ferramenta = historico[2].parts[0].function_response
    assert resposta_ferramenta.name == "analisar_secoes"
    assert resposta_ferramenta.id == "chamada-1"
    assert resposta_ferramenta.response == {"problemas": []}


@pytest.mark.parametrize(
    ("codigo", "erro_esperado"),
    [(429, LimiteDeUsoLLM), (500, ErroLLM), (400, ErroLLM)],
)
def test_erros_da_api_viram_erros_da_camada(
    modelos: _ModelosFalsos, codigo: int, erro_esperado: type[ErroLLM]
) -> None:
    modelos._respostas.append(
        errors.APIError(codigo, {"error": {"message": "falhou", "status": "X"}})
    )
    conversa = ClienteGemini("chave").iniciar_conversa("instrucao", [FERRAMENTA])

    with pytest.raises(erro_esperado):
        conversa.enviar_mensagem("oi")


def test_obter_cliente_sem_chave_levanta_erro(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    with pytest.raises(LLMNaoConfigurado):
        obter_cliente_llm()


def test_obter_cliente_com_chave(
    monkeypatch: pytest.MonkeyPatch, modelos: _ModelosFalsos
) -> None:
    monkeypatch.setenv("GOOGLE_API_KEY", "chave-falsa")

    assert isinstance(obter_cliente_llm(), ClienteGemini)
