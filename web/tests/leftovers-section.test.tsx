// @vitest-environment jsdom
import { cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { LeftoversSection } from '../src/client/pages/LeftoversSection.tsx'
import { job, ok } from './fake-api.ts'
import { renderWith } from './render.tsx'

afterEach(cleanup)

const FOLDER = { id: 1, path: '/library', scanned_at: '2026-12-06T10:00:00+00:00' }
const evidence = (part: string, quote: string | null, page: number | null, note: string, source = 'name') => ({ part, source, quote, page, note })
const row = (id: number, name: string, proposed: string, confidence: number, group: string, missing: string[] = [], extra: Record<string, unknown> = {}) =>
  ({ file_id: id, path: `/library/${name}`, name, proposed, confidence, group, missing, state: 'proposed', parts: {}, evidence: [], ...extra })
const ROWS = [
  row(7, 'Insurance_2023-05 (Maria Costa).pdf', '(2023-05-17) Insurance (Maria Costa)', 0.9, 'ready', [], { evidence: [evidence('date', '17 May 2023', 2, 'the only day written on the pages within it', 'page')] }),
  row(8, 'Water.pdf', '(2024-03-12) Water (Águas do Vale)', 0.7, 'ready'),
  row(9, 'Lease 2023.pdf', '(2023) Lease', 0, 'partial', ['author']),
  row(10, 'Receipt.pdf', 'Receipt', 0, 'none', ['date', 'author']),
]
const TOOLS = { ocr: { ready: true, versions: {}, languages: [], missing: [], advice: '' }, model: { available: true, provider: 'apple', model: 'Apple Intelligence' } }
const proposals = (params: Record<string, unknown>) => {
  const group = params.group as string | undefined
  const sort = params.sort as string | undefined
  const kept = ROWS.filter(r => !group || r.group === group)
  const ordered = sort === 'confidence_asc' ? [...kept].sort((a, b) => a.confidence - b.confidence)
    : sort === 'confidence' ? [...kept].sort((a, b) => b.confidence - a.confidence)
    : [...kept].sort((a, b) => a.name.localeCompare(b.name))
  return ok({ folder: FOLDER, counts: { proposed: 4, accepted: 0, edited: 0, skipped: 0, waiting: 0, groups: { ready: 2, partial: 1, none: 1 } }, proposals: ordered })
}
const status = (counts = { ready: 1, leftover: 4 }) => ok({ folders: [FOLDER], folder: FOLDER, counts: { ...counts, reasons: {} }, files: [{ id: 10, name: 'Receipt.pdf', status: 'leftover', reason: 'does not start with a date in brackets, (YYYY) or (YYYY-MM-DD)' }] })

async function show(setup: (api: import('./fake-api.ts').FakeApi) => void = () => undefined, onShowJob = vi.fn()) {
  const view = await renderWith(<LeftoversSection onShowJob={onShowJob} />, (api) => {
    api.generic['maintenance.tools'] = () => ok(TOOLS)
    api.generic['library.status'] = () => status()
    api.generic['library.proposals'] = proposals
    api.generic['library.look'] = () => ok(job({ id: 41, kind: 'library-look', status: 'running', stage: 'scanning', current: 0, total: null, message: '', result: null }))
    api.generic['library.handoff'] = () => ok(job({ id: 42, kind: 'library-handoff', status: 'running', stage: 'renaming', current: 0, total: null, message: '', result: null }))
    api.jobList = [41, 42].map(id => job({ id, kind: id === 41 ? 'library-look' : 'library-handoff', status: 'running', stage: 'scanning', current: 0, total: null, message: '', result: null }))  // (what the worker lists once started)
    setup(api)
  })
  return { ...view, onShowJob }
}
const calls = (view: { api: { calls: unknown[][] } }, name: string) => view.api.calls.filter(c => c[0] === 'call' && c[1] === name)
const region = (name: string) => screen.getByRole('region', { name })

describe('naming the leftover PDFs', () => {
  it('says what Looking does, which model helps, and that nothing is renamed', async () => {
    await show()
    const folder = region('1. Folder')
    await within(folder).findByText(/It renames nothing/)
    expect(within(folder).getByText(/Apple Intelligence on this computer is asked too/)).toBeTruthy()
    expect((within(folder).getByLabelText('Folder of PDFs to name') as HTMLInputElement).value).toBe('/library')  // (the last one)
  })

  it('says plainly when no model is set', async () => {
    await show((api) => { api.generic['maintenance.tools'] = () => ok({ ...TOOLS, model: { available: false, message: 'No model is set' } }) })
    await within(region('1. Folder')).findByText(/No model is set, so only names, dates on the pages/)
  })

  it('looks at the folder without leaving the tab, shows the progress, and reads again when it ends', async () => {
    const onShowJob = vi.fn()
    const view = await show(() => undefined, onShowJob)
    const folder = region('1. Folder')
    fireEvent.change(await within(folder).findByLabelText('Folder of PDFs to name'), { target: { value: ' /library ' } })
    fireEvent.click(within(folder).getByRole('button', { name: 'Look for names' }))
    await waitFor(() => expect(calls(view, 'library.look')).toHaveLength(1))
    expect(calls(view, 'library.look')[0]![2]).toEqual({ folder: '/library' })
    expect(onShowJob).not.toHaveBeenCalled()  // (it stays here)
    await view.emit('job.progress', { job: 41, stage: 'analyzing', current: 37, total: 201, message: 'Receipt.pdf' })
    expect(within(folder).getByText('37 of 201')).toBeTruthy()
    const before = calls(view, 'library.proposals').length
    await view.emit('job.finished', { ...job({ id: 41, kind: 'library-look', status: 'done', result: { scan: { seen: 201 }, ready: 1, leftover: 200, analyzed: 200 } as never }), job: 41 })
    await waitFor(() => expect(calls(view, 'library.proposals').length).toBeGreaterThan(before))
    expect(await within(folder).findByText('201 PDFs looked at: 200 new proposals, 1 already named for the import, 200 not yet.')).toBeTruthy()
  })

  it('groups what was found, with the counts, and shows each group on its own', async () => {
    const view = await show()
    const found = region('2. What was found')
    await within(found).findByRole('tab', { name: 'Can be named (2)' })
    expect(within(found).getByRole('tab', { name: 'Partly named (1)' })).toBeTruthy()
    expect(within(found).getByRole('tab', { name: 'Nothing found (1)' })).toBeTruthy()
    expect(within(found).getByText('Insurance_2023-05 (Maria Costa).pdf')).toBeTruthy()
    expect(within(found).queryByText('Receipt.pdf')).toBeNull()
    fireEvent.click(within(found).getByRole('tab', { name: 'Nothing found (1)' }))
    await within(found).findByText('Receipt.pdf')
    expect(calls(view, 'library.proposals').some(c => (c[2] as Record<string, unknown>).group === 'none')).toBe(true)
    expect(within(found).getByText('missing date, author')).toBeTruthy()
  })

  it('ticks the sure ones, shows why, and lets a partial name be finished and ticked', async () => {
    await show()
    const found = region('2. What was found')
    const sure = (await within(found).findByText('Insurance_2023-05 (Maria Costa).pdf')).closest('tr')!
    expect((within(sure).getByRole('checkbox') as HTMLInputElement).checked).toBe(true)
    expect(within(sure).getByText('90%')).toBeTruthy()
    fireEvent.click(within(sure).getByText('Why'))
    expect(within(sure).getByText(/“17 May 2023” \(page 2\)/)).toBeTruthy()
    const maybe = within(found).getByText('Water.pdf').closest('tr')!
    expect((within(maybe).getByRole('checkbox') as HTMLInputElement).checked).toBe(false)  // (70%: not sure enough to tick for you)
    fireEvent.click(within(found).getByRole('tab', { name: 'Partly named (1)' }))
    const partial = (await within(found).findByText('Lease 2023.pdf')).closest('tr')!
    const tick = within(partial).getByRole('checkbox') as HTMLInputElement
    expect(tick.disabled).toBe(true)
    expect(within(partial).getByText('Not yet a name the import takes')).toBeTruthy()
    fireEvent.change(within(partial).getByLabelText('Proposed name for Lease 2023.pdf'), { target: { value: '(2023) Lease (Rui Pereira)' } })
    expect(tick.disabled).toBe(false)
    fireEvent.click(tick)
    expect(tick.checked).toBe(true)
  })

  it('renames and imports what is ticked only after saying what is deleted and kept, then says what is left', async () => {
    const onShowJob = vi.fn()
    const view = await show((api) => { api.generic['library.status'] = () => status({ ready: 1, leftover: 4 }) }, onShowJob)
    const found = region('2. What was found')
    await within(found).findByText('Insurance_2023-05 (Maria Costa).pdf')
    fireEvent.change(within(found).getByLabelText('Proposed name for Insurance_2023-05 (Maria Costa).pdf'), { target: { value: '(2023-05-17) Home insurance (Maria Costa)' } })
    const go = region('3. Rename and import')
    expect(within(go).getByText('+ 1 already named')).toBeTruthy()
    fireEvent.click(within(go).getByRole('button', { name: 'Rename and import 1' }))
    const sure = screen.getByRole('alertdialog')
    expect(within(sure).getByText(/each original is DELETED from the folder once it is filed, and this cannot be undone/)).toBeTruthy()
    expect(within(sure).getByText(/Tags a model made are removed; the tags in your file names stay/)).toBeTruthy()
    expect(calls(view, 'library.handoff')).toHaveLength(0)
    fireEvent.click(within(sure).getByRole('button', { name: 'Cancel' }))
    expect(calls(view, 'library.handoff')).toHaveLength(0)
    fireEvent.click(within(go).getByRole('button', { name: 'Rename and import 1' }))
    fireEvent.click(within(screen.getByRole('alertdialog')).getByRole('button', { name: 'Rename and import, and delete the originals' }))
    await waitFor(() => expect(calls(view, 'library.handoff')).toHaveLength(1))
    expect(calls(view, 'library.handoff')[0]![2]).toEqual({ file_ids: [7], names: { 7: '(2023-05-17) Home insurance (Maria Costa)' }, confirm: true })
    expect(onShowJob).not.toHaveBeenCalled()
    await view.emit('job.finished', { ...job({ id: 42, kind: 'library-handoff', status: 'done', result: { renamed: 1, inserted: 2, refused: [{ file_id: 8, name: 'Water.pdf', why: 'it changed since it was read' }], library: { ready: 0, leftover: 3 } } as never }), job: 42 })
    expect(await within(region('4. What is left')).findByText('1 renamed, 2 imported. 3 left.')).toBeTruthy()
    expect(within(region('4. What is left')).getByText(/Water\.pdf: it changed since it was read/)).toBeTruthy()
    expect(within(region('4. What is left')).getByText(/does not start with a date in brackets/)).toBeTruthy()
    expect(within(region('4. What is left')).getByRole('button', { name: 'Look again' })).toBeTruthy()
    expect((within(go).getByRole('button', { name: /^Rename and import/ }) as HTMLButtonElement).disabled).toBe(false)  // (the one already named is still to import)
  })

  it('has nothing to rename or import when nothing is ticked and nothing is already named', async () => {
    await show((api) => {
      api.generic['library.status'] = () => status({ ready: 0, leftover: 4 })
      api.generic['library.proposals'] = () => ok({ folder: FOLDER, counts: { proposed: 0, accepted: 0, edited: 0, skipped: 0, waiting: 0, groups: { ready: 0, partial: 0, none: 0 } }, proposals: [] })
    })
    const go = region('3. Rename and import')
    await waitFor(() => expect((within(go).getByRole('button', { name: 'Rename and import 0' }) as HTMLButtonElement).disabled).toBe(true))
  })

  it('shows a PDF over the page and closes it', async () => {
    await show()
    const found = region('2. What was found')
    const line = (await within(found).findByText('Insurance_2023-05 (Maria Costa).pdf')).closest('tr')!
    fireEvent.click(within(line).getByRole('button', { name: 'Open' }))
    const dialog = screen.getByRole('dialog', { name: 'Showing Insurance_2023-05 (Maria Costa).pdf' })
    expect(within(dialog).getByTitle('Insurance_2023-05 (Maria Costa).pdf').getAttribute('src')).toBe('/library/7')
    fireEvent.click(within(dialog).getByRole('button', { name: 'Close' }))
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('says what was refused', async () => {
    const view = await show((api) => { api.generic['library.look'] = () => ({ ok: false, error: { code: -32000, message: '/nowhere is not a folder.', kind: 'invalid_params' } }) })
    fireEvent.change(await within(region('1. Folder')).findByLabelText('Folder of PDFs to name'), { target: { value: '/nowhere' } })
    fireEvent.click(within(region('1. Folder')).getByRole('button', { name: 'Look for names' }))
    await screen.findByText('Something went wrong: /nowhere is not a folder.')
    expect(calls(view, 'library.look')).toHaveLength(1)
  })

  it('offers nothing that changes anything in a box open read-only', async () => {
    await show((api) => { api.readOnly = true })
    const found = region('2. What was found')
    const line = (await within(found).findByText('Insurance_2023-05 (Maria Costa).pdf')).closest('tr')!
    expect((within(line).getByRole('checkbox') as HTMLInputElement).disabled).toBe(true)
    expect((within(line).getByLabelText('Proposed name for Insurance_2023-05 (Maria Costa).pdf') as HTMLInputElement).disabled).toBe(true)
    expect(within(region('1. Folder')).queryByRole('button', { name: 'Look for names' })).toBeNull()
    expect(within(region('3. Rename and import')).queryByRole('button', { name: /^Rename and import/ })).toBeNull()
  })

  it('says so when nothing has been looked at', async () => {
    await show((api) => {
      api.generic['library.status'] = () => ok({ folders: [], folder: null, counts: { ready: 0, leftover: 0, reasons: {} }, files: [] })
      api.generic['library.proposals'] = () => ok({ folder: null, counts: { proposed: 0, accepted: 0, edited: 0, skipped: 0, waiting: 0, groups: { ready: 0, partial: 0, none: 0 } }, proposals: [] })
    })
    await within(region('2. What was found')).findByText('Nothing has been looked at yet.')
  })

  describe('sorting and the width of the name column', () => {
    const names = () => within(region('2. What was found')).getAllByRole('row').slice(1).map(r => within(r).getAllByRole('textbox')[0]!.getAttribute('aria-label'))
    const header = (name: string) => within(region('2. What was found')).getByRole('columnheader', { name: new RegExp(name) })

    it('lists the surest first, and sorts by confidence either way or by file name from the headers', async () => {
      const view = await show()
      const found = region('2. What was found')
      await within(found).findByText('Insurance_2023-05 (Maria Costa).pdf')
      expect(calls(view, 'library.proposals')[0]![2]).toMatchObject({ group: 'ready', sort: 'confidence' })
      expect(names()).toEqual(['Proposed name for Insurance_2023-05 (Maria Costa).pdf', 'Proposed name for Water.pdf'])  // (90% before 70%)
      expect(header('Sure').getAttribute('aria-sort')).toBe('descending')
      expect(header('File').getAttribute('aria-sort')).toBe('none')
      fireEvent.click(within(header('Sure')).getByRole('button'))
      await waitFor(() => expect(names()[0]).toBe('Proposed name for Water.pdf'))  // (70% before 90%)
      expect(header('Sure').getAttribute('aria-sort')).toBe('ascending')
      expect(calls(view, 'library.proposals').some(c => (c[2] as Record<string, unknown>).sort === 'confidence_asc')).toBe(true)
      fireEvent.click(within(header('File')).getByRole('button'))
      await waitFor(() => expect(header('File').getAttribute('aria-sort')).toBe('ascending'))
      expect(calls(view, 'library.proposals').some(c => (c[2] as Record<string, unknown>).sort === 'name')).toBe(true)
      expect(header('Sure').getAttribute('aria-sort')).toBe('none')
      fireEvent.click(within(header('Sure')).getByRole('button'))  // (back to confidence: the surest first)
      await waitFor(() => expect(header('Sure').getAttribute('aria-sort')).toBe('descending'))
    })

    it('keeps the ticks and the names typed when the order changes', async () => {
      await show()
      const found = region('2. What was found')
      const water = (await within(found).findByText('Water.pdf')).closest('tr')!
      fireEvent.change(within(water).getByLabelText('Proposed name for Water.pdf'), { target: { value: '(2024-03-12) Water (Aguas)' } })
      fireEvent.click(within(water).getByRole('checkbox'))
      fireEvent.click(within(header('Sure')).getByRole('button'))
      await waitFor(() => expect(names()[0]).toBe('Proposed name for Water.pdf'))
      const again = within(found).getByText('Water.pdf').closest('tr')!
      expect((within(again).getByLabelText('Proposed name for Water.pdf') as HTMLInputElement).value).toBe('(2024-03-12) Water (Aguas)')
      expect((within(again).getByRole('checkbox') as HTMLInputElement).checked).toBe(true)
    })

    const nameColumn = () => region('2. What was found').querySelector('col[data-column="name"]') as HTMLElement
    const width = () => parseInt(nameColumn().style.width, 10)
    const handle = () => within(region('2. What was found')).getByRole('separator', { name: 'Resize the proposed name column' })

    it('has a name column that is wide to start with, and a name box that fills it', async () => {
      await show()
      const found = region('2. What was found')
      const box = await within(found).findByLabelText('Proposed name for Water.pdf')
      expect(width()).toBeGreaterThanOrEqual(400)
      expect(box.className).toMatch(/nameBox/)  // (not the narrow input every other form uses)
    })

    it('is resized by dragging its edge, stops at a minimum, and remembers the width', async () => {
      localStorage.clear()
      const view = await show()
      await within(region('2. What was found')).findByText('Water.pdf')
      const start = width()
      fireEvent.mouseDown(handle(), { clientX: 500 })
      fireEvent.mouseMove(document, { clientX: 700 })
      expect(width()).toBe(start + 200)
      fireEvent.mouseMove(document, { clientX: 100 })
      expect(width()).toBe(160)  // (never narrower than a few words)
      fireEvent.mouseMove(document, { clientX: 640 })
      fireEvent.mouseUp(document)
      const settled = width()
      fireEvent.mouseMove(document, { clientX: 900 })
      expect(width()).toBe(settled)  // (the drag is over)
      view.unmount()
      cleanup()
      await show()
      await within(region('2. What was found')).findByText('Water.pdf')
      expect(width()).toBe(settled)  // (remembered)
    })

    it('is resized from the keyboard, and fits the longest name when the edge is double-clicked', async () => {
      localStorage.clear()
      await show()
      await within(region('2. What was found')).findByText('Water.pdf')
      const start = width()
      fireEvent.keyDown(handle(), { key: 'ArrowRight' })
      expect(width()).toBeGreaterThan(start)
      fireEvent.keyDown(handle(), { key: 'ArrowLeft' })
      expect(width()).toBe(start)
      fireEvent.doubleClick(handle())
      const longest = Math.max(...['(2023-05-17) Insurance (Maria Costa)', '(2024-03-12) Water (Águas do Vale)'].map(n => n.length))
      expect(width()).toBeGreaterThanOrEqual(longest * 7)  // (room for every name shown)
      expect(width()).toBeLessThan(2400)
    })
  })
})
