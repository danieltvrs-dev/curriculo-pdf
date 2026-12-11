"""Testes de validacao dos schemas Pydantic do curriculo e da autenticacao."""

from copy import deepcopy
from typing import Any

import pytest
from pydantic import ValidationError

from app.schemas import (
    CurriculoEntrada,
    DadosPessoais,
    Experiencia,
    Formacao,
    NivelFormacao,
    UserRegistro,
)


def _campos_com_erro(erro: ValidationError) -> set[str]:
    """Junta o caminho de cada erro como 'a.b.c' para facilitar as asserts."""
    return {".".join(str(parte) for parte in e["loc"]) for e in erro.errors()}


def test_curriculo_valido_e_aceito(dados_curriculo: dict[str, Any]) -> None:
    curriculo = CurriculoEntrada.model_validate(dados_curriculo)

    assert curriculo.dados_pessoais.nome_completo == "Maria Joao da Silva"
    assert curriculo.formacoes[0].nivel is NivelFormacao.TECNOLOGO
    assert curriculo.experiencias[0].data_fim is None


@pytest.mark.parametrize(
    "campo",
    ["dados_pessoais", "resumo_profissional", "formacoes", "habilidades"],
)
def test_campos_obrigatorios_do_curriculo(
    dados_curriculo: dict[str, Any], campo: str
) -> None:
    del dados_curriculo[campo]

    with pytest.raises(ValidationError) as erro:
        CurriculoEntrada.model_validate(dados_curriculo)

    assert campo in _campos_com_erro(erro.value)


def test_listas_opcionais_podem_faltar(dados_curriculo: dict[str, Any]) -> None:
    for campo in ["experiencias", "projetos", "idiomas", "certificacoes"]:
        del dados_curriculo[campo]

    curriculo = CurriculoEntrada.model_validate(dados_curriculo)

    assert curriculo.experiencias == []
    assert curriculo.certificacoes == []


@pytest.mark.parametrize("campo", ["formacoes", "habilidades"])
def test_listas_essenciais_nao_podem_ser_vazias(
    dados_curriculo: dict[str, Any], campo: str
) -> None:
    dados_curriculo[campo] = []

    with pytest.raises(ValidationError) as erro:
        CurriculoEntrada.model_validate(dados_curriculo)

    assert campo in _campos_com_erro(erro.value)


@pytest.mark.parametrize("tamanho", [49, 601])
def test_resumo_respeita_limites_de_tamanho(
    dados_curriculo: dict[str, Any], tamanho: int
) -> None:
    dados_curriculo["resumo_profissional"] = "a" * tamanho

    with pytest.raises(ValidationError) as erro:
        CurriculoEntrada.model_validate(dados_curriculo)

    assert "resumo_profissional" in _campos_com_erro(erro.value)


def test_email_invalido_e_rejeitado(dados_curriculo: dict[str, Any]) -> None:
    dados = deepcopy(dados_curriculo["dados_pessoais"])
    dados["email"] = "nao-e-um-email"

    with pytest.raises(ValidationError) as erro:
        DadosPessoais.model_validate(dados)

    assert "email" in _campos_com_erro(erro.value)


def test_url_invalida_e_rejeitada(dados_curriculo: dict[str, Any]) -> None:
    dados = deepcopy(dados_curriculo["dados_pessoais"])
    dados["github_url"] = "github.com sem protocolo"

    with pytest.raises(ValidationError) as erro:
        DadosPessoais.model_validate(dados)

    assert "github_url" in _campos_com_erro(erro.value)


def test_nivel_de_formacao_fora_do_enum_e_rejeitado(
    dados_curriculo: dict[str, Any],
) -> None:
    formacao = deepcopy(dados_curriculo["formacoes"][0])
    formacao["nivel"] = "Bacharelado"

    with pytest.raises(ValidationError) as erro:
        Formacao.model_validate(formacao)

    assert "nivel" in _campos_com_erro(erro.value)


@pytest.mark.parametrize("modelo", [Experiencia, Formacao])
def test_data_fim_anterior_ao_inicio_e_rejeitada(
    dados_curriculo: dict[str, Any], modelo: type[Experiencia] | type[Formacao]
) -> None:
    chave = "experiencias" if modelo is Experiencia else "formacoes"
    dados = deepcopy(dados_curriculo[chave][0])
    dados["data_inicio"] = "2024-05-01"
    dados["data_fim"] = "2024-01-01"

    with pytest.raises(ValidationError, match="data_fim nao pode ser anterior"):
        modelo.model_validate(dados)


def test_data_fim_igual_ao_inicio_e_aceita(dados_curriculo: dict[str, Any]) -> None:
    dados = deepcopy(dados_curriculo["experiencias"][0])
    dados["data_inicio"] = dados["data_fim"] = "2024-05-01"

    assert Experiencia.model_validate(dados).data_fim is not None


def test_data_em_formato_errado_e_rejeitada(dados_curriculo: dict[str, Any]) -> None:
    dados = deepcopy(dados_curriculo["experiencias"][0])
    dados["data_inicio"] = "01/02/2024"

    with pytest.raises(ValidationError) as erro:
        Experiencia.model_validate(dados)

    assert "data_inicio" in _campos_com_erro(erro.value)


@pytest.mark.parametrize(
    ("senha", "valida"),
    [("1234567", False), ("12345678", True), ("a" * 72, True), ("a" * 73, False)],
)
def test_senha_do_registro_entre_8_e_72_caracteres(senha: str, valida: bool) -> None:
    # 72 e o limite do bcrypt: acima disso ele ignora os bytes extras.
    dados = {"nome": "Ana", "email": "ana@exemplo.com", "senha": senha}

    if valida:
        assert UserRegistro.model_validate(dados).senha == senha
    else:
        with pytest.raises(ValidationError):
            UserRegistro.model_validate(dados)
