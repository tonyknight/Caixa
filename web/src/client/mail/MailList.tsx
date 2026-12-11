import { useCallback, useEffect, useMemo, useRef, useState, type DragEvent, type MouseEvent, type ReactNode } from 'react'
import { useT } from '../hooks.tsx'
import { size, type SenderRow } from './types.ts'
import css from './mail.module.css'

/** A category on the left: its label, its colour, what it holds; some take senders dropped on them. */
export interface Category {
  readonly key: string
  readonly label: string
  /** A colour class from mail.module.css (`dotLists`, `dotKept`, …). */
  readonly dot: string
  readonly line: string
  readonly dropTarget?: boolean
}

/** A button that shows on a row when the pointer is over it. */
export interface RowTool {
  readonly key: string
  readonly symbol: string
  readonly label: (row: SenderRow) => string
  readonly onClick: (row: SenderRow) => void
  readonly danger?: boolean
  /** Only on the rows this says yes to (every row when absent). */
  readonly show?: (row: SenderRow) => boolean
}

/** A name being typed for one row's address, with the box's people offered as it is typed. */
export interface Naming {
  readonly address: string
  readonly suggestions: readonly string[]
  readonly onApply: (row: SenderRow, name: string) => void
  readonly onCancel: () => void
}

/** "1 sender · 2 mails · 800 bytes" */
export function useCounts() {
  const t = useT()
  const senders = (n: number) => (n === 1 ? t('mail.count.sender') : t('mail.count.senders', { count: n.toLocaleString('en') }))
  const mails = (n: number) => (n === 1 ? t('mail.count.mail') : t('mail.count.mails', { count: n.toLocaleString('en') }))
  return {
    senders,
    mails,
    summary: (rows: readonly SenderRow[]) =>
      `${senders(rows.length)} · ${mails(rows.reduce((n, r) => n + r.mails, 0))} · ${size(rows.reduce((n, r) => n + r.size, 0))}`,
  }
}

const WINDOW_ABOVE = 200
const ROW_HEIGHT = 44
const OVERSCAN = 20

/**
 * Senders in categories, the way the box's index page sorts people: the categories on the left with
 * their counts, the senders of one as rows, click and Shift-click to select, drag the selection
 * onto a category that takes it, the tools of a row on hover, and a status bar that adds up the
 * category and the selection and holds the actions.
 */
export function MailList({ brand, categories, view, onView, title, hint, rows, tools, selectable, onDrop, actions, primary, notice, note, naming, onDelete, quiet = false }: {
  brand: ReactNode
  /** Above the list: what was just written, work going on, a problem. */
  notice?: ReactNode
  categories: readonly Category[]
  view: string
  onView: (key: string) => void
  title: string
  hint: string
  rows: readonly SenderRow[]
  tools: readonly RowTool[]
  selectable: boolean
  onDrop?: (target: string, rows: SenderRow[]) => void
  /** The status bar's actions for what is selected (the selection is cleared by `done`). */
  actions?: (selected: SenderRow[], done: () => void) => ReactNode
  primary?: ReactNode
  /** A line under a row's name ("known", "you wrote 3"). */
  note?: (row: SenderRow) => string | undefined
  naming?: Naming
  /** Delete or Backspace with senders selected (as on the index page). */
  onDelete?: (rows: SenderRow[]) => void
  /** True while something else (an overlay, a question) has the keyboard. */
  quiet?: boolean
}) {
  const t = useT()
  const counts = useCounts()
  const [picked, setPicked] = useState<ReadonlySet<string>>(new Set())
  const [dragging, setDragging] = useState(false)
  const [over, setOver] = useState<string | undefined>()
  const anchor = useRef<string | undefined>(undefined)
  const tableRef = useRef<HTMLTableElement>(null)
  const tbodyRef = useRef<HTMLTableSectionElement>(null)
  const rowHeightRef = useRef(ROW_HEIGHT)
  const windowed = rows.length > WINDOW_ABOVE
  const [range, setRange] = useState<{ start: number; end: number }>(() => ({ start: 0, end: 60 }))

  const recomputeWindow = useCallback(() => {
    if (rows.length <= WINDOW_ABOVE) return
    const sample = tbodyRef.current?.querySelector('tr[data-address]') as HTMLElement | null
    const measured = sample?.getBoundingClientRect().height
    if (measured && measured > 16) rowHeightRef.current = measured
    const h = rowHeightRef.current
    const viewH = typeof window !== 'undefined' && window.innerHeight > 0 ? window.innerHeight : 800
    const tableTop = tableRef.current ? tableRef.current.getBoundingClientRect().top : 0
    const visibleTop = -tableTop
    const start = Math.max(0, Math.floor(visibleTop / h) - OVERSCAN)
    const end = Math.min(rows.length, Math.max(start + 1, Math.ceil((visibleTop + viewH) / h) + OVERSCAN))
    setRange(prev => (prev.start === start && prev.end === end ? prev : { start, end }))
  }, [rows.length])

  useEffect(() => {
    if (!windowed) return
    recomputeWindow()
    let raf = 0
    const schedule = () => {
      if (raf) return
      raf = requestAnimationFrame(() => {
        raf = 0
        recomputeWindow()
      })
    }
    window.addEventListener('scroll', schedule, { passive: true })
    window.addEventListener('resize', schedule)
    return () => {
      if (raf) cancelAnimationFrame(raf)
      window.removeEventListener('scroll', schedule)
      window.removeEventListener('resize', schedule)
    }
  }, [windowed, recomputeWindow, view])

  const rowIndex = useMemo(() => {
    const map = new Map<string, number>()
    rows.forEach((r, i) => map.set(r.address, i))
    return map
  }, [rows])

  // A new category or new rows (after a change was saved) start with nothing selected.
  useEffect(() => { setPicked(new Set()); anchor.current = undefined }, [view, rows])
  const selected = useMemo(() => rows.filter(r => picked.has(r.address)), [rows, picked])
  const clear = () => { setPicked(new Set()); anchor.current = undefined }
  const everyone = rows.length > 0 && selected.length === rows.length
  const some = selected.length > 0 && !everyone
  const allBox = useRef<HTMLInputElement>(null)
  useEffect(() => { if (allBox.current) allBox.current.indeterminate = some }, [some])
  /** Every row of the list, also the ones scrolled out of view; again, none. */
  const pickAll = () => { if (everyone) clear(); else { setPicked(new Set(rows.map(r => r.address))); anchor.current = undefined } }

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (quiet) return
      const typing = event.target instanceof HTMLElement && event.target.closest('input, textarea, select')
      if (event.key === 'Escape') clear()
      else if ((event.key === 'a' || event.key === 'A') && (event.ctrlKey || event.metaKey) && !typing && selectable) {
        event.preventDefault()
        setPicked(new Set(rows.map(r => r.address)))
      }
      else if ((event.key === 'Delete' || event.key === 'Backspace') && !typing && onDelete && selected.length) {
        event.preventDefault()
        onDelete(selected)
        clear()
      }
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [quiet, onDelete, selected, selectable, rows])

  const pick = (row: SenderRow, event: MouseEvent) => {
    if (!selectable) return
    const next = new Set(picked)
    if (event.shiftKey && anchor.current) {
      const from = rowIndex.get(anchor.current) ?? -1
      const to = rowIndex.get(row.address) ?? -1
      if (from >= 0 && to >= 0) {
        const [low, high] = from < to ? [from, to] : [to, from]
        rows.slice(low, high + 1).forEach(r => next.add(r.address))
      } else {
        if (next.has(row.address)) next.delete(row.address)
        else next.add(row.address)
      }
    } else {
      if (next.has(row.address)) next.delete(row.address)
      else next.add(row.address)
      anchor.current = row.address
    }
    setPicked(next)
  }

  const startDrag = (row: SenderRow, event: DragEvent) => {
    if (!picked.has(row.address)) { setPicked(new Set([row.address])); anchor.current = row.address }
    event.dataTransfer?.setData?.('text/plain', row.address)
    setDragging(true)
  }
  const dropped = (key: string) => {
    setOver(undefined)
    setDragging(false)
    const chosen = selected.length ? selected : []
    if (chosen.length && onDrop) onDrop(key, chosen)
    clear()
  }

  return (
    <div className={`${css.app} ${dragging ? css.dragging : ''}`}>
      <nav className={css.sidebar} aria-label={t('mail.groups')}>
        <div className={css.brand}>{brand}</div>
        {categories.map(category => (
          <a key={category.key} href={`#${category.key}`}
             className={`${css.category} ${category.key === view ? css.current : ''} ${over === category.key ? css.drop : ''} ${category.dropTarget ? css.target : ''}`}
             aria-current={category.key === view ? 'page' : undefined}
             onClick={(event) => { event.preventDefault(); onView(category.key) }}
             onDragOver={category.dropTarget ? (event) => { event.preventDefault(); setOver(category.key) } : undefined}
             onDragLeave={category.dropTarget ? () => setOver(undefined) : undefined}
             onDrop={category.dropTarget ? (event) => { event.preventDefault(); dropped(category.key) } : undefined}>
            <span className={`${css.dot} ${css[category.dot] ?? ''}`} aria-hidden="true" />
            <span className={css.categoryText}><span>{category.label}</span><small>{category.line}</small></span>
          </a>
        ))}
      </nav>
      <main className={css.content}>
        {notice}
        <h1 className={css.title}>{title}</h1>
        <p className={css.hint}>{hint}</p>
        <table ref={tableRef} className={css.table}>
          <thead>
            <tr>
              <th className={css.mark}>
                {selectable && rows.length > 0
                  ? <input ref={allBox} type="checkbox" className={css.selectAll} aria-label={t('mail.selectAll')} title={t('mail.selectAll')} checked={everyone} onChange={pickAll} />
                  : <span className={css.hidden}>{t('mail.selected', { count: '' })}</span>}
              </th>
              <th>{t('mail.column.name')}</th>
              <th>{t('mail.column.address')}</th>
              <th className={css.number}>{t('mail.column.mails')}</th>
              <th className={css.number}>{t('mail.column.size')}</th>
              <th className={css.toolsColumn}><span className={css.hidden}>{t('mail.column.tools')}</span></th>
            </tr>
          </thead>
          <tbody ref={tbodyRef}>
            {(() => {
              const start = windowed ? Math.min(range.start, rows.length) : 0
              const end = windowed ? Math.min(Math.max(start, range.end), rows.length) : rows.length
              const topHeight = windowed ? start * rowHeightRef.current : 0
              const bottomHeight = windowed ? Math.max(0, rows.length - end) * rowHeightRef.current : 0
              const slice = windowed ? rows.slice(start, end) : rows
              return (
                <>
                  {windowed && topHeight > 0 && (
                    <tr key="__top" aria-hidden="true" data-spacer="top">
                      <td colSpan={6} style={{ height: topHeight, padding: 0, border: 0 }} />
                    </tr>
                  )}
                  {slice.map(row => {
                    const on = picked.has(row.address)
                    return (
                      <tr key={row.address} data-address={row.address} className={`${css.row} ${on ? css.selected : ''} ${selectable ? css.pickable : ''}`}
                          aria-selected={selectable ? on : undefined} draggable={selectable && onDrop !== undefined}
                          onClick={(event) => pick(row, event)} onDragStart={(event) => startDrag(row, event)}
                          onDragEnd={() => { setDragging(false); setOver(undefined) }}>
                        <td className={css.mark}>{on ? '✓' : ''}</td>
                        <td className={css.name}>
                          {naming?.address === row.address
                            ? <NameField row={row} naming={naming} />
                            : <>{row.name}{note?.(row) && <small className={css.note}>{note(row)}</small>}</>}
                        </td>
                        <td className={css.address}>{row.address}</td>
                        <td className={css.number}>{row.mails.toLocaleString('en')}</td>
                        <td className={css.number}>{size(row.size)}</td>
                        <td className={css.tools}>
                          {tools.filter(tool => !tool.show || tool.show(row)).map(tool => (
                            <button key={tool.key} type="button" className={`${css.tool} ${tool.danger ? css.toolDanger : ''}`}
                                    aria-label={tool.label(row)} title={tool.label(row)}
                                    onClick={(event) => { event.stopPropagation(); tool.onClick(row) }}>
                              {tool.symbol}
                            </button>
                          ))}
                        </td>
                      </tr>
                    )
                  })}
                  {windowed && bottomHeight > 0 && (
                    <tr key="__bottom" aria-hidden="true" data-spacer="bottom">
                      <td colSpan={6} style={{ height: bottomHeight, padding: 0, border: 0 }} />
                    </tr>
                  )}
                </>
              )
            })()}
          </tbody>
        </table>
        {rows.length === 0 && <p className={css.empty}>{t('mail.empty')}</p>}
      </main>
      <footer className={css.status} aria-live="polite">
        <span className={css.count}>{counts.summary(rows)}</span>
        {selected.length > 0 && (
          <span className={css.picked}>
            {`${t('mail.selected', { count: selected.length.toLocaleString('en') })} · ${counts.mails(selected.reduce((n, r) => n + r.mails, 0))} · ${size(selected.reduce((n, r) => n + r.size, 0))}`}
          </span>
        )}
        {selected.length > 0 && actions && <span className={css.actions}>{actions(selected, clear)}</span>}
        {primary && <span className={css.primary}>{primary}</span>}
      </footer>
    </div>
  )
}

/** The name field of a row: type a name (the box's people are offered), then Apply or Enter. */
function NameField({ row, naming }: { row: SenderRow; naming: Naming }) {
  const t = useT()
  const [typed, setTyped] = useState('')
  const listId = `names-${row.address.replace(/[^a-z0-9]/gi, '-')}`
  const apply = () => { if (typed.trim()) naming.onApply(row, typed.trim()) }
  return (
    <span className={css.naming} onClick={(event) => event.stopPropagation()}>
      <input className={css.nameInput} list={listId} value={typed} autoFocus placeholder={t('mail.name.placeholder')}
             aria-label={t('mail.nameFor', { address: row.address })}
             onChange={(event) => setTyped(event.target.value)}
             onKeyDown={(event) => { if (event.key === 'Enter') apply(); else if (event.key === 'Escape') naming.onCancel() }} />
      <datalist id={listId}>{naming.suggestions.map(name => <option key={name} value={name} />)}</datalist>
      <button type="button" className={css.pill} disabled={!typed.trim()} onClick={apply}>{t('mail.apply')}</button>
      <button type="button" className={css.pill} onClick={naming.onCancel}>{t('mail.cancel')}</button>
    </span>
  )
}
