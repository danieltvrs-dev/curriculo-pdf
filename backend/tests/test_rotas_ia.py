"""
Testes das rotas /ia e do service melhorador_ia.

Nenhum teste chama a API real do Gemini: as funcoes do service sao
trocadas por versoes falsas com monkeypatch, e no teste do service o
proprio cliente do SDK e substituido.
"""

from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.routers import ia as rotas_ia
from app.services import melhorador_ia

RESUMO = "Desenvolvedor Python com experiencia em APIs REST e testes automatizados."
DESCRICAO = "Criei endpoints com FastAPI."


@pytest.mark.parametrize(
    ("rota", "funcao", "corpo"),
    [
        ("/ia/melhorar-resumo", "melhorar_resumo", {"texto": RESUMO}),
        (
            "/ia/melhorar-descricao-experiencia",
            "melhorar_descricao_experiencia",
            {"texto": DESCRICAO, "contexto": "Estagio na Empresa X"},
        ),
        (
            "/ia/melhorar-descricao-projeto",
            "melhorar_descricao_projeto",
            {"texto": DESCRICAO},
        ),
    ],
)
def test_rotas_devolvem_o_texto_do_service(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    rota: str,
    funcao: str,
    corpo: dict[str, str],
) -> None:
    monkeypatch.setattr(rotas_ia, funcao, lambda **kwargs: "texto melhorado")

    resposta = client.post(rota, json=corpo)

    assert resposta.status_code == 200
    assert resposta.json() == {"texto": "texto melhorado"}


def test_resumo_curto_demais_retorna_422_sem_chamar_a_ia(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def nao_deveria_ser_chamada(**kwargs: Any) -> str:
        raise AssertionError("a IA nao deveria ser chamada")

    monkeypatch.setattr(rotas_ia, "melhorar_resumo", nao_deveria_ser_chamada)

    resposta = client.post("/ia/melhorar-resumo", json={"texto": "curto"})

    assert resposta.status_code == 422


@pytest.mark.parametrize(
    ("erro", "status_esperado"),
    [
        (RuntimeError("GOOGLE_API_KEY nao configurada"), 500),
        (Exception("API key not valid"), 500),
        (Exception("Quota exceeded for model"), 429),
        (Exception("Falha de rede qualquer"), 502),
    ],
)
def test_erros_da_ia_viram_status_http(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    erro: Exception,
    status_esperado: int,
) -> None:
    def falha(**kwargs: Any) -> str:
        raise erro

    monkeypatch.setattr(rotas_ia, "melhorar_resumo", falha)

    resposta = client.post("/ia/melhorar-resumo", json={"texto": RESUMO})

    assert resposta.status_code == status_esperado


class _ClienteGeminiFalso:
    """Imita o pedaco do genai.Client que o service usa e guarda o prompt."""

    def __init__(self, texto_resposta: str | None) -> None:
        self.prompts: list[str] = []
        self.models = SimpleNamespace(generate_content=self._gerar)
        self._texto = texto_resposta

    def _gerar(self, model: str, contents: str) -> SimpleNamespace:
        self.prompts.append(contents)
        return SimpleNamespace(text=self._texto)


def test_service_sem_chave_levanta_runtime_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    with pytest.raises(RuntimeError, match="GOOGLE_API_KEY"):
        melhorador_ia.melhorar_resumo(RESUMO)


def test_service_monta_prompt_e_limpa_resposta(monkeypatch: pytest.MonkeyPatch) -> None:
    falso = _ClienteGeminiFalso("  resumo reescrito \n")
    monkeypatch.setenv("GOOGLE_API_KEY", "chave-falsa")
    monkeypatch.setattr(melhorador_ia.genai, "Client", lambda api_key: falso)

    resultado = melhorador_ia.melhorar_descricao_experiencia(DESCRICAO, "Estagio X")

    assert resultado == "resumo reescrito"
    assert DESCRICAO in falso.prompts[0]
    assert "Estagio X" in falso.prompts[0]


def test_service_sem_contexto_usa_nao_informado(monkeypatch: pytest.MonkeyPatch) -> None:
    falso = _ClienteGeminiFalso("ok")
    monkeypatch.setenv("GOOGLE_API_KEY", "chave-falsa")
    monkeypatch.setattr(melhorador_ia.genai, "Client", lambda api_key: falso)

    melhorador_ia.melhorar_descricao_projeto(DESCRICAO)

    assert "nao informado" in falso.prompts[0]


def test_service_com_resposta_vazia_levanta_erro(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLE_API_KEY", "chave-falsa")
    monkeypatch.setattr(
        melhorador_ia.genai, "Client", lambda api_key: _ClienteGeminiFalso(None)
    )

    with pytest.raises(RuntimeError, match="Resposta vazia"):
        melhorador_ia.melhorar_resumo(RESUMO)
