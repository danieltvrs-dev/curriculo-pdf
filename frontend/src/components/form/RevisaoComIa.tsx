import { useState } from 'react'

import { revisarCurriculo } from '../../services/ia'
import { CurriculoEntrada } from '../../types/curriculo'
import { Revisao } from '../../types/revisao'
import { Button } from '../ui/Button'
import { Textarea } from '../ui/Textarea'

type Props = {
  curriculo: CurriculoEntrada
  habilitado: boolean
}

const NOMES_FERRAMENTAS: Record<string, string> = {
  analisar_secoes: 'analise das secoes',
  extrair_palavras_chave: 'palavras-chave da vaga',
}

/**
 * Revisao do curriculo inteiro com IA.
 *
 * Diferente dos botoes "Melhorar com IA", aqui a IA nao reescreve nada:
 * ela devolve sugestoes e a pessoa decide o que mudar. Por isso o
 * resultado fica na propria pagina, e nao num modal, para dar para ler
 * as sugestoes enquanto edita os campos.
 */
export function RevisaoComIa({ curriculo, habilitado }: Props) {
  const [textoVaga, setTextoVaga] = useState('')
  const [enviando, setEnviando] = useState(false)
  const [revisao, setRevisao] = useState<Revisao | null>(null)
  const [erro, setErro] = useState<string | null>(null)

  async function handleRevisar() {
    setEnviando(true)
    setErro(null)
    try {
      setRevisao(await revisarCurriculo(curriculo, textoVaga))
    } catch (err: any) {
      console.error('Erro na revisao com IA:', err)
      setErro(mensagemDeErro(err?.response?.status))
    } finally {
      setEnviando(false)
    }
  }

  // A IA identifica a experiencia pelo indice. Mostramos cargo e empresa
  // atuais; se a pessoa apagou aquela experiencia depois, cai no nome
  // que a IA devolveu.
  function tituloExperiencia(indice: number, empresa: string): string {
    const exp = curriculo.experiencias[indice]
    return exp ? `${exp.cargo} em ${exp.empresa}` : empresa
  }

  const semSugestoes =
    revisao !== null &&
    revisao.sugestoes_resumo.length === 0 &&
    revisao.sugestoes_experiencias.length === 0 &&
    revisao.palavras_chave_ausentes.length === 0

  return (
    <div className="space-y-4">
      <Textarea
        label="Descricao da vaga (opcional)"
        value={textoVaga}
        onChange={(e) => setTextoVaga(e.target.value)}
        maxLength={5000}
        placeholder="Cole aqui a descricao da vaga para a IA apontar as palavras-chave que faltam no seu curriculo."
        hint={`${textoVaga.length}/5000 caracteres`}
      />

      <div>
        <Button
          type="button"
          variant="secondary"
          onClick={handleRevisar}
          disabled={!habilitado || enviando}
          title={
            !habilitado
              ? 'Preencha os campos obrigatorios (*) antes de revisar'
              : undefined
          }
        >
          {enviando
            ? 'Revisando, pode levar alguns segundos...'
            : revisao
              ? '✨ Revisar de novo'
              : '✨ Revisar curriculo com IA'}
        </Button>
        {erro && <p className="mt-1 text-xs text-red-600">{erro}</p>}
      </div>

      {revisao && (
        <div className="rounded-md border border-emerald-200 bg-emerald-50 p-4 space-y-4 text-sm text-slate-800">
          {semSugestoes && (
            <p>A IA nao encontrou nada importante para melhorar.</p>
          )}

          {revisao.sugestoes_resumo.length > 0 && (
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-emerald-800 mb-1">
                Resumo profissional
              </h3>
              <ul className="list-disc pl-5 space-y-1">
                {revisao.sugestoes_resumo.map((s, i) => (
                  <li key={i}>{s}</li>
                ))}
              </ul>
            </div>
          )}

          {revisao.sugestoes_experiencias.length > 0 && (
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-emerald-800 mb-1">
                Experiencias
              </h3>
              <ul className="list-disc pl-5 space-y-1">
                {revisao.sugestoes_experiencias.map((s, i) => (
                  <li key={i}>
                    <span className="font-medium">
                      {tituloExperiencia(s.indice, s.empresa)}:
                    </span>{' '}
                    {s.sugestao}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {revisao.palavras_chave_ausentes.length > 0 && (
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-emerald-800 mb-1">
                Palavras-chave da vaga que faltam no curriculo
              </h3>
              <div className="flex flex-wrap gap-1.5">
                {revisao.palavras_chave_ausentes.map((p) => (
                  <span
                    key={p}
                    className="rounded-full bg-white border border-emerald-300 px-2.5 py-0.5 text-xs"
                  >
                    {p}
                  </span>
                ))}
              </div>
              <p className="mt-1 text-xs text-slate-600">
                Inclua so as que voce realmente conhece.
              </p>
            </div>
          )}

          {revisao.ferramentas_usadas.length > 0 && (
            <p className="text-xs text-slate-500 border-t border-emerald-200 pt-2">
              A IA consultou:{' '}
              {revisao.ferramentas_usadas
                .map((f) => NOMES_FERRAMENTAS[f] ?? f)
                .join(', ')}
              .
            </p>
          )}
        </div>
      )}
    </div>
  )
}

function mensagemDeErro(status: number | undefined): string {
  switch (status) {
    case 503:
      return 'A revisao com IA nao esta disponivel no momento.'
    case 429:
      return 'Muitas requisicoes em pouco tempo. Espere um instante.'
    case 422:
      return 'Algum campo do curriculo esta invalido. Confira os campos e tente de novo.'
    default:
      return 'Nao foi possivel revisar o curriculo. Tente de novo.'
  }
}
