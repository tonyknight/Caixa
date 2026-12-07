import { useCallback, useEffect, useMemo, useState } from 'react'
import type { CaixaKey } from '../locales.ts'
import type { Job } from '../api.ts'
import { useCaixa, useStore, useT } from '../hooks.tsx'
import { JobProgress } from './JobProgress.tsx'
import css from '../caixa.module.css'

type Task = 'text' | 'summary' | 'embed'
interface Group { readonly identity: string; readonly category: string; readonly documents: number; readonly pages: number; readonly seconds: number; readonly seconds_with_workers: number }
interface Readiness { readonly documents: number; readonly with_text: number; readonly with_summary: number; readonly with_embeddings: number }
interface Groups { readonly groups: readonly Group[]; readonly workers: number; readonly readiness: Readiness }
interface Agreement { readonly agree: number; readonly of: number }
interface Trial { readonly id: number; readonly provider: string; readonly model: string; readonly rows: number; readonly kept: number; readonly agreement: { readonly date: Agreement; readonly author: Agreement } }
interface TrialRow {
  readonly item_id: string
  readonly filename: string | null
  readonly summary: string | null
  readonly model_date: string | null
  readonly model_author: string | null
  readonly date_agrees: number | null
  readonly author_agrees: number | null
  readonly error: string | null
}

/** The three tasks: the tab, and what each gives, changes and never changes (a table, so each key is written out). */
const TASKS: readonly { readonly task: Task; readonly tab: CaixaKey; readonly gives: CaixaKey; readonly changes: CaixaKey; readonly never: CaixaKey }[] = [
  { task: 'text', tab: 'mt.i.task.text', gives: 'mt.i.text.gives', changes: 'mt.i.text.changes', never: 'mt.i.text.never' },
  { task: 'summary', tab: 'mt.i.task.summary', gives: 'mt.i.summary.gives', changes: 'mt.i.summary.changes', never: 'mt.i.summary.never' },
  { task: 'embed', tab: 'mt.i.task.embed', gives: 'mt.i.embed.gives', changes: 'mt.i.embed.changes', never: 'mt.i.embed.never' },
]
const APPLE = 'apple'
const LOCAL = 'endpoint'

/** Improve the PDFs already in Caixa: who needs OCR, a summary or search by meaning, by identity, with the time for
 * the workers in Settings; run a task for the identities ticked; try a model on summaries before keeping any. */
export function ImproveSection({ onShowJob }: { onShowJob: (id: number) => void }) {
  const t = useT()
  const store = useStore()
  const { readOnly } = useCaixa()
  const [task, setTask] = useState<Task>('text')
  const [found, setFound] = useState<Groups | undefined>()
  const [picks, setPicks] = useState<Record<string, boolean>>({})
  const [query, setQuery] = useState('')
  const [minutes, setMinutes] = useState('')
  const [jobId, setJobId] = useState<number | undefined>()
  const [outcome, setOutcome] = useState<string | undefined>()
  const [failure, setFailure] = useState<string | undefined>()
  const [provider, setProvider] = useState(APPLE)
  const [trials, setTrials] = useState<readonly Trial[]>([])
  const [shown, setShown] = useState<number | undefined>()
  const [rows, setRows] = useState<readonly TrialRow[]>([])
  const [kept, setKept] = useState<Record<string, boolean>>({})
  const [compare, setCompare] = useState('')
  const [other, setOther] = useState<Readonly<Record<string, string | null>>>({})
  const [saved, setSaved] = useState<string | undefined>()

  const load = useCallback(async (which: Task) => {
    const reply = await store.api.call<Groups>('maintenance.groups', { task: which })
    if (reply.ok) { setFound(reply.result); setFailure(undefined) } else setFailure(reply.error.message)
  }, [store])
  const loadRows = useCallback(async (trial: number) => {
    const reply = await store.api.call<{ rows: readonly TrialRow[] }>('documents.summaries.trials', { trial })
    if (!reply.ok) return
    setRows(reply.result.rows)
    setKept(Object.fromEntries(reply.result.rows.filter(r => r.summary && !r.error).map(r => [r.item_id, true])))
  }, [store])
  const loadTrials = useCallback(async (show?: number) => {
    const reply = await store.api.call<{ trials: readonly Trial[] }>('documents.summaries.trials', {})
    if (!reply.ok) return
    setTrials(reply.result.trials)
    const next = show ?? reply.result.trials[0]?.id
    setShown(next)
    if (next !== undefined) void loadRows(next); else setRows([])
  }, [store, loadRows])

  useEffect(() => { setPicks({}); setQuery(''); setOutcome(undefined); void load(task) }, [task, load])
  useEffect(() => { if (task === 'summary') void loadTrials() }, [task, loadTrials])
  useEffect(() => {
    if (!compare) return
    void store.api.call<{ rows: readonly TrialRow[] }>('documents.summaries.trials', { trial: Number(compare) }).then(reply => {
      if (reply.ok) setOther(Object.fromEntries(reply.result.rows.map(r => [r.item_id, r.summary])))
    })
  }, [compare, store])

  const groups = found?.groups ?? []
  const visible = useMemo(() => groups.filter(g => (g.identity || t('mt.i.noIdentity')).toLowerCase().includes(query.trim().toLowerCase())), [groups, query, t])
  const chosen = groups.filter(g => picks[g.identity])
  const documents = chosen.reduce((n, g) => n + g.documents, 0)
  const seconds = chosen.reduce((n, g) => n + g.seconds_with_workers, 0)
  const workers = found?.workers ?? 1
  const long = (value: number): string => {
    const m = Math.round(value / 60)
    if (m < 1) return t('mt.i.time.less')
    if (m === 1) return t('mt.i.time.minute')
    return m >= 120 ? t('mt.i.time.hours', { n: Math.round(m / 60) }) : t('mt.i.time.minutes', { n: m })
  }
  const start = async (method: string, params: Record<string, unknown>) => {
    const reply = await store.api.call<Job>(method, params)
    if (reply.ok) { setFailure(undefined); setOutcome(undefined); setSaved(undefined); setJobId(reply.result.id) } else setFailure(reply.error.message)
  }
  const identities = chosen.map(g => g.identity)
  const run = () => {
    if (task === 'text') void start('documents.reprocess', { identities, ...(Number(minutes) > 0 ? { max_minutes: Number(minutes) } : {}) })
    else void start('documents.embed', { identities })
  }
  const tryModel = () => void start('documents.summaries.try', { identities, provider })
  const done = useCallback((job: Job) => {
    if (job.status !== 'done') return
    const result = (job.result ?? {}) as unknown as Record<string, number | string | undefined>
    if (job.kind === 'documents-summaries-try') {
      if (typeof result.trial === 'number') void loadTrials(result.trial)
    } else if (job.kind === 'documents-reprocess') {
      const left = Number(result.remaining ?? 0)
      setOutcome(t(left > 0 ? 'mt.i.ocr.doneMore' : 'mt.i.ocr.done', { read: Number(result.reprocessed ?? 0), improved: Number(result.improved ?? 0), failed: Number(result.failed ?? 0), left }))
    } else if (job.kind === 'documents-embed') {
      setOutcome(t('mt.i.embed.done', { embedded: Number(result.embedded ?? 0), failed: Number(result.failed ?? 0) }))
    }
    void load(task)
  }, [load, loadTrials, t, task])
  const keepTicked = async () => {
    if (shown === undefined) return
    const ids = Object.entries(kept).filter(([, on]) => on).map(([id]) => id)
    const reply = await store.api.call<{ kept: number }>('documents.summaries.keep', { trial: shown, item_ids: ids })
    if (reply.ok) { setFailure(undefined); setSaved(t('mt.i.keep.done', { count: reply.result.kept })); await load('summary'); await loadTrials(shown) } else setFailure(reply.error.message)
  }
  const current = trials.find(one => one.id === shown)
  const againWith = current?.provider === APPLE ? LOCAL : APPLE
  const info = TASKS.find(one => one.task === task)!

  return (
    <div>
      {failure && <p className={css.error} role="alert">{t('common.error', { message: failure })}</p>}
      {found && <p>{t('mt.i.header', { documents: found.readiness.documents, text: found.readiness.with_text, summary: found.readiness.with_summary, meaning: found.readiness.with_embeddings })}</p>}
      <div className={css.nav} role="tablist" aria-label={t('mt.i.tasks')}>
        {TASKS.map(one => (
          <button key={one.task} type="button" role="tab" aria-selected={task === one.task} className={`${css.tab} ${task === one.task ? css.tabActive : ''}`} onClick={() => setTask(one.task)}>{t(one.tab)}</button>
        ))}
      </div>
      <div className={css.card}>
        <p><strong>{t('mt.i.gives')}</strong> {t(info.gives)}</p>
        <p><strong>{t('mt.i.changes')}</strong> {t(info.changes)}</p>
        <p><strong>{t('mt.i.never')}</strong> {t(info.never)}</p>
      </div>
      {found && groups.length === 0 && <p>{t('mt.i.nothing')}</p>}
      {groups.length > 0 && (
        <>
          <label className={css.field}>{t('mt.i.search')}
            <input className={css.input} value={query} onChange={event => setQuery(event.target.value)} />
          </label>
          <p>
            <button type="button" className={css.button} disabled={readOnly} onClick={() => setPicks({ ...picks, ...Object.fromEntries(visible.map(g => [g.identity, true])) })}>{t('mt.i.all')}</button>{' '}
            <button type="button" className={css.button} disabled={readOnly} onClick={() => setPicks({})}>{t('mt.i.none')}</button>
          </p>
          <table className={css.table} aria-label={t('mt.i.table')}>
            <thead><tr><th /><th>{t('mt.i.col.identity')}</th><th>{t('mt.i.col.category')}</th><th>{t('mt.i.col.documents')}</th><th>{t('mt.i.col.pages')}</th><th>{t('mt.i.col.time')}</th></tr></thead>
            <tbody>
              {visible.map(g => (
                <tr key={g.identity}>
                  <td><input type="checkbox" aria-label={t('mt.i.pick', { name: g.identity || t('mt.i.noIdentity') })} checked={picks[g.identity] === true} disabled={readOnly}
                    onChange={event => setPicks({ ...picks, [g.identity]: event.target.checked })} /></td>
                  <td>{g.identity || t('mt.i.noIdentity')}</td>
                  <td>{g.category}</td>
                  <td>{g.documents}</td>
                  <td>{g.pages}</td>
                  <td>{long(g.seconds_with_workers)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p>{t('mt.i.selected', { identities: chosen.length, total: groups.length, documents, time: long(seconds), workers })}</p>
          {!readOnly && task === 'text' && (
            <>
              <label className={css.field}>{t('mt.i.minutes')}
                <input className={css.input} type="number" min="1" value={minutes} onChange={event => setMinutes(event.target.value)} />
              </label>
              <p><button type="button" className={`${css.button} ${css.primary}`} disabled={chosen.length === 0} onClick={run}>{t('mt.i.run.text')}</button></p>
            </>
          )}
          {!readOnly && task === 'embed' && <p><button type="button" className={`${css.button} ${css.primary}`} disabled={chosen.length === 0} onClick={run}>{t('mt.i.run.embed')}</button></p>}
          {!readOnly && task === 'summary' && (
            <>
              <p className={css.muted}>{t('mt.i.try.lead')}</p>
              <label className={css.field}>{t('mt.i.model')}
                <select className={css.select} value={provider} onChange={event => setProvider(event.target.value)}>
                  <option value={APPLE}>{t('mt.i.model.apple')}</option>
                  <option value={LOCAL}>{t('mt.i.model.local')}</option>
                </select>
              </label>
              <p><button type="button" className={`${css.button} ${css.primary}`} disabled={chosen.length === 0} onClick={tryModel}>{t('mt.i.try')}</button></p>
            </>
          )}
        </>
      )}
      <JobProgress jobId={jobId} onDone={done} onShowJob={onShowJob} />
      {outcome && <p role="status">{outcome}</p>}
      {saved && <p role="status">{saved}</p>}
      {task === 'summary' && current && (
        <div className={css.card} role="region" aria-label={t('mt.i.trial', { id: current.id })}>
          <h3>{t('mt.i.trial', { id: current.id })}</h3>
          <p>{t('mt.i.trial.line', { model: current.model, provider: current.provider, rows: current.rows, dateAgree: current.agreement.date.agree, dateOf: current.agreement.date.of, authorAgree: current.agreement.author.agree, authorOf: current.agreement.author.of })}</p>
          {trials.length > 1 && (
            <label className={css.field}>{t('mt.i.compare')}
              <select className={css.select} value={compare} onChange={event => setCompare(event.target.value)}>
                <option value="">{t('mt.i.compare.none')}</option>
                {trials.filter(one => one.id !== current.id).map(one => <option key={one.id} value={String(one.id)}>{t('mt.i.compare.one', { id: one.id, model: one.model })}</option>)}
              </select>
            </label>
          )}
          <table className={css.table}>
            <thead><tr><th /><th>{t('mt.i.col.document')}</th><th>{t('mt.i.col.summary')}</th>{compare && <th>{t('mt.i.compare.one', { id: compare, model: trials.find(one => String(one.id) === compare)?.model ?? '' })}</th>}</tr></thead>
            <tbody>
              {rows.map(r => (
                <tr key={r.item_id}>
                  <td><input type="checkbox" aria-label={t('mt.i.keepRow', { name: r.filename ?? r.item_id })} checked={kept[r.item_id] === true} disabled={readOnly || !r.summary || !!r.error}
                    onChange={event => setKept({ ...kept, [r.item_id]: event.target.checked })} /></td>
                  <td>{r.filename ?? r.item_id}</td>
                  <td>
                    {r.summary ? <p>{r.summary}</p> : r.error && <p className={css.muted}>{r.error}</p>}
                    {r.date_agrees === 1 && <span className={css.badge}>{t('mt.i.dateAgrees')}</span>}
                    {r.date_agrees === 0 && <span className={css.badge}>{t('mt.i.dateDiffers', { date: r.model_date ?? '' })}</span>}
                    {r.author_agrees === 1 && <span className={css.badge}>{t('mt.i.authorAgrees')}</span>}
                    {r.author_agrees === 0 && <span className={css.badge}>{t('mt.i.authorDiffers', { author: r.model_author ?? '' })}</span>}
                  </td>
                  {compare && <td>{other[r.item_id] ?? ''}</td>}
                </tr>
              ))}
            </tbody>
          </table>
          {!readOnly && (
            <p>
              <button type="button" className={`${css.button} ${css.primary}`} disabled={Object.values(kept).every(on => !on)} onClick={() => void keepTicked()}>{t('mt.i.keep', { count: Object.values(kept).filter(Boolean).length })}</button>{' '}
              <button type="button" className={css.button} onClick={() => void start('documents.summaries.try', { item_ids: rows.map(r => r.item_id), provider: againWith })}>{t('mt.i.again', { model: t(againWith === APPLE ? 'mt.i.model.apple' : 'mt.i.model.thelocal') })}</button>
            </p>
          )}
        </div>
      )}
    </div>
  )
}
