"""
Contas de visitante: para quem quer testar o site sem se cadastrar.

Um clique cria uma conta temporaria e o visitante usa o site como qualquer
usuario. Depois de VISITANTE_DURACAO_HORAS a conta e apagada junto com os
curriculos e refresh tokens. A limpeza roda sempre que um novo visitante
entra, entao nao precisa de nenhum agendador.

Configuracao via .env:
- VISITANTE_DURACAO_HORAS: quanto tempo a conta dura (padrao 24)
"""

import os
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models import RefreshToken, User
from app.models.user import DOMINIO_VISITANTE
from app.services.auth import gerar_hash_senha


def duracao_visitante() -> timedelta:
    return timedelta(hours=int(os.getenv("VISITANTE_DURACAO_HORAS", "24")))


def eh_email_de_visitante(email: str) -> bool:
    return email.lower().endswith(f"@{DOMINIO_VISITANTE}")


def criar_visitante(db: Session) -> User:
    """Cria a conta de um visitante com email aleatorio."""
    # A senha e aleatoria e descartada: ninguem entra nessa conta por
    # login, so pelo refresh token emitido agora.
    user = User(
        nome="Visitante",
        email=f"visitante-{secrets.token_hex(8)}@{DOMINIO_VISITANTE}",
        senha_hash=gerar_hash_senha(secrets.token_urlsafe(32)),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def apagar_visitantes_expirados(db: Session, agora: datetime | None = None) -> int:
    """Apaga visitantes criados ha mais tempo que a duracao. Devolve quantos."""
    agora = agora or datetime.now(timezone.utc)
    limite = agora - duracao_visitante()
    expirados = (
        db.query(User)
        .filter(User.email.like(f"%@{DOMINIO_VISITANTE}"), User.criado_em < limite)
        .all()
    )
    for user in expirados:
        # Os curriculos saem pelo cascade do relacionamento. Os refresh
        # tokens nao tem relacionamento a partir do User, entao saem aqui.
        db.query(RefreshToken).filter(RefreshToken.user_id == user.id).delete()
        db.delete(user)
    db.commit()
    return len(expirados)
