"""Testes da geracao de PDF e dos helpers de texto compartilhados pelos templates."""

from datetime import date
from typing import Any

import pytest

from app.schemas import CurriculoEntrada
from app.services import gerar_pdf
from app.services.templates import NOMES_VALIDOS, TEMPLATE_PADRAO
from app.services.templates.comum import escapa_multiline, formata_data


@pytest.fixture
def curriculo(dados_curriculo: dict[str, Any]) -> CurriculoEntrada:
    return CurriculoEntrada.model_validate(dados_curriculo)


@pytest.mark.parametrize("template", NOMES_VALIDOS)
def test_gera_pdf_valido_em_todos_os_templates(
    curriculo: CurriculoEntrada, template: str
) -> None:
    pdf = gerar_pdf(curriculo, template=template)

    assert isinstance(pdf, bytes)
    assert pdf.startswith(b"%PDF")
    # Todo PDF termina com o marcador %%EOF (as vezes seguido de quebra de linha).
    assert pdf.rstrip().endswith(b"%%EOF")


def test_template_padrao_e_usado_quando_nao_informado(
    curriculo: CurriculoEntrada,
) -> None:
    assert TEMPLATE_PADRAO in NOMES_VALIDOS
    assert gerar_pdf(curriculo).startswith(b"%PDF")


def test_template_invalido_levanta_value_error(curriculo: CurriculoEntrada) -> None:
    with pytest.raises(ValueError, match="Template invalido"):
        gerar_pdf(curriculo, template="inexistente")


@pytest.mark.parametrize("template", NOMES_VALIDOS)
def test_gera_pdf_so_com_campos_obrigatorios(
    dados_curriculo: dict[str, Any], template: str
) -> None:
    # Quem esta comecando nao tem experiencia, projeto nem certificacao:
    # o PDF precisa sair mesmo assim, sem as secoes vazias quebrarem o layout.
    for campo in ["experiencias", "projetos", "idiomas", "certificacoes"]:
        dados_curriculo[campo] = []
    for campo in ["linkedin_url", "github_url"]:
        dados_curriculo["dados_pessoais"][campo] = None

    pdf = gerar_pdf(CurriculoEntrada.model_validate(dados_curriculo), template=template)

    assert pdf.startswith(b"%PDF")


def test_caracteres_especiais_nao_quebram_o_pdf(dados_curriculo: dict[str, Any]) -> None:
    # O ReportLab interpreta o texto como uma marcacao parecida com HTML:
    # um "<" ou "&" sem escapar faria a geracao falhar.
    dados_curriculo["resumo_profissional"] = (
        "Experiencia com C++ & Python, APIs <REST> e testes.\n"
        "Segunda linha do resumo com acentuacao: programacao, logica."
    )

    pdf = gerar_pdf(CurriculoEntrada.model_validate(dados_curriculo))

    assert pdf.startswith(b"%PDF")


def test_escapa_multiline_escapa_html_e_converte_quebras() -> None:
    assert escapa_multiline("a < b & c\nlinha 2") == "a &lt; b &amp; c<br/>linha 2"


@pytest.mark.parametrize(
    ("data", "esperado"),
    [(date(2024, 3, 15), "03/2024"), (None, "Atual")],
)
def test_formata_data(data: date | None, esperado: str) -> None:
    assert formata_data(data) == esperado
