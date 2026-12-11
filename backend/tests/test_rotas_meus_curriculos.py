"""Testes do CRUD de curriculos salvos (/meus-curriculos), que exige JWT."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.services.templates import NOMES_VALIDOS
from tests.conftest import criar_usuario_e_logar


def _salvar(
    client: TestClient,
    cabecalho: dict[str, str],
    dados: dict[str, Any],
    nome: str = "CV Backend",
) -> int:
    resposta = client.post(
        "/meus-curriculos", json={"nome": nome, "dados": dados}, headers=cabecalho
    )
    assert resposta.status_code == 201
    return resposta.json()["id"]


def test_rotas_exigem_autenticacao(client: TestClient) -> None:
    assert client.get("/meus-curriculos").status_code == 401
    assert client.get("/meus-curriculos/1").status_code == 401
    assert client.delete("/meus-curriculos/1").status_code == 401


def test_lista_comeca_vazia(client: TestClient, cabecalho_auth: dict[str, str]) -> None:
    resposta = client.get("/meus-curriculos", headers=cabecalho_auth)

    assert resposta.status_code == 200
    assert resposta.json() == []


def test_cria_e_detalha_curriculo(
    client: TestClient, cabecalho_auth: dict[str, str], dados_curriculo: dict[str, Any]
) -> None:
    curriculo_id = _salvar(client, cabecalho_auth, dados_curriculo)

    resposta = client.get(f"/meus-curriculos/{curriculo_id}", headers=cabecalho_auth)

    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["nome"] == "CV Backend"
    assert corpo["dados"]["dados_pessoais"]["nome_completo"] == "Maria Joao da Silva"


def test_criar_com_dados_invalidos_retorna_422(
    client: TestClient, cabecalho_auth: dict[str, str], dados_curriculo: dict[str, Any]
) -> None:
    dados_curriculo["habilidades"] = []

    resposta = client.post(
        "/meus-curriculos",
        json={"nome": "CV", "dados": dados_curriculo},
        headers=cabecalho_auth,
    )

    assert resposta.status_code == 422


def test_lista_traz_resumo_sem_os_dados_completos(
    client: TestClient, cabecalho_auth: dict[str, str], dados_curriculo: dict[str, Any]
) -> None:
    _salvar(client, cabecalho_auth, dados_curriculo, nome="CV 1")
    _salvar(client, cabecalho_auth, dados_curriculo, nome="CV 2")

    resposta = client.get("/meus-curriculos", headers=cabecalho_auth)

    itens = resposta.json()
    assert {item["nome"] for item in itens} == {"CV 1", "CV 2"}
    assert all("dados" not in item for item in itens)


def test_atualiza_curriculo(
    client: TestClient, cabecalho_auth: dict[str, str], dados_curriculo: dict[str, Any]
) -> None:
    curriculo_id = _salvar(client, cabecalho_auth, dados_curriculo)
    dados_curriculo["habilidades"] = ["Python", "Docker"]

    resposta = client.put(
        f"/meus-curriculos/{curriculo_id}",
        json={"nome": "CV Atualizado", "dados": dados_curriculo},
        headers=cabecalho_auth,
    )

    assert resposta.status_code == 200
    assert resposta.json()["nome"] == "CV Atualizado"
    assert resposta.json()["dados"]["habilidades"] == ["Python", "Docker"]


def test_deleta_curriculo(
    client: TestClient, cabecalho_auth: dict[str, str], dados_curriculo: dict[str, Any]
) -> None:
    curriculo_id = _salvar(client, cabecalho_auth, dados_curriculo)

    resposta = client.delete(f"/meus-curriculos/{curriculo_id}", headers=cabecalho_auth)

    assert resposta.status_code == 204
    detalhe = client.get(f"/meus-curriculos/{curriculo_id}", headers=cabecalho_auth)
    assert detalhe.status_code == 404


def test_curriculo_inexistente_retorna_404(
    client: TestClient, cabecalho_auth: dict[str, str]
) -> None:
    assert client.get("/meus-curriculos/999", headers=cabecalho_auth).status_code == 404


def test_usuario_nao_acessa_curriculo_de_outro(
    client: TestClient, cabecalho_auth: dict[str, str], dados_curriculo: dict[str, Any]
) -> None:
    curriculo_id = _salvar(client, cabecalho_auth, dados_curriculo)
    outro = criar_usuario_e_logar(client, "intruso@exemplo.com")
    url = f"/meus-curriculos/{curriculo_id}"

    # 404 em vez de 403 de proposito: nao revela que o id existe.
    assert client.get(url, headers=outro).status_code == 404
    assert client.put(
        url, json={"nome": "x", "dados": dados_curriculo}, headers=outro
    ).status_code == 404
    assert client.delete(url, headers=outro).status_code == 404
    assert client.get("/meus-curriculos", headers=outro).json() == []


@pytest.mark.parametrize("template", NOMES_VALIDOS)
def test_gera_pdf_de_curriculo_salvo(
    client: TestClient,
    cabecalho_auth: dict[str, str],
    dados_curriculo: dict[str, Any],
    template: str,
) -> None:
    curriculo_id = _salvar(client, cabecalho_auth, dados_curriculo, nome="CV Geral")

    resposta = client.get(
        f"/meus-curriculos/{curriculo_id}/pdf",
        params={"template": template},
        headers=cabecalho_auth,
    )

    assert resposta.status_code == 200
    assert resposta.content.startswith(b"%PDF")
    assert 'filename="cv_geral.pdf"' in resposta.headers["content-disposition"]


def test_pdf_com_template_invalido_retorna_400(
    client: TestClient, cabecalho_auth: dict[str, str], dados_curriculo: dict[str, Any]
) -> None:
    curriculo_id = _salvar(client, cabecalho_auth, dados_curriculo)

    resposta = client.get(
        f"/meus-curriculos/{curriculo_id}/pdf",
        params={"template": "inexistente"},
        headers=cabecalho_auth,
    )

    assert resposta.status_code == 400
