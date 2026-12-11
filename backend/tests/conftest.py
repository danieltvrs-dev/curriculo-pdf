"""
Fixtures compartilhadas dos testes.

As variaveis de ambiente sao definidas ANTES de importar o app: o main.py
cria o engine e as tabelas no momento do import, entao se o DATABASE_URL
nao estiver apontando para um SQLite em memoria nessa hora, os testes
tentariam conectar no banco de verdade.
"""

import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["JWT_SECRET"] = "segredo-so-para-testes-nao-usar-em-producao"
os.environ["COOKIE_SECURE"] = "false"
# Vazia em vez de removida: o load_dotenv do main.py nao sobrescreve uma
# variavel que ja existe, entao a chave real de um backend/.env local nunca
# chega aos testes, e nenhum teste consegue chamar a API de verdade.
os.environ["GOOGLE_API_KEY"] = ""

from collections.abc import Iterator  # noqa: E402
from typing import Any  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import Engine, create_engine  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture
def engine_teste() -> Iterator[Engine]:
    """
    Banco SQLite em memoria, novo a cada teste.

    O StaticPool faz todas as sessoes usarem a mesma conexao: sem isso,
    cada conexao nova enxergaria um banco em memoria vazio, sem tabelas.
    """
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def client(engine_teste: Engine) -> Iterator[TestClient]:
    """TestClient com a dependencia get_db trocada pelo banco de teste."""
    SessaoTeste = sessionmaker(bind=engine_teste, autocommit=False, autoflush=False)

    def get_db_teste() -> Iterator[Session]:
        db = SessaoTeste()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = get_db_teste
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def dados_curriculo() -> dict[str, Any]:
    """Payload valido e completo de curriculo, no formato que o frontend envia."""
    return {
        "dados_pessoais": {
            "nome_completo": "Maria Joao da Silva",
            "email": "maria@exemplo.com",
            "telefone": "(11) 99999-0000",
            "cidade": "Sao Paulo/SP",
            "linkedin_url": "https://linkedin.com/in/maria",
            "github_url": "https://github.com/maria",
        },
        "resumo_profissional": (
            "Desenvolvedora backend com experiencia em Python e FastAPI, "
            "focada em APIs REST, testes automatizados e bancos relacionais."
        ),
        "experiencias": [
            {
                "empresa": "Empresa Exemplo",
                "cargo": "Estagiaria de Desenvolvimento",
                "data_inicio": "2024-02-01",
                "data_fim": None,
                "descricao": "Desenvolvi endpoints REST e escrevi testes com pytest.",
                "tecnologias": ["Python", "FastAPI", "PostgreSQL"],
            }
        ],
        "formacoes": [
            {
                "instituicao": "Faculdade Exemplo",
                "curso": "Analise e Desenvolvimento de Sistemas",
                "nivel": "Tecnologo",
                "data_inicio": "2023-02-01",
                "data_fim": None,
            }
        ],
        "habilidades": ["Python", "SQL", "Git"],
        "projetos": [
            {
                "nome": "Gerador de Curriculo",
                "descricao": "Aplicacao fullstack que gera curriculos em PDF.",
                "tecnologias": ["React", "FastAPI"],
                "url": "https://github.com/maria/curriculo",
            }
        ],
        "idiomas": [{"idioma": "Ingles", "nivel": "Intermediario"}],
        "certificacoes": [
            {"nome": "Python Essentials", "instituicao": "Cisco", "ano": 2024}
        ],
    }


@pytest.fixture
def cabecalho_auth(client: TestClient) -> dict[str, str]:
    """Cadastra e loga um usuario, devolvendo o header Authorization pronto."""
    return criar_usuario_e_logar(client, "ana@exemplo.com")


def criar_usuario_e_logar(client: TestClient, email: str) -> dict[str, str]:
    """Helper usado tambem por testes que precisam de um segundo usuario."""
    senha = "senha-forte-123"
    client.post(
        "/auth/registrar",
        json={"nome": "Usuario Teste", "email": email, "senha": senha},
    )
    resposta = client.post("/auth/login", json={"email": email, "senha": senha})
    token = resposta.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
