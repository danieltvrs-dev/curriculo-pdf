"""
Schemas da revisao de curriculo com IA.

RevisaoModelo e o formato que o LLM precisa devolver. A resposta do modelo
e texto livre ate ser validada aqui: se vier fora do formato, a rota
responde com erro em vez de repassar qualquer coisa ao frontend.
"""

from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.curriculo import CurriculoEntrada


class RevisaoEntrada(BaseModel):
    """Corpo do POST /curriculos/revisar."""

    curriculo: CurriculoEntrada
    texto_vaga: Optional[str] = Field(
        default=None,
        max_length=5000,
        description="Descricao da vaga, opcional. Se vier, a revisao compara o curriculo com ela.",
    )


class SugestaoExperiencia(BaseModel):
    indice: int = Field(..., ge=0, description="Posicao da experiencia na lista do curriculo")
    empresa: str
    sugestao: str = Field(..., min_length=1)


class RevisaoModelo(BaseModel):
    """Formato exigido da resposta final do LLM."""

    sugestoes_resumo: list[str] = Field(default_factory=list)
    sugestoes_experiencias: list[SugestaoExperiencia] = Field(default_factory=list)
    palavras_chave_ausentes: list[str] = Field(default_factory=list)


class RevisaoSaida(RevisaoModelo):
    """Resposta da rota: o que o modelo sugeriu mais as ferramentas que ele usou."""

    ferramentas_usadas: list[str] = Field(
        default_factory=list,
        description="Ferramentas chamadas pelo modelo, na ordem em que foram executadas",
    )
