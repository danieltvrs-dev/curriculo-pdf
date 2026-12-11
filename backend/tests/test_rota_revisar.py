"""
Testes da rota POST /curriculos/revisar.

O cliente do LLM e trocado pelo ClienteLLMFalso com dependency_overrides,
do mesmo jeito que o conftest troca o banco. Nenhum teste chama a API real.
"""

from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.llm import (
    ClienteLLM,
    ErroLLM,
    LimiteDeUsoLLM,
    RespostaLLM,
    obter_cliente_llm,
)
from tests.llm_falso import REVISAO_EXEMPLO, ClienteLLMFalso, pede_ferramenta, responde_json

URL = "/curriculos/revisar"


@pytest.fixture
def usar_llm(client: TestClient) -> Iterator[Callable[[ClienteLLM], None]]:
    """Permite ao teste escolher qual cliente LLM a rota vai receber."""

    def _usar(cliente: ClienteLLM) -> None:
        app.dependency_overrides[obter_cliente_llm] = lambda: cliente

    yield _usar
    app.dependency_overrides.pop(obter_cliente_llm, None)


def test_revisa_curriculo_usando_as_ferramentas(
    client: TestClient,
    usar_llm: Callable[[ClienteLLM], None],
    dados_curriculo: dict[str, Any],
) -> None:
    vaga = "Backend com Python, FastAPI e Docker"
    usar_llm(ClienteLLMFalso([
        pede_ferramenta("analisar_secoes"),
        pede_ferramenta("extrair_palavras_chave", texto_vaga=vaga),
        responde_json(REVISAO_EXEMPLO),
    ]))

    resposta = client.post(URL, json={"curriculo": dados_curriculo, "texto_vaga": vaga})

    assert resposta.status_code == 200
    assert resposta.json() == {
        **REVISAO_EXEMPLO,
        "ferramentas_usadas": ["analisar_secoes", "extrair_palavras_chave"],
    }


def test_texto_vaga_e_opcional(
    client: TestClient,
    usar_llm: Callable[[ClienteLLM], None],
    dados_curriculo: dict[str, Any],
) -> None:
    usar_llm(ClienteLLMFalso([responde_json(REVISAO_EXEMPLO)]))

    resposta = client.post(URL, json={"curriculo": dados_curriculo})

    assert resposta.status_code == 200


def test_curriculo_invalido_retorna_422(
    client: TestClient,
    usar_llm: Callable[[ClienteLLM], None],
    dados_curriculo: dict[str, Any],
) -> None:
    usar_llm(ClienteLLMFalso([]))
    del dados_curriculo["formacoes"]

    resposta = client.post(URL, json={"curriculo": dados_curriculo})

    assert resposta.status_code == 422


def test_vaga_longa_demais_retorna_422(
    client: TestClient,
    usar_llm: Callable[[ClienteLLM], None],
    dados_curriculo: dict[str, Any],
) -> None:
    usar_llm(ClienteLLMFalso([]))

    resposta = client.post(
        URL, json={"curriculo": dados_curriculo, "texto_vaga": "x" * 5001}
    )

    assert resposta.status_code == 422


def test_sem_chave_da_api_retorna_503(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, dados_curriculo: dict[str, Any]
) -> None:
    # Sem override: a rota usa o obter_cliente_llm de verdade.
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    resposta = client.post(URL, json={"curriculo": dados_curriculo})

    assert resposta.status_code == 503
    assert "chave da API" in resposta.json()["detail"]


class _ClienteQueFalha:
    def __init__(self, erro: Exception) -> None:
        self._erro = erro

    def iniciar_conversa(self, *args: Any) -> Any:
        raise self._erro


@pytest.mark.parametrize(
    ("cliente", "status_esperado"),
    [
        (_ClienteQueFalha(LimiteDeUsoLLM("cota")), 429),
        (_ClienteQueFalha(ErroLLM("rede")), 502),
        (ClienteLLMFalso([RespostaLLM(texto="isso nao e json")]), 502),
    ],
)
def test_falhas_da_ia_viram_status_http(
    client: TestClient,
    usar_llm: Callable[[ClienteLLM], None],
    dados_curriculo: dict[str, Any],
    cliente: ClienteLLM,
    status_esperado: int,
) -> None:
    usar_llm(cliente)

    resposta = client.post(URL, json={"curriculo": dados_curriculo})

    assert resposta.status_code == status_esperado
    assert "detail" in resposta.json()
