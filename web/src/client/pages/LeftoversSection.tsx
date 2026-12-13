import { memo, useCallback, useEffect, useMemo, useRef, useState, type MouseEvent as ReactMouseEvent } from 'react'
import type { CaixaKey } from '../locales.ts'
import type { Job } from '../api.ts'
import { useCaixa, useStore, useT } from '../hooks.tsx'
import { JobProgress } from './JobProgress.tsx'
import css from '../caixa.module.css'

interface Folder { readonly id: number; readonly path: string }
interface Left { readonly id: number; readonly name: string; readonly reason: string | null }
interface Status { readonly folder: Folder | null; readonly counts: { readonly ready: number; readonly leftover: number }; readonly files: readonly Left[] }
interface Evidence { readonly part: string; readonly source: string; readonly quote: string | null; readonly page: number | null; readonly note: string }
type Group = 'ready' | 'partial' | 'none'
interface Proposal {
  readonly file_id: number
  readonly name: string
  readonly proposed: string
  readonly confidence: number
  readonly group: Group
  readonly missing: readonly string[]
  readonly evidence: readonly Evidence[]
}
interface Review { readonly folder: Folder | null; readonly counts: { readonly groups: Readonly<Record<Group, number>> }; readonly proposals: readonly Proposal[] }
interface Tools { readonly model: { readonly available: boolean; readonly model?: string } }
/** What a look and a hand-off report (see `caixa.library.analyze.look` and `Service._library_handoff`). */
interface Result {
  readonly scan?: { readonly seen: number }
  readonly ready?: number
  readonly leftover?: number
  readonly analyzed?: number
  readonly renamed?: number
  readonly inserted?: number
  readonly refused?: readonly { readonly name: string | null; readonly why: string }[]
  readonly library?: { readonly leftover: number; readonly ready: number }
  readonly pending?: { readonly changes: number }
}

/** The groups, their tab and their help (a table, so each key is written out). */
const GROUPS: readonly { readonly group: Group; readonly tab: CaixaKey; readonly help: CaixaKey }[] = [
  { group: 'ready', tab: 'mt.l.group.ready', help: 'mt.l.group.ready.help' },
  { group: 'partial', tab: 'mt.l.group.partial', help: 'mt.l.group.partial.help' },
  { group: 'none', tab: 'mt.l.group.none', help: 'mt.l.group.none.help' },
]
/** How the proposals are put in order, as `library.proposals` takes it: the surest first, the least sure first, or by file. */
type Sort = 'confidence' | 'confidence_asc' | 'name'
/** The proposed-name column: where it starts, the least and the most it can be, how a key moves it, and what is
 * remembered. The other columns are fixed (px) so the table is as wide as its columns and scrolls when it must. */
const WIDTH_START = 440
const WIDTH_LEAST = 160
const WIDTH_MOST = 2400
const WIDTH_KEY = 24
const WIDTH_PER_CHARACTER = 8
const WIDTH_STORED = 'caixa.leftovers.nameWidth'
const OTHER_COLUMNS = { tick: 48, file: 260, sure: 80, why: 180, open: 80 } as const
const clampWidth = (value: number): number => Math.min(WIDTH_MOST, Math.max(WIDTH_LEAST, Math.round(value)))
const storedWidth = (): number => {
  try { const stored = Number(localStorage.getItem(WIDTH_STORED)); return stored > 0 ? clampWidth(stored) : WIDTH_START } catch { return WIDTH_START }
}
/** How sure a proposal must be to be ticked for the person. */
const CONFIDENT = 0.9
const MOST = 300
/** Whether a name is one the organized import takes: (YYYY), (YYYY-MM) or (YYYY-MM-DD), then a subject, then an author in brackets. */
const looksReady = (name: string): boolean => /^\((\d{4}(?:-\d{2}){0,2})\)\s+\S.*\([^()]+\)/.test(name.trim())

interface LeftoverRowProps {
  readonly proposal: Proposal
  readonly name: string
  readonly ticked: boolean
  readonly readOnly: boolean
  readonly onTick: (p: Proposal, event: ReactMouseEvent<HTMLInputElement>) => void
  readonly onRename: (fileId: number, value: string) => void
  readonly onOpen: (p: Proposal) => void
  readonly t: ReturnType<typeof useT>
}

export const LeftoverRow = memo(function LeftoverRow({
  proposal: p, name, ticked, readOnly, onTick, onRename, onOpen, t,
}: LeftoverRowProps) {
  const ready = looksReady(name)
  return (
    <tr>
      <td>
        <input type="checkbox" aria-label={t('mt.l.tick', { name: p.name })} checked={ticked} disabled={readOnly || !ready}
          onChange={() => undefined} onClick={event => onTick(p, event)} />
      </td>
      <td className={css.breakAll}>{p.name}</td>
      <td>
        <input className={`${css.input} ${css.nameBox}`} aria-label={t('mt.l.nameFor', { name: p.name })} value={name} disabled={readOnly}
          onChange={event => onRename(p.file_id, event.target.value)} />
        {p.missing.length > 0 && <><br /><span className={css.badge}>{t('mt.l.missing', { parts: p.missing.join(', ') })}</span></>}
        {!ready && <><br /><span className={css.muted}>{t('mt.l.notReady')}</span></>}
      </td>
      <td>{Math.round(p.confidence * 100)}%</td>
      <td>
        <details>
          <summary>{t('mt.l.col.why')}</summary>
          <ul>{p.evidence.map((row, at) => <li key={at}>{row.quote ? t('mt.l.evidence.quote', { part: row.part, source: row.source, quote: row.quote, page: row.page ?? '-', note: row.note }) : t('mt.l.evidence.note', { part: row.part, source: row.source, note: row.note })}</li>)}</ul>
        </details>
      </td>
      <td><button type="button" className={css.link} onClick={() => onOpen(p)}>{t('mt.l.open')}</button></td>
    </tr>
  )
})

/** Name the PDFs an import left behind: look at a folder, see what was found in three groups, rename and import the
 * ones ticked in one step, and see what is left. */
export function LeftoversSection({ onShowJob }: { onShowJob: (id: number) => void }) {
  const t = useT()
  const store = useStore()
  const { readOnly } = useCaixa()
  const [folder, setFolder] = useState('')
  const [group, setGroup] = useState<Group>('ready')
  const [sort, setSort] = useState<Sort>('confidence')
  const [nameWidth, setNameWidth] = useState(storedWidth)
  const [status, setStatus] = useState<Status | undefined>()
  const [review, setReview] = useState<Review | undefined>()
  const [tools, setTools] = useState<Tools | undefined>()
  const [ticks, setTicks] = useState<Record<number, boolean>>({})
  const [names, setNames] = useState<Record<number, string>>({})
  const [jobId, setJobId] = useState<number | undefined>()
  const [asking, setAsking] = useState(false)
  const [outcome, setOutcome] = useState<string | undefined>()
  const [refused, setRefused] = useState<readonly string[]>([])
  const [handedOff, setHandedOff] = useState(false)
  const [viewing, setViewing] = useState<Proposal | undefined>()
  const [failure, setFailure] = useState<string | undefined>()
  const [pagesWaiting, setPagesWaiting] = useState(false)
  const [pagesNote, setPagesNote] = useState<string | undefined>()
  const seen = useRef(new Set<number>())
  const kind = useRef<'look' | 'handoff' | 'update'>('look')
  const anchor = useRef<number | undefined>(undefined)  // (where a run to tick with Shift began)
  const scope = useRef<string | undefined>(undefined)  // (the folder shown: the one last looked at; none yet means the newest scanned)
  const looking = useRef(false)  // (a look is running: nothing of an earlier run is read or shown meanwhile)
  const [lookingNow, setLookingNow] = useState(false)
  const [loadingMore, setLoadingMore] = useState(false)
  const shownRef = useRef<readonly Proposal[]>([])
  const namesRef = useRef<Record<number, string>>({})
  namesRef.current = names

  const load = useCallback(async (which: Group, order: Sort) => {
    if (looking.current) return
    const where = scope.current ? { folder: scope.current } : {}
    const [found, proposals] = await Promise.all([
      store.api.call<Status>('library.status', { status: 'leftover', limit: 50, ...where }),
      store.api.call<Review>('library.proposals', { group: which, limit: MOST, offset: 0, sort: order, ...where }),
    ])
    if (looking.current) return
    if (found.ok) setStatus(found.result)
    if (proposals.ok) {
      setReview(proposals.result)
      const fresh = proposals.result.proposals.filter(p => !seen.current.has(p.file_id))
      for (const p of fresh) seen.current.add(p.file_id)
      setTicks(old => ({ ...old, ...Object.fromEntries(fresh.filter(p => p.group === 'ready' && p.confidence >= CONFIDENT).map(p => [p.file_id, true])) }))
    }
  }, [store])

  const loadMore = useCallback(async () => {
    if (looking.current || loadingMore || !review) return
    setLoadingMore(true)
    try {
      const where = scope.current ? { folder: scope.current } : {}
      const reply = await store.api.call<Review>('library.proposals', {
        group, limit: MOST, offset: review.proposals.length, sort, ...where,
      })
      if (looking.current || !reply.ok) return
      const fresh = reply.result.proposals.filter(p => !seen.current.has(p.file_id))
      for (const p of fresh) seen.current.add(p.file_id)
      setReview(old => {
        if (!old) return reply.result
        const have = new Set(old.proposals.map(p => p.file_id))
        const extra = reply.result.proposals.filter(p => !have.has(p.file_id))
        return { ...reply.result, proposals: [...old.proposals, ...extra] }
      })
      const autoTick = fresh.filter(p => p.group === 'ready' && p.confidence >= CONFIDENT)
      if (autoTick.length) {
        setTicks(old => ({ ...old, ...Object.fromEntries(autoTick.map(p => [p.file_id, true])) }))
      }
    } finally {
      setLoadingMore(false)
    }
  }, [store, group, sort, loadingMore, review])
  useEffect(() => { anchor.current = undefined; void load(group, sort) }, [group, sort, load])
  useEffect(() => { try { localStorage.setItem(WIDTH_STORED, String(nameWidth)) } catch { /* (nothing to remember it in) */ } }, [nameWidth])
  useEffect(() => { void store.api.call<Tools>('maintenance.tools').then(reply => { if (reply.ok) setTools(reply.result) }) }, [store])
  useEffect(() => { if (status?.folder && folder === '') setFolder(status.folder.path) }, [status, folder])

  /** Nothing of an earlier run stays on the page: what was found, the ticks, the names typed and what was said. */
  const clearResults = () => {
    setStatus(undefined); setReview(undefined); setTicks({}); setNames({}); seen.current = new Set(); anchor.current = undefined
    setOutcome(undefined); setRefused([]); setHandedOff(false); setPagesWaiting(false); setPagesNote(undefined); setGroup('ready')
  }
  const start = async (method: string, params: Record<string, unknown>, what: 'look' | 'handoff') => {
    const reply = await store.api.call<Job>(method, params)
    if (!reply.ok) return void setFailure(reply.error.message)
    setFailure(undefined); setOutcome(undefined); kind.current = what; setJobId(reply.result.id)
    if (what === 'look') {  // a new pass: step 2 is emptied first, and shows only what this look finds
      looking.current = true; setLookingNow(true)
      scope.current = String(params.folder)
      clearResults()
    }
  }
  const done = useCallback((job: Job) => {
    if (kind.current === 'look') { looking.current = false; setLookingNow(false) }  // (however it ended: what it found is shown)
    if (job.status !== 'done') { if (kind.current === 'look') void load(group, sort); return }
    const result = (job.result ?? {}) as unknown as Result
    if (kind.current === 'update') { setPagesNote(t('mt.l.pages.done')); setPagesWaiting(false); return }
    if (kind.current === 'look') {
      setOutcome(t('mt.l.looked', { seen: result.scan?.seen ?? 0, proposed: result.analyzed ?? 0, ready: result.ready ?? 0, left: result.leftover ?? 0 }))
    } else {
      setOutcome(t('mt.l.handed', { renamed: result.renamed ?? 0, imported: result.inserted ?? 0, left: result.library?.leftover ?? 0 }))
      setRefused((result.refused ?? []).map(r => t('mt.l.refused', { name: r.name ?? '', why: r.why })))
      setTicks({}); setNames({}); seen.current = new Set(); setHandedOff(true)
      setPagesWaiting((result.pending?.changes ?? 0) > 0); setPagesNote(undefined)
    }
    void load(group, sort)
  }, [group, sort, load, t])

  const updatePages = async () => {
    const reply = await store.api.call<{ job: Job | null }>('people.update', {})
    if (!reply.ok) return void setFailure(reply.error.message)
    setFailure(undefined)
    if (reply.result.job) { kind.current = 'update'; setJobId(reply.result.job.id) } else { setPagesNote(t('mt.l.pages.upToDate')); setPagesWaiting(false) }
  }
  const startOver = async () => {
    const reply = await store.api.call('library.forget', scope.current ? { folder: scope.current } : {})
    if (!reply.ok) return void setFailure(reply.error.message)
    setFailure(undefined); setJobId(undefined)
    clearResults()
    await load('ready', sort)
  }
  /** Tick one file; with Shift held, tick or untick the whole run from the one clicked before to this one (the files
   * whose names the import would not take are left as they are). */
  const tick = useCallback((p: Proposal, event: ReactMouseEvent<HTMLInputElement>) => {
    const on = event.currentTarget.checked
    const current = shownRef.current
    const here = current.findIndex(x => x.file_id === p.file_id)
    const from = anchor.current === undefined ? -1 : current.findIndex(x => x.file_id === anchor.current)
    anchor.current = p.file_id
    if (event.shiftKey && from >= 0 && here >= 0) {
      const run = current.slice(Math.min(from, here), Math.max(from, here) + 1).filter(x => looksReady(namesRef.current[x.file_id] ?? x.proposed))
      setTicks(old => ({ ...old, ...Object.fromEntries(run.map(x => [x.file_id, on])) }))
    } else setTicks(old => ({ ...old, [p.file_id]: on }))
  }, [])
  const onRename = useCallback((fileId: number, value: string) => {
    setNames(old => ({ ...old, [fileId]: value }))
  }, [])
  const nameOf = (p: Proposal): string => names[p.file_id] ?? p.proposed
  const ticked = useMemo(() => Object.entries(ticks).filter(([, on]) => on).map(([id]) => Number(id)), [ticks])
  const named = status?.counts.ready ?? 0
  const look = () => void start('library.look', { folder: folder.trim() }, 'look')
  const handOff = async () => {
    setAsking(false)
    const edited = Object.fromEntries(ticked.filter(id => names[id] !== undefined).map(id => [id, names[id]]))
    await start('library.handoff', { file_ids: ticked, names: edited, confirm: true, ...(scope.current ? { folder: scope.current } : {}) }, 'handoff')
  }
  const drag = (event: ReactMouseEvent) => {
    event.preventDefault()
    const from = event.clientX
    const began = nameWidth
    const move = (later: MouseEvent) => setNameWidth(clampWidth(began + later.clientX - from))
    const stop = () => { document.removeEventListener('mousemove', move); document.removeEventListener('mouseup', stop) }
    document.addEventListener('mousemove', move)
    document.addEventListener('mouseup', stop)
  }
  const fit = () => setNameWidth(clampWidth(Math.max(0, ...(review?.proposals ?? []).map(p => nameOf(p).length)) * WIDTH_PER_CHARACTER + 40))
  const sorted = (column: 'name' | 'confidence'): 'ascending' | 'descending' | 'none' =>
    column === 'name' ? (sort === 'name' ? 'ascending' : 'none') : sort === 'name' ? 'none' : sort === 'confidence' ? 'descending' : 'ascending'
  const counts = review?.counts.groups
  const shown = review?.proposals ?? []
  shownRef.current = shown
  const modelLine = tools?.model.available
    ? t('mt.l.model.ready', { model: tools.model.model ?? '' })
    : tools ? t('mt.l.model.none') : ''

  return (
    <div>
      {failure && <p className={css.error} role="alert">{t('common.error', { message: failure })}</p>}
      <div className={css.card} role="region" aria-label={t('mt.l.step1')}>
        <h3>{t('mt.l.step1')}</h3>
        <p className={css.muted}>{t('mt.l.explain')}</p>
        {modelLine && <p className={css.muted}>{modelLine}</p>}
        <label className={css.field}>{t('mt.l.folder')}
          <input className={css.input} value={folder} onChange={event => setFolder(event.target.value)} disabled={readOnly} />
        </label>
        {!readOnly && (
          <p><button type="button" className={`${css.button} ${css.primary}`} disabled={!folder.trim()} onClick={look}>{t('mt.l.look')}</button></p>
        )}
        <JobProgress jobId={kind.current === 'look' ? jobId : undefined} onDone={done} onShowJob={onShowJob} />
        {outcome && kind.current === 'look' && <p role="status">{outcome}</p>}
        {!readOnly && status?.folder && (
          <p>
            <button type="button" className={css.button} onClick={() => void startOver()}>{t('mt.l.startOver')}</button>{' '}
            <span className={css.muted}>{t('mt.l.startOver.help')}</span>
          </p>
        )}
      </div>

      <div className={css.card} role="region" aria-label={t('mt.l.step2')}>
        <h3>{t('mt.l.step2')}</h3>
        {lookingNow && <p role="status">{t('mt.l.looking')}</p>}
        {!lookingNow && !status?.folder && <p>{t('mt.l.none')}</p>}
        {!lookingNow && status?.folder && counts && (
          <>
            <div className={css.nav} role="tablist" aria-label={t('mt.l.step2')}>
              {GROUPS.map(g => (
                <button key={g.group} type="button" role="tab" aria-selected={group === g.group} className={`${css.tab} ${group === g.group ? css.tabActive : ''}`} onClick={() => setGroup(g.group)}>
                  {t(g.tab, { count: counts[g.group] })}
                </button>
              ))}
            </div>
            <p className={css.muted}>{t(GROUPS.find(g => g.group === group)!.help)}</p>
            {shown.length > 1 && !readOnly && <p className={css.muted}>{t('mt.l.shift')}</p>}
            {shown.length > 0 && (
              <div className={css.wide}>
              <table className={`${css.table} ${css.fixed}`}>
                <colgroup>
                  <col style={{ width: OTHER_COLUMNS.tick }} />
                  <col style={{ width: OTHER_COLUMNS.file }} />
                  <col data-column="name" style={{ width: nameWidth }} />
                  <col style={{ width: OTHER_COLUMNS.sure }} />
                  <col style={{ width: OTHER_COLUMNS.why }} />
                  <col style={{ width: OTHER_COLUMNS.open }} />
                </colgroup>
                <thead>
                  <tr>
                    <th />
                    <th aria-sort={sorted('name')}><button type="button" className={css.link} onClick={() => setSort('name')}>{t('mt.l.col.file')}{sort === 'name' && <span aria-hidden="true"> ▲</span>}</button></th>
                    <th className={css.resizable}>
                      {t('mt.l.col.name')}
                      <div role="separator" aria-orientation="vertical" aria-label={t('mt.l.resize')} aria-valuenow={nameWidth} aria-valuemin={WIDTH_LEAST} aria-valuemax={WIDTH_MOST} tabIndex={0} className={css.handle}
                        onMouseDown={drag} onDoubleClick={fit}
                        onKeyDown={event => {
                          if (event.key === 'ArrowRight') { event.preventDefault(); setNameWidth(clampWidth(nameWidth + WIDTH_KEY)) }
                          if (event.key === 'ArrowLeft') { event.preventDefault(); setNameWidth(clampWidth(nameWidth - WIDTH_KEY)) }
                        }} />
                    </th>
                    <th aria-sort={sorted('confidence')}><button type="button" className={css.link} onClick={() => setSort(sort === 'confidence' ? 'confidence_asc' : 'confidence')}>{t('mt.l.col.sure')}{sort !== 'name' && <span aria-hidden="true">{sort === 'confidence' ? ' ▼' : ' ▲'}</span>}</button></th>
                    <th>{t('mt.l.col.why')}</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {shown.map(p => (
                    <LeftoverRow
                      key={p.file_id}
                      proposal={p}
                      name={names[p.file_id] ?? p.proposed}
                      ticked={ticks[p.file_id] === true}
                      readOnly={readOnly}
                      onTick={tick}
                      onRename={onRename}
                      onOpen={setViewing}
                      t={t}
                    />
                  ))}
                </tbody>
              </table>
              </div>
            )}
            {counts[group] > shown.length && (
              <p className={css.muted}>
                {t('mt.l.more', { shown: shown.length, count: counts[group] })}{' '}
                <button type="button" className={css.button} disabled={loadingMore} onClick={() => void loadMore()}>
                  {t('mt.l.loadMore')}
                </button>
              </p>
            )}
          </>
        )}
      </div>

      <div className={css.card} role="region" aria-label={t('mt.l.step3')}>
        <h3>{t('mt.l.step3')}</h3>
        {!readOnly && status?.folder && (
          asking
            ? (
              <div className={css.banner} role="alertdialog" aria-label={t('mt.l.confirm', { renamed: ticked.length, folder: status.folder.path, named })}>
                <p>{t('mt.l.confirm', { renamed: ticked.length, folder: status.folder.path, named })}</p>
                <button type="button" className={`${css.button} ${css.primary}`} onClick={() => void handOff()}>{t('mt.l.confirmDo')}</button>
                {' '}<button type="button" className={css.button} onClick={() => setAsking(false)}>{t('people.cancel')}</button>
              </div>
              )
            : (
              <p>
                <button type="button" className={`${css.button} ${css.primary}`} disabled={ticked.length === 0 && named === 0} onClick={() => setAsking(true)}>{t('mt.l.go', { count: ticked.length })}</button>
                {named > 0 && <> <span className={css.muted}>{t('mt.l.goNamed', { count: named })}</span></>}
              </p>
              )
        )}
        <JobProgress jobId={kind.current === 'handoff' ? jobId : undefined} onDone={done} onShowJob={onShowJob} />
      </div>

      {handedOff && (
        <div className={css.card} role="region" aria-label={t('mt.l.step4')}>
          <h3>{t('mt.l.step4')}</h3>
          {outcome && <p role="status">{outcome}</p>}
          {refused.length > 0 && <ul>{refused.map(line => <li key={line}>{line}</li>)}</ul>}
          <p className={css.muted}>{t('mt.l.left.lead')}</p>
          <ul>{(status?.files ?? []).map(file => <li key={file.id}><strong>{file.name}</strong>{file.reason && <><br /><span className={css.muted}>{file.reason}</span></>}</li>)}</ul>
          {pagesWaiting && !readOnly && (
            <p>{t('mt.l.pages.need')}{' '}<button type="button" className={`${css.button} ${css.primary}`} onClick={() => void updatePages()}>{t('mt.l.pages.update')}</button></p>
          )}
          <JobProgress jobId={kind.current === 'update' ? jobId : undefined} onDone={done} onShowJob={onShowJob} />
          {pagesNote && <p role="status">{pagesNote}</p>}
          {!readOnly && <p><button type="button" className={css.button} disabled={!folder.trim()} onClick={look}>{t('mt.l.lookAgain')}</button></p>}
        </div>
      )}

      {viewing && (
        <div className={css.overlay} role="dialog" aria-label={t('mt.l.viewing', { name: viewing.name })}>
          <p><button type="button" className={css.button} onClick={() => setViewing(undefined)}>{t('mt.l.close')}</button> <strong>{viewing.name}</strong></p>
          <iframe title={viewing.name} src={`/library/${viewing.file_id}`} />
        </div>
      )}
    </div>
  )
}
