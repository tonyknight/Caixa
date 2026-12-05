import { useCallback, useEffect, useState } from 'react'
import type { CaixaKey } from '../locales.ts'
import type { Job } from '../api.ts'
import { useCaixa, useStore, useT } from '../hooks.tsx'
import css from '../caixa.module.css'

interface Folder { readonly id: number; readonly path: string; readonly scanned_at: string | null }
interface Status { readonly folder: Folder | null; readonly counts: { readonly ready: number; readonly leftover: number } }
interface Evidence { readonly part: string; readonly source: string; readonly quote: string | null; readonly page: number | null; readonly note: string }
interface Proposal {
  readonly file_id: number
  readonly name: string
  readonly proposed: string
  readonly confidence: number
  readonly state: 'proposed' | 'accepted' | 'edited' | 'skipped'
  readonly missing: readonly string[]
  readonly evidence: readonly Evidence[]
}
interface Counts { readonly proposed: number; readonly accepted: number; readonly edited: number; readonly skipped: number; readonly waiting: number }
interface Proposals { readonly folder: Folder | null; readonly counts: Counts; readonly proposals: readonly Proposal[] }
interface Rename { readonly id: number; readonly old_path: string; readonly new_path: string; readonly undone_at: string | null }

/** How a proposal's state is said (a table, so each key is written out). */
const STATES: Readonly<Record<string, CaixaKey>> = { proposed: 'lib.state.proposed', accepted: 'lib.state.accepted', edited: 'lib.state.edited', skipped: 'lib.state.skipped' }
/** The least confidence "Accept all confident" takes. */
const CONFIDENT = 0.9
const baseName = (path: string): string => path.split('/').pop() ?? path

/** The library workbench, in the Maintenance tab: scan a folder of PDFs outside the box, have names proposed for the
 * leftovers, review each with what it was read from, rename the accepted in place, and undo. */
export function LibraryCard({ onShowJob }: { onShowJob: (id: number) => void }) {
  const t = useT()
  const store = useStore()
  const { readOnly } = useCaixa()
  const [status, setStatus] = useState<Status | undefined>()
  const [review, setReview] = useState<Proposals | undefined>()
  const [renames, setRenames] = useState<readonly Rename[]>([])
  const [folder, setFolder] = useState('')
  const [minutes, setMinutes] = useState('')
  const [documents, setDocuments] = useState('')
  const [drafts, setDrafts] = useState<Record<number, string>>({})
  const [viewing, setViewing] = useState<Proposal | undefined>()
  const [failure, setFailure] = useState<string | undefined>()
  const [said, setSaid] = useState<string | undefined>()
  const [importing, setImporting] = useState(false)

  const load = useCallback(async () => {
    const [found, proposals, done] = await Promise.all([
      store.api.call<Status>('library.status', { limit: 0 }),
      store.api.call<Proposals>('library.proposals', { limit: 50 }),
      store.api.call<{ renames: readonly Rename[] }>('library.renames', { limit: 5 }),
    ])
    if (found.ok) setStatus(found.result)
    if (proposals.ok) {
      setReview(proposals.result)
      // a name being typed in a row stays through a reload, unless it is now the stored one
      setDrafts(typed => Object.fromEntries(Object.entries(typed).filter(([id, text]) => proposals.result.proposals.some(p => p.file_id === Number(id) && p.proposed !== text))))
    }
    if (done.ok) setRenames(done.result.renames)
  }, [store])
  useEffect(() => { void load() }, [load])

  const start = async (method: string, params: Record<string, unknown>) => {
    const reply = await store.api.call<Job>(method, params)
    if (reply.ok) { setFailure(undefined); onShowJob(reply.result.id) } else setFailure(reply.error.message)
  }
  const change = async (method: string, params: Record<string, unknown>) => {
    const reply = await store.api.call(method, params)
    if (reply.ok) setFailure(undefined); else setFailure(reply.error.message)
    await load()
  }
  const limits = (): Record<string, unknown> => ({ ...(Number(minutes) > 0 ? { max_minutes: Number(minutes) } : {}), ...(Number(documents) > 0 ? { max_documents: Number(documents) } : {}) })
  const accept = async () => {
    const reply = await store.api.call<{ accepted: number }>('library.accept', { min_confidence: CONFIDENT })
    if (reply.ok) { setFailure(undefined); setSaid(t('lib.accepted', { count: reply.result.accepted })) } else setFailure(reply.error.message)
    await load()
  }
  const undo = async () => {
    const reply = await store.api.call<{ restored: string }>('library.undo', {})
    if (reply.ok) { setFailure(undefined); setSaid(t('lib.restored', { name: baseName(reply.result.restored) })) } else setFailure(reply.error.message)
    await load()
  }
  const handOff = async () => {
    setImporting(false)
    await start('library.import', { confirm: true })
  }
  const latest = renames.find(r => !r.undone_at)
  const counts = review?.counts
  const nothing = !status?.folder
  const ready = (counts?.accepted ?? 0) + (counts?.edited ?? 0)

  return (
    <div className={css.card} role="region" aria-label={t('lib.heading')}>
      <h3>{t('lib.heading')}</h3>
      <p className={css.muted}>{t('lib.lead')}</p>
      {failure && <p className={css.error} role="alert">{t('common.error', { message: failure })}</p>}
      {said && <p role="status">{said}</p>}
      {!readOnly && (
        <div>
          <label className={css.field}>{t('lib.folder')}
            <input className={css.input} value={folder} onChange={event => setFolder(event.target.value)} />
          </label>
          <p>
            <button type="button" className={css.button} disabled={!folder.trim()} onClick={() => void start('library.scan', { folder: folder.trim() })}>{t('lib.scan')}</button>{' '}
            <button type="button" className={css.button} onClick={() => void load()}>{t('lib.refresh')}</button>
          </p>
        </div>
      )}
      {nothing && <p>{t('lib.none')}</p>}
      {status?.folder && (
        <>
          <p><strong>{status.folder.path}</strong></p>
          <p>{t('lib.counts', { ready: status.counts.ready, left: status.counts.leftover })}</p>
          {counts && <p>{t('lib.states', { proposed: counts.proposed, accepted: counts.accepted, edited: counts.edited, skipped: counts.skipped, waiting: counts.waiting })}</p>}
          {!readOnly && (
            <>
              <label className={css.field}>{t('maint.minutes')}
                <input className={css.input} type="number" min="1" value={minutes} onChange={event => setMinutes(event.target.value)} />
              </label>
              <label className={css.field}>{t('maint.documents')}
                <input className={css.input} type="number" min="1" value={documents} onChange={event => setDocuments(event.target.value)} />
              </label>
              <p><button type="button" className={`${css.button} ${css.primary}`} onClick={() => void start('library.analyze', limits())}>{t('lib.analyze')}</button></p>
            </>
          )}
        </>
      )}
      {review && review.proposals.length > 0 && (
        <>
          <table className={css.table}>
            <thead><tr><th>{t('lib.table.current')}</th><th>{t('lib.table.proposed')}</th><th>{t('lib.table.sure')}</th><th>{t('lib.table.state')}</th><th>{t('lib.table.evidence')}</th><th /></tr></thead>
            <tbody>
              {review.proposals.map(p => {
                const draft = drafts[p.file_id] ?? p.proposed
                return (
                  <tr key={p.file_id}>
                    <td>{p.name}</td>
                    <td>
                      <input className={css.input} aria-label={t('lib.nameFor', { name: p.name })} value={draft} disabled={readOnly}
                        onChange={event => setDrafts({ ...drafts, [p.file_id]: event.target.value })} />
                      {p.missing.length > 0 && <><br /><span className={css.badge}>{t('lib.missing', { parts: p.missing.join(', ') })}</span></>}
                    </td>
                    <td>{Math.round(p.confidence * 100)}%</td>
                    <td>{t(STATES[p.state] ?? STATES['proposed']!)}</td>
                    <td>
                      <details>
                        <summary>{t('lib.table.evidence')}</summary>
                        <ul>{p.evidence.map((row, at) => <li key={at}>{row.quote ? t('lib.evidence.quote', { part: row.part, source: row.source, quote: row.quote, page: row.page ?? '-', note: row.note }) : t('lib.evidence.note', { part: row.part, source: row.source, note: row.note })}</li>)}</ul>
                      </details>
                    </td>
                    <td>
                      <button type="button" className={css.link} onClick={() => setViewing(p)}>{t('lib.open')}</button>
                      {!readOnly && (
                        <>
                          {' '}
                          {draft !== p.proposed
                            ? <button type="button" className={css.button} onClick={() => void change('library.decide', { file_ids: [p.file_id], state: 'edited', name: draft })}>{t('lib.save')}</button>
                            : p.state !== 'accepted' && <button type="button" className={css.button} onClick={() => void change('library.decide', { file_ids: [p.file_id], state: 'accepted' })}>{t('lib.accept')}</button>}
                          {' '}
                          {p.state === 'skipped'
                            ? <button type="button" className={css.link} onClick={() => void change('library.decide', { file_ids: [p.file_id], state: 'proposed' })}>{t('lib.putBack')}</button>
                            : <button type="button" className={css.link} onClick={() => void change('library.decide', { file_ids: [p.file_id], state: 'skipped' })}>{t('lib.skip')}</button>}
                        </>
                      )}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
          {!readOnly && (
            <p>
              <button type="button" className={css.button} onClick={() => void accept()}>{t('lib.acceptConfident')}</button>{' '}
              <button type="button" className={`${css.button} ${css.primary}`} disabled={ready === 0} onClick={() => void start('library.rename', {})}>{t('lib.rename', { count: ready })}</button>
            </p>
          )}
        </>
      )}
      {status?.folder && status.counts.ready > 0 && !readOnly && (
        importing
          ? (
            <div className={css.banner} role="alertdialog" aria-label={t('lib.importConfirm', { count: status.counts.ready, folder: status.folder.path })}>
              <p>{t('lib.importConfirm', { count: status.counts.ready, folder: status.folder.path })}</p>
              <button type="button" className={`${css.button} ${css.primary}`} onClick={() => void handOff()}>{t('lib.importDo')}</button>
              {' '}<button type="button" className={css.button} onClick={() => setImporting(false)}>{t('people.cancel')}</button>
            </div>
            )
          : <p><button type="button" className={`${css.button} ${css.primary}`} onClick={() => setImporting(true)}>{t('lib.import', { count: status.counts.ready })}</button></p>
      )}
      {latest && (
        <p>
          {t('lib.last', { old: baseName(latest.old_path), name: baseName(latest.new_path) })}{' '}
          {!readOnly && <button type="button" className={css.button} onClick={() => void undo()}>{t('lib.undo')}</button>}
        </p>
      )}
      {viewing && (
        <div className={css.overlay} role="dialog" aria-label={t('lib.viewing', { name: viewing.name })}>
          <p><button type="button" className={css.button} onClick={() => setViewing(undefined)}>{t('lib.close')}</button> <strong>{viewing.name}</strong></p>
          <iframe title={viewing.name} src={`/library/${viewing.file_id}`} />
        </div>
      )}
    </div>
  )
}
