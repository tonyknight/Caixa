import { useEffect, useState } from 'react'
import type { Job, JobLog, MailReadResult, UndoInfo } from '../api.ts'
import { useCaixa, useStore, useT } from '../hooks.tsx'
import type { CaixaKey } from '../locales.ts'
import type { CleanWritten } from '../mail/types.ts'
import css from '../caixa.module.css'

const ACTIVE = new Set(['queued', 'running'])

/** What a time-boxed OCR or reading run reports (see `caixa.documents.limits`). */
interface TimeBoxed { readonly done: number; readonly remaining: number; readonly stopped_by: string }
const STOPS: Readonly<Record<string, CaixaKey>> = { documents: 'jobs.stop.documents', minutes: 'jobs.stop.minutes', failures: 'jobs.stop.failures', unavailable: 'jobs.stop.unavailable', finished: 'jobs.stop.finished' }
/** What a scan of a folder of PDFs reports (see `caixa.library.scan`). */
interface LibraryScan { readonly seen: number; readonly ready: number; readonly leftover: number; readonly new: number; readonly changed: number; readonly gone: number }
/** What renaming in place reports (see `caixa.library.rename`). */
interface LibraryRenamed { readonly renamed: number; readonly refused: readonly unknown[] }
const scanText = (r: LibraryScan) => ({ seen: r.seen, ready: r.ready, left: r.leftover, fresh: r.new, changed: r.changed, gone: r.gone })
/** What looking after the photos found (see `caixa.photos.upkeep`). */
interface PhotosFound { readonly added: number; readonly changed: number; readonly moved: number; readonly missing: number; readonly found: number }
/** What asking the sources about a vault's artists brought (see `caixa.vaults.upkeep.answered`). */
interface LookedUp { readonly found: number; readonly nobody: number; readonly to_check: number }
/** What looking after a vault of audio or of video found (see `caixa.vaults.upkeep`), in the same words. */
const vaultLine = (t: ReturnType<typeof useT>, job: Job): string => {
  const { audio, video, looked_up, warnings } = job.result as unknown as { audio?: PhotosFound; video?: PhotosFound; looked_up?: LookedUp; warnings?: readonly string[] }
  const found = audio ?? video
  return [looked_up && t('jobs.lookedUp', { found: looked_up.found, nobody: looked_up.nobody }), !!looked_up?.to_check && t('jobs.toCheck', { count: looked_up.to_check }), found && t('jobs.photos', { added: found.added, changed: found.changed, moved: found.moved, missing: found.missing, found: found.found }), ...warnings ?? []].filter(Boolean).join(' ')
}
/** What moving the videos out of the photos came to (see `caixa.photos.videos.run`). */
interface VideosMoved { readonly vault: string; readonly videos: number; readonly playlists: number; readonly left: number }
const photosLine = (t: ReturnType<typeof useT>, job: Job): string => {
  const { moved_videos: went, warnings } = job.result as unknown as { moved_videos?: VideosMoved; warnings?: readonly string[] }
  if (went) return [t('jobs.photosVideos', { count: went.videos, vault: went.vault }), !!went.playlists && t('jobs.photosVideos.lists', { count: went.playlists }), ...warnings ?? []].filter(Boolean).join(' ')
  const found = (job.result as unknown as { photos?: PhotosFound }).photos
  return found ? t('jobs.photos', { added: found.added, changed: found.changed, moved: found.moved, missing: found.missing, found: found.found }) : t('jobs.photosMaps')
}
/** What drawing the notes again came to (see `Service._draw_notes`). */
const notesLine = (t: ReturnType<typeof useT>, job: Job): string => {
  const { pages, warnings } = job.result as unknown as { pages: number; warnings?: readonly string[] }
  return [t('jobs.notesDrawn', { count: pages.toLocaleString() }), ...warnings ?? []].join(' ')
}
const boxed = (job: Job): boolean => (job.kind === 'documents-reprocess' || job.kind === 'documents-enrich' || job.kind === 'library-analyze') && typeof (job.result as unknown as TimeBoxed | null)?.remaining === 'number'
const boxedLine = (t: ReturnType<typeof useT>, run: TimeBoxed): string => {
  const why = t(STOPS[run.stopped_by] ?? STOPS['finished']!)
  return run.remaining > 0 ? t('jobs.timeBoxed', { done: run.done, left: run.remaining, why }) : t('jobs.timeBoxedNone', { done: run.done, why })
}

function Log({ job }: { job: Job }) {
  const store = useStore()
  const t = useT()
  const [log, setLog] = useState<JobLog | undefined>()
  // Re-read while the job runs (its stage changes) and once more when it ends.
  useEffect(() => {
    let current = true
    void store.api.jobLog(job.id).then((reply) => { if (current && reply.ok) setLog(reply.result) })
    return () => { current = false }
  }, [store, job.id, job.status, job.stage])
  if (!log) return <p className={css.muted}>{t('jobs.log.loading')}</p>
  return (
    <>
      {log.truncated && <p className={css.muted}>{t('jobs.log.truncated')}</p>}
      {log.text.trim() === '' ? <p className={css.muted}>{t('jobs.log.empty')}</p> : <pre className={css.log} tabIndex={0}>{log.text}</pre>}
    </>
  )
}

function Details({ job }: { job: Job }) {
  const t = useT()
  const options = Object.entries(job.options)
  return (
    <div className={css.card} role="region" aria-label={t('jobs.details', { id: job.id })}>
      <h3>{t('jobs.details', { id: job.id })}</h3>
      <p>{job.source}</p>
      {options.length > 0 && <><h3>{t('jobs.options')}</h3><ul>{options.map(([name, value]) => <li key={name}>{name}: {String(value)}</li>)}</ul></>}
      {job.result && job.kind === 'mail-read' && <><h3>{t('jobs.result')}</h3><p>{t('jobs.mailRead', { mails: (job.result as unknown as MailReadResult).mails })}</p></>}
      {job.result && (job.kind === 'mail-clean' || job.kind === 'mail-reduce') && <><h3>{t('jobs.result')}</h3><p>{t('jobs.mailClean', { mails: (job.result as unknown as CleanWritten).mails, left: (job.result as unknown as CleanWritten).left_out })}</p></>}
      {job.result && job.kind === 'mail-summarize' && <><h3>{t('jobs.result')}</h3><p>{t('jobs.summaries', { written: (job.result as unknown as { written: number }).written, left: (job.result as unknown as { left: number }).left })}</p></>}
      {job.result && job.kind === 'library-scan' && <><h3>{t('jobs.result')}</h3><p>{t('jobs.libraryScan', scanText(job.result as unknown as LibraryScan))}</p></>}
      {job.result && job.kind === 'library-rename' && <><h3>{t('jobs.result')}</h3><p>{t('jobs.libraryRenamed', { renamed: (job.result as unknown as LibraryRenamed).renamed, refused: (job.result as unknown as LibraryRenamed).refused.length })}</p></>}
      {job.result && boxed(job) && <><h3>{t('jobs.result')}</h3><p>{boxedLine(t, job.result as unknown as TimeBoxed)}</p></>}
      {job.result && job.kind.startsWith('photos-') && <><h3>{t('jobs.result')}</h3><p>{photosLine(t, job)}</p></>}
      {job.result && /^(audio|video)-/.test(job.kind) && <><h3>{t('jobs.result')}</h3><p>{vaultLine(t, job)}</p></>}
      {job.result && job.kind.startsWith('obsidian-') && <><h3>{t('jobs.result')}</h3><p>{notesLine(t, job)}</p></>}
      {job.result && !boxed(job) && !/^(photos|audio|video|obsidian)-/.test(job.kind) && job.kind !== 'library-scan' && job.kind !== 'library-rename' && job.kind !== 'mail-read' && job.kind !== 'mail-clean' && job.kind !== 'mail-reduce' && job.kind !== 'mail-summarize' && <><h3>{t('jobs.result')}</h3><p>{t('import.report.counts', { inserted: job.result.inserted, updated: job.result.updated, unchanged: job.result.unchanged })}</p></>}
      {job.result && job.kind === 'import' && (job.result as unknown as { library?: { leftover: number; ready: number } }).library && <p>{t('jobs.libraryLeft', { left: (job.result as unknown as { library: { leftover: number } }).library.leftover, ready: (job.result as unknown as { library: { ready: number } }).library.ready })}</p>}
      {job.kind === 'mail-import' && (() => {
        const said = (job.result as unknown as { summaries?: { written: number; reason?: string | null } } | null)?.summaries
        return said && !said.written && said.reason && said.reason !== 'nothing_new' ? <p>{t(`mail.summaries.${said.reason}` as never)}</p> : null
      })()}
      {job.error && <div className={css.error} role="alert"><strong>{t('jobs.error')}</strong><br />{job.error}</div>}
      <h3>{t('jobs.log')}</h3>
      <Log job={job} />
    </div>
  )
}

/** Running and finished imports, with cancel and each job's log. */
/** The newest import, with a way to take it back (asked twice: it removes things). */
function UndoLast() {
  const { jobs, names, readOnly, boxVersion } = useCaixa()
  const store = useStore()
  const t = useT()
  const [info, setInfo] = useState<UndoInfo | undefined>()
  const [asking, setAsking] = useState(false)
  const [note, setNote] = useState<string | undefined>()
  const busy = jobs.some(job => ACTIVE.has(job.status) && !job.kind.endsWith('-lookup')) // (looking up goes on beside whatever is done)
  const finished = jobs.filter(job => !ACTIVE.has(job.status)).length
  useEffect(() => {
    let current = true
    void store.api.undoInfo().then((reply) => { if (current && reply.ok) setInfo(reply.result) })
    return () => { current = false }
  }, [store, finished, boxVersion])
  if (!info || readOnly) return null
  if (info.job === null) {
    return info.blocked == null ? null : (
      <div className={css.card} role="region" aria-label={t('undo.heading')}>
        <h3>{t('undo.heading')}</h3>
        <p>{t('undo.blocked', { job: info.blocked })}</p>
        <p className={css.muted}>{info.reason}</p>
      </div>
    )
  }
  const undo = async () => {
    setAsking(false)
    const reply = await store.api.undo()
    setNote(reply.ok ? t('undo.started') : t('undo.failed', { message: reply.error.message }))
    if (reply.ok) void store.refreshJobs()
  }
  return (
    <div className={css.card} role="region" aria-label={t('undo.heading')}>
      <h3>{t('undo.heading')}</h3>
      <p>{t('undo.what', { job: info.job, name: (info.collector && names[info.collector]) || info.collector || '', source: info.source ?? '' })}</p>
      <p className={css.muted}>{t((['photos', 'audio', 'video', 'obsidian'].includes(info.collector ?? '') ? `undo.lead.${info.collector}` : 'undo.lead') as CaixaKey)}</p>
      {info.since?.map(line => <p key={line} className={css.banner}>{line}</p>)}
      {(info.people_changes ?? 0) > 0 && <p className={css.banner}>{t('undo.people', { count: info.people_changes ?? 0 })}</p>}
      {note && <p role="status">{note}</p>}
      <div className={css.actions}>
        {asking ? (
          <>
            <button type="button" className={`${css.button} ${css.primary}`} onClick={() => void undo()}>{t('undo.confirm')}</button>
            <button type="button" className={css.button} onClick={() => setAsking(false)}>{t('undo.keep')}</button>
          </>
        ) : <button type="button" className={css.button} disabled={busy} onClick={() => { setNote(undefined); setAsking(true) }}>{t('undo.start')}</button>}
      </div>
    </div>
  )
}

export function JobsPage({ selected, onSelect }: { selected: number | undefined; onSelect: (job: number | undefined) => void }) {
  const { jobs, names, readOnly } = useCaixa()
  const store = useStore()
  const t = useT()
  useEffect(() => { void store.loadNames(); void store.refreshJobs() }, [store])
  const current = jobs.find(job => job.id === selected)

  return (
    <div className={css.section}>
      <h2>{t('jobs.heading')}</h2>
      <UndoLast />
      {jobs.length === 0 ? <p className={css.muted}>{t('jobs.none')}</p> : (
        <table className={css.table}>
          <thead><tr><th>#</th><th>{t('jobs.source')}</th><th>{t('jobs.status')}</th><th>{t('jobs.started')}</th><th /></tr></thead>
          <tbody>
            {jobs.map(job => (
              <tr key={job.id}>
                <td>{job.id}</td>
                <td>{job.kind === 'import' ? ((job.collector && names[job.collector]) || job.collector) : t(`jobs.kind.${job.kind}` as CaixaKey)}<br /><span className={css.muted}>{job.source}</span></td>
                <td>
                  <span className={css.badge}>{t(`status.${job.status}` as CaixaKey)}</span>
                  {job.result?.undone && <> <span className={css.badge}>{t('jobs.undone')}</span></>}
                  {job.status === 'running' && job.stage && <><br /><span className={css.muted}>{t(`stage.${job.stage}` as CaixaKey)}{job.message ? ` — ${job.message}` : ''}</span></>}
                </td>
                <td>{job.started_at ? new Date(job.started_at).toLocaleString() : ''}</td>
                <td>
                  <button type="button" className={css.link} onClick={() => onSelect(job.id === selected ? undefined : job.id)} aria-expanded={job.id === selected}>
                    {t('jobs.select')}<span className="sr-only"> {job.id}</span>
                  </button>
                  {ACTIVE.has(job.status) && <> <button type="button" className={css.link} onClick={() => void store.api.cancel(job.id)}>{t('jobs.cancel')}</button></>}
                  {job.kind === 'import' && !ACTIVE.has(job.status) && !readOnly && (
                    <> <button type="button" className={css.link} onClick={() => void store.api.again(job.id).then(() => store.refreshJobs())}>{t('jobs.again')}<span className="sr-only"> {job.id}</span></button></>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {current && <Details job={current} />}
    </div>
  )
}
