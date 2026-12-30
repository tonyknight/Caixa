import { useEffect, useMemo, useRef, useState } from 'react'
import type { AskedResult, CaixaResult, CollectorDescription, Job, PreviewResult } from '../api.ts'
import { DiagnosticsReport, Reasons } from '../components/Diagnostics.tsx'
import { FilePicker, InboxList } from '../components/FilePicker.tsx'
import { OptionsForm } from '../components/OptionsForm.tsx'
import { ProgressView, stagesOf } from '../components/Progress.tsx'
import { useCaixa, useStore, useT } from '../hooks.tsx'
import type { CaixaKey } from '../locales.ts'
import { answer, fields as formFields, initialValues, toOptions, type FormValues } from '../options-form.ts'
import { openMailWindow } from '../mail/types.ts'
import css from '../caixa.module.css'

type Step = 'source' | 'export' | 'input' | 'options' | 'preview' | 'run'
const STEPS: Step[] = ['source', 'export', 'input', 'options', 'preview', 'run']
/** The steps an unfinished import can be put back at (the preview is made again from the options). */
const RESTORABLE: Step[] = ['export', 'input', 'options']

/** Those that take in a folder, not an export of conversations: they have words of their own. */
const FOLDERS = new Set(['photos', 'audio', 'video', 'obsidian'])

/** The words for an importer. */
function useWords(collector: CollectorDescription) {
  const t = useT()
  return (key: CaixaKey, values?: Record<string, string | number>) =>
    t((FOLDERS.has(collector.id) ? [key, collector.id].join('.') : key) as CaixaKey, values)
}

/** A list of names that may be very long: the first few, and a button for the rest. */
function LongList({ items, first = 12 }: { items: readonly string[]; first?: number }) {
  const t = useT()
  const [all, setAll] = useState(false)
  const shown = all ? items : items.slice(0, first)
  return (
    <p>
      {shown.join(', ')}{items.length > shown.length ? ' … ' : ' '}
      {items.length > first && (
        <button type="button" className={css.link} onClick={() => setAll(!all)}>
          {all ? t('common.showFewer') : t('common.showAll', { count: items.length })}
        </button>
      )}
    </p>
  )
}

/** The import wizard: source → how to export → choose → options → preview → run → report. */
export function ImportPage({ onShowJob, onShowPeople }: { onShowJob: (job: number) => void; onShowPeople: () => void }) {
  const { box, readOnly } = useCaixa()
  const store = useStore()
  const t = useT()
  const [collectors, setCollectors] = useState<CollectorDescription[] | undefined>()
  const [step, setStep] = useState<Step>('source')
  const [collector, setCollector] = useState<CollectorDescription | undefined>()
  const [source, setSource] = useState('')
  const [values, setValues] = useState<FormValues>({})
  const [jobId, setJobId] = useState<number | undefined>()

  useEffect(() => {
    let current = true
    void store.api.collectors().then((reply) => { if (current && reply.ok) setCollectors(reply.result) })
    return () => { current = false }
  }, [store])

  // What a source is and what is asked about it, for a collector that looks at it first. An answer goes with its source.
  const [asked, setAsked] = useState<{ source: string; reply: CaixaResult<AskedResult> } | undefined>()
  const answered = useRef('') // the source that `values` are about
  const wanted = collector?.asks && step === 'options' && asked?.source !== source ? source : undefined
  useEffect(() => {
    if (!collector || wanted === undefined) return
    let current = true
    void store.api.ask(collector.id, wanted).then((reply) => {
      if (!current) return
      setAsked({ source: wanted, reply })
      if (!reply.ok) return
      const fresh = initialValues(formFields(reply.result.options_schema))
      const again = answered.current === wanted
      setValues(values => again ? { ...fresh, ...values } : fresh)
      answered.current = wanted
    })
    return () => { current = false }
  }, [store, collector, wanted])

  useEffect(() => { if (step === 'input') setAsked(undefined) }, [step]) // (looked at anew, should the folder be another by then)

  const schema = collector?.asks && asked?.source === source && asked.reply.ok ? asked.reply.result.options_schema : collector?.options_schema
  const fields = useMemo(() => schema ? formFields(schema) : [], [schema])
  const reset = () => { setStep('source'); setCollector(undefined); setSource(''); setJobId(undefined); setPicked(false); setAsked(undefined); answered.current = '' }

  // An import that was not finished is put back once, when its sources are known; after that, the
  // wizard keeps the store's copy up to date, so leaving this section and coming back (or stopping
  // Caixa and starting it again) loses nothing.
  const restored = useRef(false)
  const [picked, setPicked] = useState(false) // true when this wizard was put back from what was kept
  const justRestored = useRef(false)
  useEffect(() => {
    if (restored.current || !collectors) return
    restored.current = true
    const draft = store.getState().draft
    const found = draft && collectors.find(c => c.id === draft.collector)
    if (!draft || !found) return
    setPicked(true)
    justRestored.current = true // this render still shows the empty wizard: do not save it over the draft
    setCollector(found)
    setSource(draft.source)
    setValues({ ...initialValues(formFields(found.options_schema)), ...draft.values })
    answered.current = draft.source
    setStep(RESTORABLE.includes(draft.step as Step) ? (draft.step as Step) : 'options')
  }, [collectors, store])
  useEffect(() => {
    if (!restored.current) return // the kept draft has not been looked at yet
    if (justRestored.current) { justRestored.current = false; return }
    const going = collector && (RESTORABLE.includes(step) || step === 'preview')
    store.saveDraft(going ? { collector: collector.id, step: step === 'preview' ? 'options' : step, source, values } : null)
  }, [store, collectors, collector, step, source, values])

  if (!box) return <p className={css.banner}>{t('import.needBox')}</p>
  if (readOnly) return <p className={css.banner}>{t('import.readOnly')}</p>

  const choose = (picked: CollectorDescription) => {
    setCollector(picked)
    setValues(initialValues(formFields(picked.options_schema)))
    setStep('export')
  }

  return (
    <div className={css.section}>
      <h2>{t('import.heading')}</h2>
      {picked && step !== 'run' && (
        <p className={css.muted} role="status">
          {t('import.restored')}{' '}
          <button type="button" className={css.link} onClick={reset}>{t('import.restored.reset')}</button>
        </p>
      )}
      <ol className={css.steps} aria-label={t('import.steps')}>
        {STEPS.map((name, index) => (
          <li key={name} className={`${css.step} ${name === step ? css.stepCurrent : STEPS.indexOf(step) > index ? css.stepDone : ''}`}
              aria-current={name === step ? 'step' : undefined}>
            {t(`import.step.${name}` as CaixaKey)}
          </li>
        ))}
      </ol>
      {step === 'source' && <SourceStep collectors={collectors} onChoose={choose} />}
      {step === 'export' && collector && <ExportStep collector={collector} onBack={() => setStep('source')} onNext={() => setStep('input')} />}
      {step === 'input' && collector && (
        <InputStep collector={collector} value={source} onChange={setSource} onBack={() => setStep('export')} onNext={() => setStep('options')} />
      )}
      {step === 'options' && collector && (
        <OptionsStep collector={collector} source={source} asked={collector.asks ? asked?.source === source ? asked.reply : 'looking' : undefined} fields={fields} values={values} onChange={(name, value) => setValues(answer(fields, values, name, value))}
                     onBack={() => setStep('input')} onNext={() => setStep('preview')} />
      )}
      {step === 'preview' && collector && (
        <PreviewStep collector={collector} source={source} values={values} fields={fields} onBack={() => setStep('options')}
                     onStarted={(job) => { setJobId(job.id); setStep('run') }} />
      )}
      {step === 'run' && collector && jobId !== undefined && (
        <RunStep collector={collector} jobId={jobId} onAgain={reset} onShowJob={onShowJob} onShowPeople={onShowPeople} />
      )}
    </div>
  )
}

function SourceStep({ collectors, onChoose }: { collectors: CollectorDescription[] | undefined; onChoose: (c: CollectorDescription) => void }) {
  const t = useT()
  if (!collectors) return <p className={css.muted}>{t('common.loading')}</p>
  if (collectors.length === 0) return <p className={css.muted}>{t('import.source.none')}</p>
  return (
    <>
      <p>{t('import.source.lead')}</p>
      <ul className={css.grid}>
        {collectors.map(c => (
          <li key={c.id}>
            {c.id === 'mail' ? (
              // Mail is never imported whole: it is cleaned and sorted first, in its own window.
              <button type="button" className={css.choice} onClick={() => openMailWindow('clean')}>
                <strong>{c.name}</strong>
                <span>{t('import.source.mail')}</span>
              </button>
            ) : (
              <button type="button" className={css.choice} onClick={() => onChoose(c)}>
                <strong>{c.name}</strong>
                <span>{t('import.source.takes', { inputs: c.inputs.map(kind => t(`input.${kind}` as CaixaKey)).join(', ') })}</span>
              </button>
            )}
          </li>
        ))}
      </ul>
    </>
  )
}

function ExportStep({ collector, onBack, onNext }: { collector: CollectorDescription; onBack: () => void; onNext: () => void }) {
  const t = useT()
  const words = useWords(collector)
  return (
    <>
      <div className={css.card}>
        <h3>{words('import.export.heading', { name: collector.name })}</h3>
        <p className={css.howto}>{collector.how_to_export}</p>
      </div>
      <div className={`${css.actions} ${css.pinned}`}>
        <button type="button" className={css.button} onClick={onBack}>{t('common.back')}</button>
        <button type="button" className={`${css.button} ${css.primary}`} onClick={onNext}>{words('import.export.next')}</button>
      </div>
    </>
  )
}

function InputStep({ collector, value, onChange, onBack, onNext }: {
  collector: CollectorDescription; value: string; onChange: (path: string) => void; onBack: () => void; onNext: () => void
}) {
  const t = useT()
  const words = useWords(collector)
  const [browsing, setBrowsing] = useState(false)
  return (
    <>
      <h3>{words('import.input.heading')}</h3>
      <p className={css.muted}>{t('import.source.takes', { inputs: collector.inputs.map(kind => t(`input.${kind}` as CaixaKey)).join(', ') })}</p>
      <label className={css.field}>{words('import.input.typed')}
        <span className={css.help}>{words('import.input.typed.help')}</span>
        <input className={css.input} type="text" value={value} onChange={event => onChange(event.target.value)} />
      </label>
      <div className={css.actions}>
        <button type="button" className={css.button} onClick={() => setBrowsing(!browsing)} aria-expanded={browsing}>{t('import.input.browse')}</button>
      </div>
      {browsing && <FilePicker onPick={(path) => { onChange(path); setBrowsing(false) }} />}
      <h3>{t('import.input.inbox')}</h3>
      <p className={css.muted}>{t('import.input.inbox.lead')}</p>
      <InboxList onPick={onChange} />
      <div className={`${css.actions} ${css.pinned}`}>
        <button type="button" className={css.button} onClick={onBack}>{t('common.back')}</button>
        <button type="button" className={`${css.button} ${css.primary}`} disabled={value.trim() === ''} onClick={onNext}>{t('import.input.next')}</button>
      </div>
      {value.trim() === '' ? <p className={css.muted}>{words('import.input.none')}</p> : <p className={css.muted}>{t('import.input.chosen', { path: value })}</p>}
    </>
  )
}

/** What a source is: the first sentence says it, the others say more. */
function About({ lines }: { lines: readonly string[] }) {
  return <div className={css.card}>{lines.map((line, index) => <p key={line}>{index === 0 ? <strong>{line}</strong> : line}</p>)}</div>
}

function OptionsStep({ collector, source, asked, fields, values, onChange, onBack, onNext }: {
  collector: CollectorDescription; source: string; asked: CaixaResult<AskedResult> | 'looking' | undefined
  fields: ReturnType<typeof formFields>; values: FormValues; onChange: (name: string, value: string | boolean) => void; onBack: () => void; onNext: () => void
}) {
  const t = useT()
  const [shown, setShown] = useState(false)
  const { problems } = toOptions(fields, values)
  const refused = asked && asked !== 'looking' && !asked.ok ? asked.error.message : undefined
  const blocked = asked === 'looking' || refused !== undefined || Object.keys(problems).length > 0
  if (asked === 'looking' || refused !== undefined) {
    return (
      <>
        <h3>{t('import.options.heading')}</h3>
        {refused === undefined ? <p className={css.muted} role="status">{t('import.options.looking')}</p> : (
          <div className={css.error} role="alert">
            <strong>{t('import.options.refused')}</strong><br /><Reasons message={refused} />
            <DiagnosticsReport collector={collector.id} source={source} />
          </div>
        )}
        <div className={`${css.actions} ${css.pinned}`}>
          <button type="button" className={css.button} onClick={onBack}>{t('common.back')}</button>
        </div>
      </>
    )
  }
  return (
    <>
      <h3>{t('import.options.heading')}</h3>
      {asked && asked.ok && asked.result.about.length > 0 && <About lines={asked.result.about} />}
      {fields.length === 0 ? <p className={css.muted}>{t('import.options.none')}</p>
        : <OptionsForm fields={fields} values={values} problems={shown ? problems : {}} onChange={onChange} />}
      <div className={`${css.actions} ${css.pinned}`}>
        <button type="button" className={css.button} onClick={onBack}>{t('common.back')}</button>
        <button type="button" className={`${css.button} ${css.primary}`} onClick={() => { setShown(true); if (!blocked) onNext() }}>{t('import.options.next')}</button>
      </div>
    </>
  )
}

function PreviewStep({ collector, source, values, fields, onBack, onStarted }: {
  collector: CollectorDescription; source: string; values: FormValues; fields: ReturnType<typeof formFields>;
  onBack: () => void; onStarted: (job: Job) => void
}) {
  const store = useStore()
  const t = useT()
  const words = useWords(collector)
  const [preview, setPreview] = useState<PreviewResult | undefined>()
  const [failure, setFailure] = useState<string | undefined>()
  const [starting, setStarting] = useState(false)
  const { options } = useMemo(() => toOptions(fields, values), [fields, values])
  const { previews } = useCaixa()
  // Each preview has a token, so its progress can be followed and it can be stopped.
  const [watch, setWatch] = useState<{ token: string; startedAt: number } | undefined>()

  useEffect(() => {
    let current = true
    const token = `preview-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`
    setWatch({ token, startedAt: Date.now() })
    setPreview(undefined)
    setFailure(undefined)
    void store.api.preview(collector.id, source, options, token).then((reply) => {
      store.forgetPreview(token)
      if (!current) return
      if (reply.ok) setPreview(reply.result)
      else setFailure(reply.error.message)
    })
    return () => {
      // leaving while it is still counting: tell the worker to stop, it has nothing to show anyone
      if (current) { current = false; void store.api.cancelPreview(token) }
    }
  }, [store, collector.id, source, options])
  const counting = !preview && !failure

  const start = async () => {
    setStarting(true)
    const reply = await store.api.startImport(collector.id, source, options)
    if (reply.ok) { void store.refreshJobs(); onStarted(reply.result) }
    else { setFailure(reply.error.message); setStarting(false) }
  }

  return (
    <>
      <h3>{t('import.preview.heading')}</h3>
      {counting && (
        <div role="status">
          <p className={css.muted}>{words('import.preview.working')} {words('import.preview.long')}</p>
          {watch && <ProgressView step={previews[watch.token]} stages={stagesOf(collector.id, true)} startedAt={watch.startedAt} />}
        </div>
      )}
      {failure && (
        <div className={css.error} role="alert">
          <strong>{words('import.preview.error')}</strong><br /><Reasons message={failure} />
          <DiagnosticsReport collector={collector.id} source={source} />
        </div>
      )}
      {preview && (
        <div className={css.card}>
          {preview.about && preview.about.length > 0
            ? preview.about.map((line, index) => <p key={line}>{index === 0 ? <strong>{line}</strong> : line}</p>)
            : <>
                <p><strong>{words('import.preview.counts', { items: preview.items, conversations: preview.conversations })}</strong></p>
                {preview.first && preview.last && <p>{t('import.preview.range', { first: preview.first, last: preview.last })}</p>}
              </>}
          {preview.items === 0 && <p>{words('import.preview.nothing')}</p>}
          {preview.participants.length > 0 && <><h3>{t('import.preview.people')} ({preview.participants.length})</h3><LongList items={preview.participants} /></>}
          {preview.unresolved.length > 0 && (
            <>
              <h3>{t('import.preview.unresolved', { count: preview.unresolved.length })}</h3>
              <LongList items={preview.unresolved} />
              <p className={css.muted}>{t('import.preview.unresolved.help')}</p>
            </>
          )}
          {preview.warnings.length > 0 && <><h3>{t('import.preview.warnings')}</h3><ul>{preview.warnings.map(w => <li key={w}>{w}</li>)}</ul></>}
        </div>
      )}
      {preview?.blocked && (
        <div className={css.error} role="alert"><strong>{words('import.preview.error')}</strong><br />{preview.blocked}</div>
      )}
      <div className={`${css.actions} ${css.pinned}`}>
        <button type="button" className={css.button} onClick={onBack}>{counting ? t('import.preview.cancel') : t('common.back')}</button>
        <button type="button" className={`${css.button} ${css.primary}`} disabled={!preview || preview.items === 0 || !!preview.blocked || starting} onClick={() => void start()}>
          {t('import.preview.start')}
        </button>
      </div>
    </>
  )
}

function RunStep({ collector, jobId, onAgain, onShowJob, onShowPeople }: { collector: CollectorDescription; jobId: number; onAgain: () => void; onShowJob: (job: number) => void; onShowPeople: () => void }) {
  const { jobs } = useCaixa()
  const store = useStore()
  const t = useT()
  const words = useWords(collector)
  const job = jobs.find(candidate => candidate.id === jobId)

  if (!job || job.status === 'queued' || job.status === 'running') {
    const queued = !job || job.status === 'queued'
    return (
      <div className={css.card} role="status">
        <h3>{queued ? t('import.run.queued') : words('import.run.working', { name: collector.name })}</h3>
        {job && !queued && (
          <ProgressView stages={stagesOf(collector.id)} startedAt={job.started_at ? Date.parse(job.started_at) : Date.now()}
                        step={{ stage: job.stage ?? 'starting', current: job.current, total: job.total, message: job.message ?? '' }} />
        )}
        <div className={css.actions}>
          <button type="button" className={css.button} onClick={() => void store.api.cancel(jobId)}>{t('import.run.cancel')}</button>
        </div>
      </div>
    )
  }

  const result = job.result
  return (
    <div className={css.card}>
      {job.status === 'done' && result ? (
        <>
          <h3>{t('import.report.done')}</h3>
          <p>{words('import.report.counts', { inserted: result.inserted, updated: result.updated, unchanged: result.unchanged })}</p>
          <p>{t('import.report.pages', { count: result.pages })}</p>
          {(result.translated ?? 0) > 0 && <p>{t('import.report.translated', { count: result.translated! })}</p>}
          {result.unresolved.length > 0 && (
            <p>{t('import.report.unresolved', { count: result.unresolved.length })}{' '}
              <button type="button" className={css.link} onClick={onShowPeople}>{t('import.report.name')}</button></p>
          )}
          {result.session_log && <p>{t('import.report.sessionLog', { path: result.session_log })}</p>}
          {result.warnings.length > 0 && <><h3>{t('import.report.warnings')}</h3><ul>{result.warnings.map(w => <li key={w}>{w}</li>)}</ul></>}
        </>
      ) : job.status === 'failed' ? (
        <div className={css.error} role="alert">
          <strong>{t('import.report.failed')}</strong><br /><Reasons message={job.error ?? ''} />
          <DiagnosticsReport collector={job.collector ?? undefined} source={job.source ?? undefined} />
        </div>
      ) : job.status === 'cancelled' ? <p>{t('import.report.cancelled')}</p> : <p>{t('import.report.interrupted')}</p>}
      <div className={css.actions}>
        <button type="button" className={`${css.button} ${css.primary}`} onClick={onAgain}>{t('import.report.again')}</button>
        <button type="button" className={css.button} onClick={() => onShowJob(jobId)}>{t('import.report.job')}</button>
      </div>
    </div>
  )
}
