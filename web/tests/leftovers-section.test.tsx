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
const status = (counts = { ready: 1, leftover: 4 }) => ok({ folders: [FOLDER], folder: FOLDER, counts: { ...counts, reasons: {} }, files: [{ id: 10, name: 'Receipt.pdf', status: 'leftover', reason: 'does not start with a date in brackets, (YYYY), (YYYY-MM) or (YYYY-MM-DD)' }] })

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

  describe('starting over, updating the pages, and ticking a range', () => {
    const handoffDone = (view: Awaited<ReturnType<typeof show>>, extra: Record<string, unknown> = {}) => view.emit('job.finished', { ...job({ id: 42, kind: 'library-handoff', status: 'done', result: { renamed: 1, inserted: 2, refused: [], library: { ready: 0, leftover: 3 }, pending: { changes: 1, scope: 'pages' }, ...extra } as never }), job: 42 })
    const handOff = async (view: Awaited<ReturnType<typeof show>>) => {
      const go = region('3. Rename and import')
      fireEvent.click(await within(go).findByRole('button', { name: /^Rename and import \d/ }))
      fireEvent.click(within(screen.getByRole('alertdialog')).getByRole('button', { name: 'Rename and import, and delete the originals' }))
      await waitFor(() => expect(calls(view, 'library.handoff')).toHaveLength(1))
    }

    it('offers to update the pages after an import, and updates them', async () => {
      const view = await show((api) => {
        api.generic['people.update'] = () => ok({ job: job({ id: 43, kind: 'refresh', collector: null, source: null, status: 'running', stage: 'drawing', current: 0, total: null, message: '', result: null }), pending: { changes: 1, scope: 'pages' } })
        api.jobList = [...api.jobList, job({ id: 43, kind: 'refresh', collector: null, source: null, status: 'running', stage: 'drawing', current: 0, total: null, message: '', result: null })]
      })
      await handOff(view)
      await handoffDone(view)
      const left = region('4. What is left')
      expect(await within(left).findByText(/The pages of the box need updating to show what was imported/)).toBeTruthy()
      fireEvent.click(within(left).getByRole('button', { name: 'Update the pages' }))
      await waitFor(() => expect(calls(view, 'people.update')).toHaveLength(1))
      await view.emit('job.finished', { ...job({ id: 43, kind: 'refresh', collector: null, source: null, status: 'done', result: null }), job: 43 })
      expect(await within(left).findByText('The pages are updated.')).toBeTruthy()
      expect(within(left).queryByRole('button', { name: 'Update the pages' })).toBeNull()
    })

    it('does not offer it when nothing is waiting', async () => {
      const view = await show()
      await handOff(view)
      await handoffDone(view, { pending: { changes: 0, scope: null } })
      await within(region('4. What is left')).findByText('1 renamed, 2 imported. 3 left.')
      expect(within(region('4. What is left')).queryByRole('button', { name: 'Update the pages' })).toBeNull()
    })

    it('lets the pass be forgotten: ticks, names, what was said and the proposals all go, and the files are not touched', async () => {
      const view = await show((api) => { api.generic['library.forget'] = () => ok({ forgotten: 4, folder: '/library' }) })
      const found = region('2. What was found')
      const line = (await within(found).findByText('Water.pdf')).closest('tr')!
      fireEvent.change(within(line).getByLabelText('Proposed name for Water.pdf'), { target: { value: '(2024-03-12) Water (Aguas)' } })
      fireEvent.click(within(line).getByRole('checkbox'))
      await handOff(view)
      await handoffDone(view)
      await within(region('4. What is left')).findByText('1 renamed, 2 imported. 3 left.')
      const before = calls(view, 'library.proposals').length
      expect(within(region('1. Folder')).getByText(/Start over forgets this pass/)).toBeTruthy()
      fireEvent.click(within(region('1. Folder')).getByRole('button', { name: 'Start over' }))
      await waitFor(() => expect(calls(view, 'library.forget')).toHaveLength(1))
      await waitFor(() => expect(calls(view, 'library.proposals').length).toBeGreaterThan(before))  // (read again)
      expect(screen.queryByRole('region', { name: '4. What is left' })).toBeNull()
      expect(screen.queryByRole('status')).toBeNull()
      const again = (await within(found).findByText('Water.pdf')).closest('tr')!
      expect((within(again).getByLabelText('Proposed name for Water.pdf') as HTMLInputElement).value).toBe('(2024-03-12) Water (Águas do Vale)')  // (what was typed is gone)
      expect((within(again).getByRole('checkbox') as HTMLInputElement).checked).toBe(false)
      expect((within(region('3. Rename and import')).getByRole('button', { name: /^Rename and import/ }) as HTMLButtonElement).disabled).toBe(false)  // (the one already named is still there)
    })

    it('has no Start over where nothing can change, or before a folder was looked at', async () => {
      await show((api) => { api.readOnly = true })
      await within(region('2. What was found')).findByText('Insurance_2023-05 (Maria Costa).pdf')
      expect(within(region('1. Folder')).queryByRole('button', { name: 'Start over' })).toBeNull()
      cleanup()
      await show((api) => {
        api.generic['library.status'] = () => ok({ folders: [], folder: null, counts: { ready: 0, leftover: 0, reasons: {} }, files: [] })
        api.generic['library.proposals'] = () => ok({ folder: null, counts: { proposed: 0, accepted: 0, edited: 0, skipped: 0, waiting: 0, groups: { ready: 0, partial: 0, none: 0 } }, proposals: [] })
      })
      await within(region('2. What was found')).findByText('Nothing has been looked at yet.')
      expect(within(region('1. Folder')).queryByRole('button', { name: 'Start over' })).toBeNull()
    })

    const MANY = [21, 22, 23, 24, 25].map(id => row(id, `f${id}.pdf`, id === 23 ? 'Not a name' : `(2024-01-0${id - 20}) Thing (Maria Costa)`, 0.5, 'ready'))
    const tickFor = (id: number) => within(region('2. What was found')).getByLabelText(`Rename and import f${id}.pdf`) as HTMLInputElement
    const showMany = () => show((api) => {
      api.generic['library.proposals'] = () => ok({ folder: FOLDER, counts: { proposed: 5, accepted: 0, edited: 0, skipped: 0, waiting: 0, groups: { ready: 5, partial: 0, none: 0 } }, proposals: MANY })
    })

    it('ticks a whole run when the last of it is clicked with Shift held, skipping what cannot be ticked', async () => {
      await showMany()
      await within(region('2. What was found')).findByText('f21.pdf')
      expect(within(region('2. What was found')).getByText(/Hold Shift and click to tick or untick a whole run of files/)).toBeTruthy()
      fireEvent.click(tickFor(21))
      fireEvent.click(tickFor(24), { shiftKey: true })
      expect([21, 22, 23, 24, 25].map(id => tickFor(id).checked)).toEqual([true, true, false, true, false])  // (23 is not a name the import takes)
      // a plain click ticks one and moves the start of the next run
      fireEvent.click(tickFor(25))
      expect(tickFor(25).checked).toBe(true)
      fireEvent.click(tickFor(22), { shiftKey: true })  // (22 was ticked: this unticks it, and the run 25..22 with it)
      expect([21, 22, 23, 24, 25].map(id => tickFor(id).checked)).toEqual([true, false, false, false, false])
    })

    it('ticks a run upwards too, and a Shift click with nothing before it is a plain click', async () => {
      await showMany()
      await within(region('2. What was found')).findByText('f21.pdf')
      fireEvent.click(tickFor(24), { shiftKey: true })  // (no earlier click: only itself)
      expect([21, 22, 23, 24, 25].map(id => tickFor(id).checked)).toEqual([false, false, false, true, false])
      fireEvent.click(tickFor(21), { shiftKey: true })  // (from 24 up to 21)
      expect([21, 22, 23, 24, 25].map(id => tickFor(id).checked)).toEqual([true, true, false, true, false])
    })

    it('takes a name that gives a month, (YYYY-MM), as one the import takes', async () => {
      const MONTHS = MANY.map(r => r.file_id === 22 ? { ...r, proposed: '(2024-01) Thing (Maria Costa)' } : r)
      await show((api) => {
        api.generic['library.proposals'] = () => ok({ folder: FOLDER, counts: { proposed: 5, accepted: 0, edited: 0, skipped: 0, waiting: 0, groups: { ready: 5, partial: 0, none: 0 } }, proposals: MONTHS })
      })
      await within(region('2. What was found')).findByText('f21.pdf')
      fireEvent.click(tickFor(21))
      fireEvent.click(tickFor(24), { shiftKey: true })
      expect([21, 22, 23, 24, 25].map(id => tickFor(id).checked)).toEqual([true, true, false, true, false])  // (22 is (2024-01): ticked with the run)
    })

    it('forgets where a run began when the list changes', async () => {
      await showMany()
      await within(region('2. What was found')).findByText('f21.pdf')
      fireEvent.click(tickFor(21))
      fireEvent.click(within(region('2. What was found')).getByRole('tab', { name: /^Partly named/ }))
      fireEvent.click(within(region('2. What was found')).getByRole('tab', { name: /^Can be named/ }))
      await within(region('2. What was found')).findByText('f21.pdf')
      fireEvent.click(tickFor(24), { shiftKey: true })  // (the start was forgotten: only 24)
      expect([21, 22, 23, 24, 25].map(id => tickFor(id).checked)).toEqual([true, false, false, true, false])
    })
  })

  describe('a new look starts from nothing', () => {
    const OTHER = { id: 2, path: '/other', scanned_at: '2026-12-08T10:00:00+00:00' }
    const NEW_ROWS = [row(31, 'Fresh.pdf', '(2025-01-02) Fresh (Maria Costa)', 0.9, 'ready')]
    const byFolder = (api: import('./fake-api.ts').FakeApi, scanned: { value: boolean }) => {
      api.generic['library.proposals'] = (params) => {
        if (params.folder === '/other') return ok({ folder: OTHER, counts: { proposed: 1, accepted: 0, edited: 0, skipped: 0, waiting: 0, groups: { ready: scanned.value ? 1 : 0, partial: 0, none: 0 } }, proposals: scanned.value ? NEW_ROWS : [] })
        return proposals(params)
      }
      api.generic['library.status'] = (params) => params.folder === '/other'
        ? ok({ folders: [FOLDER, OTHER], folder: scanned.value ? OTHER : null, counts: { ready: 0, leftover: 1, reasons: {} }, files: [] })
        : status()
    }
    const lookAt = async (path: string) => {
      const folder = region('1. Folder')
      fireEvent.change(await within(folder).findByLabelText('Folder of PDFs to name'), { target: { value: path } })
      fireEvent.click(within(folder).getByRole('button', { name: 'Look for names' }))
    }

    it('clears step 2 at once when a look starts, says it is looking, and shows only the new folder when it ends', async () => {
      const scanned = { value: false }
      const view = await show((api) => { byFolder(api, scanned) })
      const found = region('2. What was found')
      const old = (await within(found).findByText('Water.pdf')).closest('tr')!
      fireEvent.click(within(old).getByRole('checkbox'))  // (a tick from the old run)
      await lookAt('/other')
      await waitFor(() => expect(calls(view, 'library.look')).toHaveLength(1))
      expect(calls(view, 'library.look')[0]![2]).toEqual({ folder: '/other' })
      expect(within(found).queryByText('Water.pdf')).toBeNull()  // (nothing of the old run)
      expect(within(found).queryByRole('tab')).toBeNull()
      expect(within(found).getByText('Looking at the folder. What it finds will appear here.')).toBeTruthy()
      expect((within(region('3. Rename and import')).queryByRole('button', { name: /^Rename and import/ }) as HTMLButtonElement | null)?.disabled ?? true).toBe(true)
      scanned.value = true
      await view.emit('job.finished', { ...job({ id: 41, kind: 'library-look', status: 'done', result: { scan: { seen: 1 }, ready: 0, leftover: 1, analyzed: 1 } as never }), job: 41 })
      await within(found).findByText('Fresh.pdf')
      expect(within(found).queryByText('Water.pdf')).toBeNull()
      expect(calls(view, 'library.proposals').some(c => (c[2] as Record<string, unknown>).folder === '/other')).toBe(true)  // (asked for this folder, not the newest)
      expect(within(found).queryByText('Looking at the folder. What it finds will appear here.')).toBeNull()
      const fresh = within(found).getByText('Fresh.pdf').closest('tr')!
      expect((within(fresh).getByRole('checkbox') as HTMLInputElement).checked).toBe(true)  // (ticked afresh: sure, and nothing carried over)
    })

    it('leaves step 2 as it was when the look could not start', async () => {
      await show((api) => { api.generic['library.look'] = () => ({ ok: false, error: { code: -32000, message: '/nowhere is not a folder.', kind: 'invalid_params' } }) })
      const found = region('2. What was found')
      await within(found).findByText('Water.pdf')
      await lookAt('/nowhere')
      await screen.findByText('Something went wrong: /nowhere is not a folder.')
      expect(within(found).getByText('Water.pdf')).toBeTruthy()
      expect(within(found).queryByText(/Looking at the folder/)).toBeNull()
    })

    it('clears it for the same folder too, and reads what the look found when it ends', async () => {
      const view = await show()
      const found = region('2. What was found')
      const typed = (await within(found).findByText('Water.pdf')).closest('tr')!
      fireEvent.change(within(typed).getByLabelText('Proposed name for Water.pdf'), { target: { value: '(2024-03-12) Typed (Aguas)' } })
      await lookAt('/library')
      await waitFor(() => expect(calls(view, 'library.look')).toHaveLength(1))
      expect(within(found).queryByText('Water.pdf')).toBeNull()
      await view.emit('job.finished', { ...job({ id: 41, kind: 'library-look', status: 'done', result: { scan: { seen: 4 }, ready: 1, leftover: 4, analyzed: 0 } as never }), job: 41 })
      const again = (await within(found).findByText('Water.pdf')).closest('tr')!
      expect((within(again).getByLabelText('Proposed name for Water.pdf') as HTMLInputElement).value).toBe('(2024-03-12) Water (Águas do Vale)')  // (what was typed is gone)
    })

    it('shows what a look found even when it was cancelled part way', async () => {
      const view = await show()
      const found = region('2. What was found')
      await within(found).findByText('Water.pdf')
      await lookAt('/library')
      await waitFor(() => expect(calls(view, 'library.look')).toHaveLength(1))
      const before = calls(view, 'library.proposals').length
      await view.emit('job.finished', { ...job({ id: 41, kind: 'library-look', status: 'cancelled', result: null }), job: 41 })
      await waitFor(() => expect(calls(view, 'library.proposals').length).toBeGreaterThan(before))
      expect(await within(found).findByText('Water.pdf')).toBeTruthy()
      expect(within(found).queryByText(/Looking at the folder/)).toBeNull()
    })

    it('hands off and starts over for the folder it is showing', async () => {
      const scanned = { value: true }
      const view = await show((api) => { byFolder(api, scanned); api.generic['library.forget'] = () => ok({ forgotten: 1, folder: '/other' }) })
      await lookAt('/other')
      await waitFor(() => expect(calls(view, 'library.look')).toHaveLength(1))
      await view.emit('job.finished', { ...job({ id: 41, kind: 'library-look', status: 'done', result: { scan: { seen: 1 }, ready: 0, leftover: 1, analyzed: 1 } as never }), job: 41 })
      await within(region('2. What was found')).findByText('Fresh.pdf')
      fireEvent.click(within(region('1. Folder')).getByRole('button', { name: 'Start over' }))
      await waitFor(() => expect(calls(view, 'library.forget')).toHaveLength(1))
      expect(calls(view, 'library.forget')[0]![2]).toEqual({ folder: '/other' })
    })
  })

  it('paginates proposals past 300 rows and isolates row edits', async () => {
    const allRows = Array.from({ length: 320 }, (_, i) =>
      row(1000 + i, `Doc_${i}.pdf`, `(2024-01-01) Doc ${i} (Acme)`, 0.95, 'ready'),
    )
    const view = await show((api) => {
      api.generic['library.status'] = () => status({ ready: 0, leftover: 320 })
      api.generic['library.proposals'] = (params) => {
        const limit = Number(params.limit ?? 300)
        const offset = Number(params.offset ?? 0)
        const slice = allRows.slice(offset, offset + limit)
        return ok({
          folder: FOLDER,
          counts: { proposed: 320, accepted: 0, edited: 0, skipped: 0, waiting: 0, groups: { ready: 320, partial: 0, none: 0 } },
          proposals: slice,
        })
      }
    })
    const found = region('2. What was found')
    await within(found).findByText('Doc_0.pdf')
    expect(within(found).queryByText('Doc_310.pdf')).toBeNull()
    expect(within(found).getByText('Showing the first 300 of 320.')).toBeTruthy()

    // Edit row 0 without losing focus/values when loading more
    const box0 = within(found).getByLabelText('Proposed name for Doc_0.pdf') as HTMLInputElement
    fireEvent.change(box0, { target: { value: '(2024-02-02) Custom (Acme)' } })
    expect(box0.value).toBe('(2024-02-02) Custom (Acme)')

    const moreButton = within(found).getByRole('button', { name: 'Show more' })
    fireEvent.click(moreButton)
    await within(found).findByText('Doc_319.pdf')
    expect(calls(view, 'library.proposals').some(c => (c[2] as Record<string, unknown>).offset === 300)).toBe(true)
    expect((within(found).getByLabelText('Proposed name for Doc_0.pdf') as HTMLInputElement).value).toBe('(2024-02-02) Custom (Acme)')
    const row319 = within(found).getByText('Doc_319.pdf').closest('tr')!
    expect((within(row319).getByRole('checkbox') as HTMLInputElement).checked).toBe(true)
    expect(within(found).queryByRole('button', { name: 'Show more' })).toBeNull()
  })
})
