"""Testes das ferramentas de revisao, isoladas, sem nenhuma chamada de LLM."""

from typing import Any

import pytest

from app.schemas import CurriculoEntrada
from app.services.ferramentas_revisao import (
    MAXIMO_PALAVRAS_CHAVE,
    analisar_secoes,
    comparar_com_curriculo,
    extrair_palavras_chave,
)


def _problemas(dados: dict[str, Any]) -> list[dict[str, Any]]:
    return analisar_secoes(CurriculoEntrada.model_validate(dados))["problemas"]


def _secoes(problemas: list[dict[str, Any]]) -> set[tuple[str, str]]:
    return {(p["secao"], p["situacao"]) for p in problemas}


def test_curriculo_completo_nao_tem_problemas(dados_curriculo: dict[str, Any]) -> None:
    dados_curriculo["resumo_profissional"] = "x" * 200
    dados_curriculo["experiencias"][0]["descricao"] = "y" * 120
    dados_curriculo["habilidades"] = ["Python", "SQL", "Git", "Docker", "Linux"]

    assert _problemas(dados_curriculo) == []


def test_aponta_secoes_opcionais_vazias(dados_curriculo: dict[str, Any]) -> None:
    for secao in ["experiencias", "projetos", "idiomas", "certificacoes"]:
        dados_curriculo[secao] = []

    secoes = _secoes(_problemas(dados_curriculo))

    assert {
        ("experiencias", "vazia"),
        ("projetos", "vazia"),
        ("idiomas", "vazia"),
        ("certificacoes", "vazia"),
    } <= secoes


def test_aponta_resumo_e_habilidades_curtos(dados_curriculo: dict[str, Any]) -> None:
    # O resumo da fixture tem cerca de 120 caracteres e 3 habilidades.
    secoes = _secoes(_problemas(dados_curriculo))

    assert ("resumo_profissional", "curta") in secoes
    assert ("habilidades", "curta") in secoes


def test_aponta_experiencia_curta_e_sem_tecnologias(
    dados_curriculo: dict[str, Any],
) -> None:
    experiencia = dados_curriculo["experiencias"][0]
    experiencia["descricao"] = "Fiz sistemas."
    experiencia["tecnologias"] = []

    problemas = [p for p in _problemas(dados_curriculo) if p["secao"] == "experiencias"]

    assert {p["situacao"] for p in problemas} == {"curta", "sem_tecnologias"}
    assert all(p["indice"] == 0 and p["empresa"] == "Empresa Exemplo" for p in problemas)


def test_extrai_palavras_por_frequencia_sem_palavras_comuns() -> None:
    vaga = (
        "Buscamos pessoa desenvolvedora Python. Experiencia com Python e FastAPI, "
        "testes com pytest e Docker. Desejavel Docker e AWS."
    )

    palavras = extrair_palavras_chave(vaga)

    assert palavras[:2] == ["python", "docker"]
    assert {"fastapi", "pytest", "aws"} <= set(palavras)
    assert not {"com", "buscamos", "pessoa", "desejavel"} & set(palavras)


def test_mantem_nomes_de_tecnologia_com_simbolos() -> None:
    palavras = extrair_palavras_chave("Vaga para C++, C# e Node.js.")

    assert palavras == ["c++", "c#", "node.js"]


def test_ignora_acentos_e_numeros() -> None:
    palavras = extrair_palavras_chave("Programação em 2025 e programacao web")

    assert palavras == ["programacao", "web"]


def test_limita_quantidade_de_palavras() -> None:
    vaga = " ".join(f"tecnologia{i}" for i in range(40))

    assert len(extrair_palavras_chave(vaga)) == MAXIMO_PALAVRAS_CHAVE


@pytest.mark.parametrize("vaga", ["", "   ", "de para com"])
def test_vaga_sem_conteudo_devolve_lista_vazia(vaga: str) -> None:
    assert extrair_palavras_chave(vaga) == []


def test_compara_palavras_com_o_curriculo(dados_curriculo: dict[str, Any]) -> None:
    curriculo = CurriculoEntrada.model_validate(dados_curriculo)

    resultado = comparar_com_curriculo(["python", "fastapi", "docker", "react"], curriculo)

    # React aparece nas tecnologias do projeto, Docker em lugar nenhum.
    assert resultado == {
        "presentes_no_curriculo": ["python", "fastapi", "react"],
        "ausentes_no_curriculo": ["docker"],
    }
