"""
Testes do loop de tool calling da revisao.

O LLM e o ClienteLLMFalso: cada teste escreve o roteiro do que o "modelo"
responde em cada rodada e confere o que o loop fez com isso.
"""

import json
from typing import Any

import pytest

from app.schemas import CurriculoEntrada
from app.services.llm import ChamadaFerramenta, ErroLLM, RespostaLLM
from app.services.revisor_ia import (
    MAXIMO_RODADAS,
    RespostaInvalidaLLM,
    executar_ferramenta,
    revisar_curriculo,
)
from tests.llm_falso import REVISAO_EXEMPLO, ClienteLLMFalso, pede_ferramenta, responde_json

VAGA = "Vaga de backend com Python, FastAPI e Docker."


@pytest.fixture
def curriculo(dados_curriculo: dict[str, Any]) -> CurriculoEntrada:
    return CurriculoEntrada.model_validate(dados_curriculo)


def test_executa_as_ferramentas_pedidas_e_devolve_a_resposta_final(
    curriculo: CurriculoEntrada,
) -> None:
    cliente = ClienteLLMFalso([
        pede_ferramenta("analisar_secoes"),
        pede_ferramenta("extrair_palavras_chave", texto_vaga=VAGA),
        responde_json(REVISAO_EXEMPLO),
    ])

    revisao = revisar_curriculo(cliente, curriculo, VAGA)

    assert revisao.ferramentas_usadas == ["analisar_secoes", "extrair_palavras_chave"]
    assert revisao.sugestoes_resumo == REVISAO_EXEMPLO["sugestoes_resumo"]
    assert revisao.sugestoes_experiencias[0].empresa == "Empresa Exemplo"
    assert revisao.palavras_chave_ausentes == ["docker"]

    # O resultado de cada ferramenta voltou ao modelo, calculado pelo Python.
    analise, palavras = cliente.conversa.resultados_recebidos
    assert "problemas" in analise.resultado
    assert palavras.resultado["ausentes_no_curriculo"] == ["docker"]


def test_varias_ferramentas_na_mesma_rodada(curriculo: CurriculoEntrada) -> None:
    rodada = RespostaLLM(chamadas=[
        ChamadaFerramenta(nome="analisar_secoes", argumentos={}),
        ChamadaFerramenta(nome="extrair_palavras_chave", argumentos={"texto_vaga": VAGA}),
    ])
    cliente = ClienteLLMFalso([rodada, responde_json(REVISAO_EXEMPLO)])

    revisao = revisar_curriculo(cliente, curriculo, VAGA)

    assert revisao.ferramentas_usadas == ["analisar_secoes", "extrair_palavras_chave"]
    assert len(cliente.conversa.resultados_recebidos) == 2


def test_sem_vaga_so_oferece_analisar_secoes(curriculo: CurriculoEntrada) -> None:
    cliente = ClienteLLMFalso([responde_json(REVISAO_EXEMPLO)])

    revisar_curriculo(cliente, curriculo)

    assert [f.nome for f in cliente.ferramentas] == ["analisar_secoes"]
    assert "Nao ha descricao de vaga" in cliente.conversa.mensagens[0]


def test_com_vaga_oferece_as_duas_ferramentas(curriculo: CurriculoEntrada) -> None:
    cliente = ClienteLLMFalso([responde_json(REVISAO_EXEMPLO)])

    revisar_curriculo(cliente, curriculo, VAGA)

    assert [f.nome for f in cliente.ferramentas] == [
        "analisar_secoes",
        "extrair_palavras_chave",
    ]
    assert VAGA in cliente.conversa.mensagens[0]


def test_dados_pessoais_nao_sao_enviados_ao_modelo(curriculo: CurriculoEntrada) -> None:
    cliente = ClienteLLMFalso([responde_json(REVISAO_EXEMPLO)])

    revisar_curriculo(cliente, curriculo)

    mensagem = cliente.conversa.mensagens[0]
    assert "maria@exemplo.com" not in mensagem
    assert "99999-0000" not in mensagem
    assert curriculo.resumo_profissional in mensagem


def test_aceita_json_cercado_por_bloco_de_codigo(curriculo: CurriculoEntrada) -> None:
    texto = "```json\n" + json.dumps(REVISAO_EXEMPLO) + "\n```"
    cliente = ClienteLLMFalso([RespostaLLM(texto=texto)])

    revisao = revisar_curriculo(cliente, curriculo)

    assert revisao.palavras_chave_ausentes == ["docker"]


def test_descarta_sugestao_para_experiencia_inexistente(
    curriculo: CurriculoEntrada,
) -> None:
    resposta = {
        **REVISAO_EXEMPLO,
        "sugestoes_experiencias": [
            {"indice": 0, "empresa": "Empresa Exemplo", "sugestao": "ok"},
            {"indice": 7, "empresa": "Inventada", "sugestao": "nao existe"},
        ],
    }
    cliente = ClienteLLMFalso([responde_json(resposta)])

    revisao = revisar_curriculo(cliente, curriculo)

    assert [s.indice for s in revisao.sugestoes_experiencias] == [0]


@pytest.mark.parametrize(
    "texto",
    [None, "", "nao e json", '{"sugestoes_resumo": "deveria ser lista"}'],
)
def test_resposta_fora_do_formato_levanta_erro(
    curriculo: CurriculoEntrada, texto: str | None
) -> None:
    cliente = ClienteLLMFalso([RespostaLLM(texto=texto)])

    with pytest.raises(RespostaInvalidaLLM):
        revisar_curriculo(cliente, curriculo)


def test_para_depois_do_limite_de_rodadas(curriculo: CurriculoEntrada) -> None:
    # Um modelo que nunca para de pedir ferramenta.
    roteiro = [pede_ferramenta("analisar_secoes") for _ in range(MAXIMO_RODADAS + 1)]
    cliente = ClienteLLMFalso(roteiro)

    with pytest.raises(ErroLLM, match="rodadas"):
        revisar_curriculo(cliente, curriculo)

    assert len(cliente.conversa.resultados_recebidos) == MAXIMO_RODADAS


def test_resposta_final_logo_depois_da_ultima_rodada_permitida(
    curriculo: CurriculoEntrada,
) -> None:
    roteiro = [pede_ferramenta("analisar_secoes") for _ in range(MAXIMO_RODADAS)]
    cliente = ClienteLLMFalso([*roteiro, responde_json(REVISAO_EXEMPLO)])

    revisao = revisar_curriculo(cliente, curriculo)

    assert len(revisao.ferramentas_usadas) == MAXIMO_RODADAS


def test_ferramenta_desconhecida_devolve_erro_ao_modelo(
    curriculo: CurriculoEntrada,
) -> None:
    cliente = ClienteLLMFalso([
        pede_ferramenta("apagar_banco"),
        responde_json(REVISAO_EXEMPLO),
    ])

    revisar_curriculo(cliente, curriculo)

    resultado = cliente.conversa.resultados_recebidos[0].resultado
    assert resultado == {"erro": "Ferramenta desconhecida: apagar_banco"}


@pytest.mark.parametrize("argumentos", [{}, {"texto_vaga": "   "}, {"texto_vaga": 123}])
def test_extrair_palavras_chave_sem_texto_valido_devolve_erro(
    curriculo: CurriculoEntrada, argumentos: dict[str, Any]
) -> None:
    chamada = ChamadaFerramenta(nome="extrair_palavras_chave", argumentos=argumentos)

    assert "erro" in executar_ferramenta(chamada, curriculo)
