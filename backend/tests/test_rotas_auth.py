"""Testes das rotas de autenticacao: registro, login, refresh, logout e /me."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.models import RefreshToken

USUARIO = {"nome": "Ana Teste", "email": "ana@exemplo.com", "senha": "senha-forte-123"}
LOGIN = {"email": USUARIO["email"], "senha": USUARIO["senha"]}


def _registrar(client: TestClient) -> None:
    resposta = client.post("/auth/registrar", json=USUARIO)
    assert resposta.status_code == 201


def test_registro_devolve_usuario_sem_senha(client: TestClient) -> None:
    resposta = client.post("/auth/registrar", json=USUARIO)

    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["email"] == USUARIO["email"]
    assert "senha" not in corpo
    assert "senha_hash" not in corpo


def test_registro_com_email_duplicado_retorna_409(client: TestClient) -> None:
    _registrar(client)

    resposta = client.post("/auth/registrar", json=USUARIO)

    assert resposta.status_code == 409


def test_registro_com_senha_curta_retorna_422(client: TestClient) -> None:
    resposta = client.post("/auth/registrar", json={**USUARIO, "senha": "123"})

    assert resposta.status_code == 422


def test_login_devolve_access_token_e_cookie_de_refresh(client: TestClient) -> None:
    _registrar(client)

    resposta = client.post("/auth/login", json=LOGIN)

    assert resposta.status_code == 200
    assert resposta.json()["token_type"] == "bearer"
    assert resposta.json()["access_token"]
    cookie = resposta.headers["set-cookie"]
    assert cookie.startswith("refresh_token=")
    assert "HttpOnly" in cookie


def test_login_com_senha_errada_retorna_401(client: TestClient) -> None:
    _registrar(client)

    resposta = client.post("/auth/login", json={**LOGIN, "senha": "senha-errada"})

    assert resposta.status_code == 401


def test_login_com_email_inexistente_retorna_401(client: TestClient) -> None:
    resposta = client.post("/auth/login", json=LOGIN)

    assert resposta.status_code == 401


def test_me_com_token_valido(client: TestClient, cabecalho_auth: dict[str, str]) -> None:
    resposta = client.get("/auth/me", headers=cabecalho_auth)

    assert resposta.status_code == 200
    assert resposta.json()["email"] == "ana@exemplo.com"


def test_me_sem_token_retorna_401(client: TestClient) -> None:
    assert client.get("/auth/me").status_code == 401


def test_me_com_token_invalido_retorna_401(client: TestClient) -> None:
    resposta = client.get("/auth/me", headers={"Authorization": "Bearer token-falso"})

    assert resposta.status_code == 401


def test_refresh_sem_cookie_retorna_401(client: TestClient) -> None:
    assert client.post("/auth/refresh").status_code == 401


def test_refresh_com_cookie_invalido_retorna_401(client: TestClient) -> None:
    client.cookies.set("refresh_token", "token-que-nao-existe")

    resposta = client.post("/auth/refresh")

    assert resposta.status_code == 401


def test_refresh_troca_cookie_por_novo_access_token(client: TestClient) -> None:
    _registrar(client)
    client.post("/auth/login", json=LOGIN)
    cookie_antigo = client.cookies.get("refresh_token")

    resposta = client.post("/auth/refresh")

    assert resposta.status_code == 200
    assert resposta.json()["access_token"]
    # Rotacao: o refresh antigo foi revogado e um novo veio no cookie.
    assert client.cookies.get("refresh_token") != cookie_antigo


def test_refresh_antigo_nao_funciona_depois_da_rotacao(client: TestClient) -> None:
    _registrar(client)
    client.post("/auth/login", json=LOGIN)
    cookie_antigo = client.cookies.get("refresh_token")
    client.post("/auth/refresh")

    client.cookies.set("refresh_token", cookie_antigo)
    resposta = client.post("/auth/refresh")

    assert resposta.status_code == 401


def test_logout_revoga_o_refresh(client: TestClient) -> None:
    _registrar(client)
    client.post("/auth/login", json=LOGIN)
    cookie = client.cookies.get("refresh_token")

    resposta = client.post("/auth/logout")
    assert resposta.status_code == 204

    client.cookies.set("refresh_token", cookie)
    assert client.post("/auth/refresh").status_code == 401


def test_logout_sem_cookie_responde_204(client: TestClient) -> None:
    assert client.post("/auth/logout").status_code == 204


AGORA = datetime(2026, 1, 10, 12, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    ("expira_em", "valido"),
    [
        (AGORA + timedelta(minutes=1), True),
        (AGORA - timedelta(minutes=1), False),
        # Data sem fuso, como o SQLite devolve: deve ser lida como UTC.
        ((AGORA + timedelta(minutes=1)).replace(tzinfo=None), True),
        ((AGORA - timedelta(minutes=1)).replace(tzinfo=None), False),
    ],
)
def test_validade_do_refresh_token(expira_em: datetime, valido: bool) -> None:
    token = RefreshToken(user_id=1, token_hash="x", expira_em=expira_em)

    assert token.esta_valido(AGORA) is valido


def test_refresh_token_revogado_nao_e_valido() -> None:
    token = RefreshToken(
        user_id=1,
        token_hash="x",
        expira_em=AGORA + timedelta(days=1),
        revogado_em=AGORA,
    )

    assert token.esta_valido(AGORA) is False
