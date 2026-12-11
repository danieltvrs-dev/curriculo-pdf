"""Testes da rota publica POST /curriculos e das rotas basicas do app."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.routers.curriculo import _slug_arquivo


def test_raiz_responde(client: TestClient) -> None:
    resposta = client.get("/")

    assert resposta.status_code == 200
    assert "mensagem" in resposta.json()


def test_saude_com_banco_ok(client: TestClient) -> None:
    resposta = client.get("/saude")

    assert resposta.status_code == 200
    assert resposta.json() == {"status": "ok", "banco": "ok"}


def test_gera_pdf_com_payload_valido(
    client: TestClient, dados_curriculo: dict[str, Any]
) -> None:
    resposta = client.post("/curriculos", json=dados_curriculo)

    assert resposta.status_code == 200
    assert resposta.headers["content-type"] == "application/pdf"
    assert resposta.content.startswith(b"%PDF")
    assert (
        resposta.headers["content-disposition"]
        == 'attachment; filename="curriculo_maria_joao_da_silva.pdf"'
    )


def test_payload_sem_campo_obrigatorio_retorna_422(
    client: TestClient, dados_curriculo: dict[str, Any]
) -> None:
    del dados_curriculo["resumo_profissional"]

    resposta = client.post("/curriculos", json=dados_curriculo)

    assert resposta.status_code == 422
    campos = [erro["loc"][-1] for erro in resposta.json()["detail"]]
    assert "resumo_profissional" in campos


def test_payload_com_email_invalido_retorna_422(
    client: TestClient, dados_curriculo: dict[str, Any]
) -> None:
    dados_curriculo["dados_pessoais"]["email"] = "invalido"

    resposta = client.post("/curriculos", json=dados_curriculo)

    assert resposta.status_code == 422


def test_corpo_vazio_retorna_422(client: TestClient) -> None:
    assert client.post("/curriculos", json={}).status_code == 422


@pytest.mark.parametrize(
    ("nome", "esperado"),
    [
        ("Joao Conceicao", "joao_conceicao"),
        ("  José   da  Silva ", "jose_da_silva"),
        ("Ana-Maria O'Neil", "anamaria_oneil"),
        ("!!!", "curriculo"),
    ],
)
def test_slug_do_nome_do_arquivo(nome: str, esperado: str) -> None:
    assert _slug_arquivo(nome) == esperado
