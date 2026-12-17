/**
 * Tipos da revisao com IA, espelho dos schemas de backend/app/schemas/revisao.py.
 */

export type SugestaoExperiencia = {
  indice: number // posicao da experiencia na lista do curriculo
  empresa: string
  sugestao: string
}

export type Revisao = {
  sugestoes_resumo: string[]
  sugestoes_experiencias: SugestaoExperiencia[]
  palavras_chave_ausentes: string[]
  ferramentas_usadas: string[]
}
