import { useCallback, useEffect, useState } from 'react'
import type { Job } from '../api.ts'
import { useCaixa, useStore, useT } from '../hooks.tsx'
import css from '../caixa.module.css'
import { LibraryCard } from './LibraryCard.tsx'

interface Totals { readonly documents: number; readonly pages: number; readonly characters: number; readonly seconds: number; readonly organized: number }
interface Candidate { readonly item_id: string; readonly filename: string; readonly title: string | null; readonly identity: string; readonly why: string; readonly pages: number }
interface Queue { readonly candidates: readonly Candidate[]; readonly totals: Totals }
interface Report { readonly text: Queue; readonly reading: Queue; readonly readiness: { readonly documents: number; readonly with_text: number; readonly with_summary: number; readonly with_embeddings: number } }
interface Tools {
  readonly ocr: { readonly ready: boolean; readonly versions: Readonly<Record<string, string>>; readonly missing: readonly string[]; readonly advice: string }
  readonly model: { readonly available: boolean; readonly provider?: string; readonly model?: string; readonly message?: string }
}
interface Value {
  readonly read: number
  readonly date: { readonly agree: number; readonly of: number }
  readonly author: { readonly agree: number; readonly of: number }
  readonly disagreements: readonly { readonly filename: string; readonly field: string; readonly name: string; readonly model: string }[]
}

/** What the filter typed says, as the worker takes it (only what was filled in). */
const filterOf = (typed: Readonly<Record<string, string>>): Record<string, unknown> => {
  const found: Record<string, unknown> = {}
  if (typed.yearFrom?.trim()) found.year_from = Number(typed.yearFrom)
  if (typed.yearTo?.trim()) found.year_to = Number(typed.yearTo)
  if (typed.identity?.trim()) found.identity = typed.identity.trim()
  if (typed.tag?.trim()) found.tag = typed.tag.trim()
  return found
}

/** The maintenance page: what OCR and a model could still add to the box's PDFs, and runs of either, time-boxed. */
export function MaintenancePage({ onShowJob }: { onShowJob: (id: number) => void }) {
  const t = useT()
  const store = useStore()
  const { readOnly } = useCaixa()
  const [typed, setTyped] = useState<Record<string, string>>({ yearFrom: '', yearTo: '', identity: '', tag: '' })
  const [applied, setApplied] = useState<Record<string, unknown>>({})
  const [report, setReport] = useState<Report | undefined>()
  const [tools, setTools] = useState<Tools | undefined>()
  const [value, setValue] = useState<Value | undefined>()
  const [minutes, setMinutes] = useState<Record<string, string>>({ text: '', reading: '' })
  const [documents, setDocuments] = useState<Record<string, string>>({ text: '', reading: '' })
  const [which, setWhich] = useState<'organized' | 'others'>('organized')
  const [failure, setFailure] = useState<string | undefined>()

  const load = useCallback(async (filter: Record<string, unknown>) => {
    const reply = await store.api.call<Report>('maintenance.documents', filter)
    if (reply.ok) { setReport(reply.result); setFailure(undefined) } else setFailure(reply.error.message)
  }, [store])
  useEffect(() => {
    let current = true
    void load({})
    void store.api.call<Tools>('maintenance.tools').then((reply) => { if (current && reply.ok) setTools(reply.result) })
    void store.api.call<Value>('maintenance.value').then((reply) => { if (current && reply.ok) setValue(reply.result) })
    return () => { current = false }
  }, [load, store])

  const show = () => { const filter = filterOf(typed); setApplied(filter); void load(filter) }
  const limits = (queue: string): Record<string, unknown> => {
    const found: Record<string, unknown> = {}
    if (Number(minutes[queue]) > 0) found.max_minutes = Number(minutes[queue])
    if (Number(documents[queue]) > 0) found.max_documents = Number(documents[queue])
    return found
  }
  const start = async (method: string, params: Record<string, unknown>) => {
    const reply = await store.api.call<Job>(method, params)
    if (reply.ok) onShowJob(reply.result.id)
    else setFailure(reply.error.message)
  }
  const runText = () => start('documents.reprocess', { ...(Object.keys(applied).length ? { filter: applied } : { failed: true }), ...limits('text') })
  const runReading = () => start('documents.enrich', { advisory: which === 'organized', ...(Object.keys(applied).length ? { filter: applied } : {}), ...limits('reading') })
  const long = (seconds: number): string => {
    const minutesAbout = Math.round(seconds / 60)
    if (minutesAbout < 1) return t('maint.time.less')
    return minutesAbout >= 120 ? t('maint.time.hours', { n: Math.round(minutesAbout / 60) }) : t('maint.time.minutes', { n: minutesAbout })
  }

  const limitsFor = (queue: 'text' | 'reading') => (
    <div>
      <label className={css.field}>{t('maint.minutes')}
        <input className={css.input} type="number" min="1" value={minutes[queue]} onChange={event => setMinutes({ ...minutes, [queue]: event.target.value })} />
      </label>
      <label className={css.field}>{t('maint.documents')}
        <input className={css.input} type="number" min="1" value={documents[queue]} onChange={event => setDocuments({ ...documents, [queue]: event.target.value })} />
      </label>
    </div>
  )
  const list = (found: Queue) => (
    <ul>{found.candidates.slice(0, 5).map(c => <li key={c.item_id}><strong>{c.filename}</strong><br /><span className={css.muted}>{c.why}</span></li>)}</ul>
  )

  return (
    <div>
      <p className={css.muted}>{t('maint.lead')}</p>
      {readOnly && <p className={css.banner}>{t('maint.readOnly')}</p>}
      {failure && <p className={css.error} role="alert">{t('common.error', { message: failure })}</p>}
      <div className={css.card} role="group" aria-label={t('maint.filter')}>
        <h3>{t('maint.filter')}</h3>
        <label className={css.field}>{t('maint.yearFrom')}<input className={css.input} inputMode="numeric" value={typed.yearFrom} onChange={event => setTyped({ ...typed, yearFrom: event.target.value })} /></label>
        <label className={css.field}>{t('maint.yearTo')}<input className={css.input} inputMode="numeric" value={typed.yearTo} onChange={event => setTyped({ ...typed, yearTo: event.target.value })} /></label>
        <label className={css.field}>{t('maint.identity')}<input className={css.input} value={typed.identity} onChange={event => setTyped({ ...typed, identity: event.target.value })} /></label>
        <label className={css.field}>{t('maint.tag')}<input className={css.input} value={typed.tag} onChange={event => setTyped({ ...typed, tag: event.target.value })} /></label>
        <p><button type="button" className={css.button} onClick={show}>{t('maint.show')}</button></p>
      </div>

      <div className={css.card} role="region" aria-label={t('maint.text.heading')}>
        <h3>{t('maint.text.heading')}</h3>
        <p className={css.muted}>{t('maint.text.lead')}</p>
        {report && report.text.totals.documents === 0 && <p>{t('maint.none')}</p>}
        {report && report.text.totals.documents > 0 && (
          <>
            <p>{t('maint.counts', { documents: report.text.totals.documents, pages: report.text.totals.pages, time: long(report.text.totals.seconds) })}</p>
            {list(report.text)}
            {!readOnly && <>{limitsFor('text')}<p><button type="button" className={`${css.button} ${css.primary}`} onClick={() => void runText()}>{t('maint.runText')}</button></p></>}
          </>
        )}
      </div>

      <div className={css.card} role="region" aria-label={t('maint.reading.heading')}>
        <h3>{t('maint.reading.heading')}</h3>
        <p className={css.muted}>{t('maint.reading.lead')}</p>
        {report && report.reading.totals.documents === 0 && <p>{t('maint.none')}</p>}
        {report && report.reading.totals.documents > 0 && (
          <>
            <p>{t('maint.readingCounts', { documents: report.reading.totals.documents, organized: report.reading.totals.organized, time: long(report.reading.totals.seconds) })}</p>
            {list(report.reading)}
            {!readOnly && (
              <>
                <label className={css.field}>{t('maint.which')}
                  <select className={css.select} value={which} onChange={event => setWhich(event.target.value as 'organized' | 'others')}>
                    <option value="organized">{t('maint.whichOrganized')}</option>
                    <option value="others">{t('maint.whichOthers')}</option>
                  </select>
                </label>
                {limitsFor('reading')}
                <p><button type="button" className={`${css.button} ${css.primary}`} onClick={() => void runReading()}>{t('maint.runReading')}</button></p>
              </>
            )}
          </>
        )}
      </div>

      <LibraryCard onShowJob={onShowJob} />

      {report && (
        <div className={css.card} role="region" aria-label={t('maint.ready.heading')}>
          <h3>{t('maint.ready.heading')}</h3>
          <p>{t('maint.ready.text', { count: report.readiness.with_text, total: report.readiness.documents })}</p>
          <p>{t('maint.ready.summary', { count: report.readiness.with_summary })}</p>
          <p>{t('maint.ready.embeddings', { count: report.readiness.with_embeddings })}</p>
          {!readOnly && <p><button type="button" className={css.button} onClick={() => void start('documents.embed', {})}>{t('maint.embed')}</button></p>}
        </div>
      )}

      {tools && (
        <div className={css.card} role="region" aria-label={t('maint.tools.heading')}>
          <h3>{t('maint.tools.heading')}</h3>
          <p>{tools.ocr.ready
            ? t('maint.tools.ocrReady', { versions: Object.entries(tools.ocr.versions).map(([k, v]) => `${k} ${v}`).join(', ') })
            : t('maint.tools.ocrMissing', { missing: tools.ocr.missing.join(', '), advice: tools.ocr.advice })}</p>
          <p>{tools.model.available
            ? t('maint.tools.modelReady', { model: tools.model.model ?? '', provider: tools.model.provider ?? '' })
            : t('maint.tools.modelNo', { message: tools.model.message ?? '' })}</p>
        </div>
      )}

      {value && (
        <div className={css.card} role="region" aria-label={t('maint.value.heading')}>
          <h3>{t('maint.value.heading')}</h3>
          {value.read === 0
            ? <p>{t('maint.value.none')}</p>
            : (
              <>
                <p>{t('maint.value.text', { read: value.read, dateAgree: value.date.agree, dateOf: value.date.of, authorAgree: value.author.agree, authorOf: value.author.of })}</p>
                <ul>{value.disagreements.slice(0, 10).map(d => <li key={`${d.filename}-${d.field}`}>{t('maint.value.differs', { filename: d.filename, field: d.field, name: d.name, model: d.model })}</li>)}</ul>
              </>
            )}
        </div>
      )}
    </div>
  )
}
