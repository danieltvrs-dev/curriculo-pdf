"""Testes da entrada como visitante e da limpeza das contas expiradas."""

from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.models import Curriculo, RefreshToken, User
from app.models.user import DOMINIO_VISITANTE
from app.services.visitante import apagar_visitantes_expirados, criar_visitante


@pytest.fixture
def db(engine_teste: Engine) -> Iterator[Session]:
    sessao = Session(bind=engine_teste)
    yield sessao
    sessao.close()


def _entrar_como_visitante(client: TestClient) -> dict[str, str]:
    resposta = client.post("/auth/visitante")
    assert resposta.status_code == 201
    return {"Authorization": f"Bearer {resposta.json()['access_token']}"}


def test_entrar_como_visitante_devolve_token_e_cookie(client: TestClient) -> None:
    resposta = client.post("/auth/visitante")

    assert resposta.status_code == 201
    assert resposta.json()["access_token"]
    assert resposta.headers["set-cookie"].startswith("refresh_token=")


def test_me_identifica_o_visitante(client: TestClient) -> None:
    cabecalho = _entrar_como_visitante(client)

    corpo = client.get("/auth/me", headers=cabecalho).json()

    assert corpo["visitante"] is True
    assert corpo["nome"] == "Visitante"
    assert corpo["email"].endswith(f"@{DOMINIO_VISITANTE}")


def test_usuario_cadastrado_nao_e_visitante(
    client: TestClient, cabecalho_auth: dict[str, str]
) -> None:
    assert client.get("/auth/me", headers=cabecalho_auth).json()["visitante"] is False


def test_cada_visitante_ganha_uma_conta_propria(client: TestClient) -> None:
    primeiro = client.get("/auth/me", headers=_entrar_como_visitante(client)).json()
    segundo = client.get("/auth/me", headers=_entrar_como_visitante(client)).json()

    assert primeiro["id"] != segundo["id"]


def test_visitante_usa_o_site_normalmente(
    client: TestClient, dados_curriculo: dict[str, Any]
) -> None:
    cabecalho = _entrar_como_visitante(client)

    criado = client.post(
        "/meus-curriculos", json={"nome": "CV", "dados": dados_curriculo}, headers=cabecalho
    )
    pdf = client.get(f"/meus-curriculos/{criado.json()['id']}/pdf", headers=cabecalho)

    assert criado.status_code == 201
    assert pdf.content.startswith(b"%PDF")


def test_visitante_continua_logado_pelo_refresh(client: TestClient) -> None:
    r = client.post("/auth/visitante"); print(r.status_code, r.text[:300])

    assert client.post("/auth/refresh").status_code == 200


def test_cadastro_com_dominio_de_visitante_e_recusado(client: TestClient) -> None:
    resposta = client.post(
        "/auth/registrar",
        json={
            "nome": "Esperto",
            "email": f"alguem@{DOMINIO_VISITANTE}",
            "senha": "senha-forte-123",
        },
    )

    assert resposta.status_code == 400


def test_limpeza_apaga_so_visitantes_expirados(
    db: Session, dados_curriculo: dict[str, Any]
) -> None:
    agora = datetime.now(timezone.utc)
    antigo = criar_visitante(db)
    recente = criar_visitante(db)
    cadastrado = User(nome="Ana", email="ana@exemplo.com", senha_hash="x")
    db.add(cadastrado)
    antigo.criado_em = agora - timedelta(hours=25)
    cadastrado.criado_em = agora - timedelta(days=90)
    db.add(Curriculo(user_id=antigo.id, nome="CV", dados=dados_curriculo))
    db.add(RefreshToken(user_id=antigo.id, token_hash="h", expira_em=agora))
    db.commit()
    id_antigo = antigo.id

    apagados = apagar_visitantes_expirados(db, agora)

    assert apagados == 1
    restantes = {u.id for u in db.query(User).all()}
    assert restantes == {recente.id, cadastrado.id}
    assert db.query(Curriculo).filter(Curriculo.user_id == id_antigo).count() == 0
    assert db.query(RefreshToken).filter(RefreshToken.user_id == id_antigo).count() == 0


def test_duracao_vem_do_ambiente(db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VISITANTE_DURACAO_HORAS", "1")
    agora = datetime.now(timezone.utc)
    visitante = criar_visitante(db)
    visitante.criado_em = agora - timedelta(hours=2)
    db.commit()

    assert apagar_visitantes_expirados(db, agora) == 1


def test_entrar_como_visitante_limpa_os_expirados(
    client: TestClient, engine_teste: Engine
) -> None:
    with Session(bind=engine_teste) as sessao:
        velho = criar_visitante(sessao)
        velho.criado_em = datetime.now(timezone.utc) - timedelta(days=2)
        sessao.commit()
        email_velho = velho.email

    assert client.post("/auth/visitante").status_code == 201

    # Confere pelo email, nao pelo id: o SQLite reaproveita o id apagado
    # e o visitante novo pode nascer com o mesmo numero.
    with Session(bind=engine_teste) as sessao:
        emails = {u.email for u in sessao.query(User).all()}
    assert email_velho not in emails
    assert len(emails) == 1
