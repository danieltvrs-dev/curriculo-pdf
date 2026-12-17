/**
 * Service de comunicacao com os endpoints de IA do backend.
 *
 * O backend faz proxy seguro pro Gemini. O frontend nao toca chave nenhuma.
 */

import { CurriculoEntrada } from '../types/curriculo'
import { Revisao } from '../types/revisao'
import { prepararParaEnvio } from '../utils/prepararEnvio'
import api from './api'

type TextoResposta = {
  texto: string
}

export async function melhorarResumo(texto: string): Promise<string> {
  const response = await api.post<TextoResposta>('/ia/melhorar-resumo', {
    texto,
  })
  return response.data.texto
}

export async function melhorarDescricaoExperiencia(
  texto: string,
  contexto: string
): Promise<string> {
  const response = await api.post<TextoResposta>(
    '/ia/melhorar-descricao-experiencia',
    { texto, contexto }
  )
  return response.data.texto
}

export async function melhorarDescricaoProjeto(
  texto: string,
  contexto: string
): Promise<string> {
  const response = await api.post<TextoResposta>(
    '/ia/melhorar-descricao-projeto',
    { texto, contexto }
  )
  return response.data.texto
}

/**
 * Revisao do curriculo inteiro com tool calling no backend.
 *
 * A vaga e opcional: sem ela, a revisao olha so o curriculo. Texto vazio
 * vira null para o backend nao oferecer ao modelo a ferramenta de
 * palavras-chave sem ter vaga nenhuma.
 */
export async function revisarCurriculo(
  curriculo: CurriculoEntrada,
  textoVaga: string
): Promise<Revisao> {
  const vaga = textoVaga.trim()
  const response = await api.post<Revisao>('/curriculos/revisar', {
    curriculo: prepararParaEnvio(curriculo),
    texto_vaga: vaga || null,
  })
  return response.data
}
