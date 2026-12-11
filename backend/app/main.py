import logging
import os

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

load_dotenv()

# IMPORTANTE: importar app.models ANTES de chamar create_all,
# senao as tabelas nao ficam registradas no metadata do Base.
from app import models  # noqa: F401, E402
from app.database import Base, engine  # noqa: E402
from app.routers import auth, curriculo, ia, meus_curriculos  # noqa: E402
from app.services.llm import ErroLLM, LimiteDeUsoLLM, LLMNaoConfigurado  # noqa: E402

logger = logging.getLogger("uvicorn.error")

_tabelas_criadas = False


def _criar_tabelas() -> bool:
    """Cria as tabelas que ainda nao existem no banco. Idempotente.

    Se o banco estiver fora (ex: Supabase pausado), loga o erro e segue:
    a API sobe mesmo assim e o /saude mostra o problema, em vez de o
    servidor quebrar no boot e ficar reiniciando sem responder nada.
    Para MVP basta; em producao usaria Alembic.
    """
    global _tabelas_criadas
    if _tabelas_criadas:
        return True
    try:
        Base.metadata.create_all(bind=engine)
    except SQLAlchemyError as e:
        logger.error("Banco indisponivel ao criar tabelas: %s", e)
        return False
    _tabelas_criadas = True
    return True


_criar_tabelas()

app = FastAPI(
    title="Gerador de Curriculo em PDF",
    description="API para gerar curriculos profissionais em PDF.",
    version="0.1.0",
)


# Erros da camada de LLM viram status HTTP aqui, num lugar so. Assim o
# service nao precisa conhecer o FastAPI, e a falta de chave (que acontece
# ja na dependencia obter_cliente_llm) tambem vira uma resposta clara.
# O FastAPI escolhe o handler da classe mais especifica.
@app.exception_handler(LLMNaoConfigurado)
def _llm_nao_configurado(request: Request, erro: LLMNaoConfigurado) -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content={"detail": "Revisao com IA indisponivel: chave da API nao configurada."},
    )


@app.exception_handler(LimiteDeUsoLLM)
def _limite_llm(request: Request, erro: LimiteDeUsoLLM) -> JSONResponse:
    return JSONResponse(
        status_code=429,
        content={"detail": "Limite de uso da IA atingido. Tente em instantes."},
    )


@app.exception_handler(ErroLLM)
def _erro_llm(request: Request, erro: ErroLLM) -> JSONResponse:
    logger.error("Falha na revisao com IA: %s", erro)
    return JSONResponse(
        status_code=502,
        content={"detail": "A IA nao conseguiu gerar a revisao. Tente novamente."},
    )


cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(
    auth.router,
    prefix="/auth",
    tags=["auth"],
)

app.include_router(
    curriculo.router,
    prefix="/curriculos",
    tags=["curriculos"],
)

app.include_router(
    meus_curriculos.router,
    prefix="/meus-curriculos",
    tags=["meus-curriculos"],
)

app.include_router(
    ia.router,
    prefix="/ia",
    tags=["ia"],
)


@app.get("/")
def raiz():
    return {"mensagem": "API do Gerador de Curriculo em PDF esta no ar."}


@app.get("/saude")
def saude():
    """Health check que toca no banco.

    Alem de dizer se a API esta no ar, faz um SELECT 1. Isso serve pra
    duas coisas: mostrar claramente quando o banco caiu, e manter o projeto
    gratuito do Supabase ativo (ele pausa apos ~7 dias sem atividade no
    banco) quando um servico externo pinga esta rota periodicamente.
    """
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except SQLAlchemyError as e:
        logger.error("Health check: banco indisponivel: %s", e)
        return JSONResponse(
            status_code=503,
            content={"status": "erro", "banco": "indisponivel"},
        )
    # Se o banco estava fora no boot, aproveita para criar as tabelas agora.
    _criar_tabelas()
    return {"status": "ok", "banco": "ok"}
