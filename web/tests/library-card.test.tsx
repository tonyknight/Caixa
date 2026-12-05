// @vitest-environment jsdom
import { cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { MaintenancePage } from '../src/client/pages/MaintenancePage.tsx'
import { fail, job, ok } from './fake-api.ts'
import { renderWith } from './render.tsx'

afterEach(cleanup)

const FOLDER = { id: 1, path: '/library', scanned_at: '2026-12-05T10:00:00+00:00' }
const STATUS = { folders: [FOLDER], folder: FOLDER, counts: { ready: 3, leftover: 3, reasons: {} }, files: [] }
const evidence = (part: string, quote: string | null, page: number | null, note: string, source = 'name') => ({ part, source, quote, page, note })
const PROPOSALS = {
  folder: FOLDER,
  counts: { proposed: 2, accepted: 1, edited: 0, skipped: 0, waiting: 1 },
  proposals: [
    { file_id: 7, path: '/library/Insurance_2023-05_Banco Atlântico.pdf', name: 'Insurance_2023-05_Banco Atlântico.pdf', proposed: '(2023-05-17) Insurance (Banco Atlântico)', confidence: 0.9, state: 'proposed', missing: [], parts: {},
      evidence: [evidence('date', '2023-05', null, 'year and month'), evidence('date', '17 May 2023', 2, 'the only day written on the pages within it', 'page')] },
    { file_id: 8, path: '/library/Receipt.pdf', name: 'Receipt.pdf', proposed: 'Receipt', confidence: 0, state: 'proposed', missing: ['date', 'author'], parts: {}, evidence: [] },
    { file_id: 9, path: '/library/Lease.pdf', name: 'Lease.pdf', proposed: '(2022) Lease (Rui Pereira)', confidence: 0.7, state: 'accepted', missing: [], parts: {}, evidence: [] },
  ],
}

async function show(setup: (api: import('./fake-api.ts').FakeApi) => void = () => undefined, options: { onShowJob?: (id: number) => void } = {}) {
  const onShowJob = options.onShowJob ?? vi.fn()
  const view = await renderWith(<MaintenancePage onShowJob={onShowJob} />, (api) => {
    api.generic['maintenance.documents'] = () => ok({ text: { candidates: [], totals: { documents: 0, pages: 0, characters: 0, seconds: 0, organized: 0 } }, reading: { candidates: [], totals: { documents: 0, pages: 0, characters: 0, seconds: 0, organized: 0 } }, readiness: { documents: 0, with_text: 0, with_summary: 0, with_embeddings: 0 } })
    api.generic['maintenance.tools'] = () => ok({ ocr: { ready: true, versions: {}, languages: [], missing: [], advice: '' }, model: { available: false, message: 'none' } })
    api.generic['maintenance.value'] = () => ok({ read: 0, date: { agree: 0, of: 0 }, author: { agree: 0, of: 0 }, disagreements: [] })
    api.generic['library.status'] = () => ok(STATUS)
    api.generic['library.proposals'] = () => ok(PROPOSALS)
    api.generic['library.renames'] = () => ok({ renames: [] })
    setup(api)
  })
  return { ...view, onShowJob }
}
const calls = (view: { api: { calls: unknown[][] } }, name: string) => view.api.calls.filter(c => c[0] === 'call' && c[1] === name)
const card = () => screen.getByRole('region', { name: 'Library: name the PDFs that were left over' })

describe('the library card', () => {
  it('says what was scanned and proposed, and shows each proposal with what it was read from', async () => {
    await show()
    await within(card()).findByText('/library')
    expect(within(card()).getByText('3 ready for the organized import, 3 left over')).toBeTruthy()
    expect(within(card()).getByText('2 proposed, 1 accepted, 0 edited, 0 skipped, 1 waiting for a proposal')).toBeTruthy()
    const row = within(card()).getByDisplayValue('(2023-05-17) Insurance (Banco Atlântico)').closest('tr')!
    expect(within(row).getByText('Insurance_2023-05_Banco Atlântico.pdf')).toBeTruthy()
    expect(within(row).getByText('90%')).toBeTruthy()
    expect(within(row).getByText(/“17 May 2023” \(page 2\)/)).toBeTruthy()
    const bare = within(card()).getByDisplayValue('Receipt').closest('tr')!
    expect(within(bare).getByText('missing date, author')).toBeTruthy()
    expect(within(bare).getByText('0%')).toBeTruthy()
  })

  it('accepts, skips and edits a proposal, through the calls, and shows the result', async () => {
    const view = await show((api) => { api.generic['library.decide'] = () => ok({ changed: 1, refused: [] }) })
    const row = (await within(card()).findByDisplayValue('(2023-05-17) Insurance (Banco Atlântico)')).closest('tr')!
    fireEvent.click(within(row).getByRole('button', { name: 'Accept' }))
    await waitFor(() => expect(calls(view, 'library.decide')).toHaveLength(1))
    expect(calls(view, 'library.decide')[0]![2]).toEqual({ file_ids: [7], state: 'accepted' })
    fireEvent.click(within(row).getByRole('button', { name: 'Skip' }))
    await waitFor(() => expect(calls(view, 'library.decide')).toHaveLength(2))
    expect(calls(view, 'library.decide')[1]![2]).toEqual({ file_ids: [7], state: 'skipped' })
    // an edit: the name box changes, and "Accept" becomes "Save edit"
    fireEvent.change(within(row).getByLabelText('Proposed name for Insurance_2023-05_Banco Atlântico.pdf'), { target: { value: '(2023) Home insurance (Banco Atlântico)' } })
    expect(within(row).queryByRole('button', { name: 'Accept' })).toBeNull()
    fireEvent.click(within(row).getByRole('button', { name: 'Save edit' }))
    await waitFor(() => expect(calls(view, 'library.decide')).toHaveLength(3))
    expect(calls(view, 'library.decide')[2]![2]).toEqual({ file_ids: [7], state: 'edited', name: '(2023) Home insurance (Banco Atlântico)' })
  })

  it('keeps a name typed in one row when another row changes and the review is read again', async () => {
    const view = await show((api) => { api.generic['library.decide'] = () => ok({ changed: 1, refused: [] }) })
    const receipt = (await within(card()).findByDisplayValue('Receipt')).closest('tr')!
    fireEvent.change(within(receipt).getByLabelText('Proposed name for Receipt.pdf'), { target: { value: '(2024-03-12) Receipt (Maria Costa)' } })
    const insurance = within(card()).getByDisplayValue('(2023-05-17) Insurance (Banco Atlântico)').closest('tr')!
    fireEvent.click(within(insurance).getByRole('button', { name: 'Skip' }))
    await waitFor(() => expect(calls(view, 'library.proposals').length).toBeGreaterThan(1))  // (it was read again)
    expect((within(card()).getByLabelText('Proposed name for Receipt.pdf') as HTMLInputElement).value).toBe('(2024-03-12) Receipt (Maria Costa)')
    expect(within(receipt).getByRole('button', { name: 'Save edit' })).toBeTruthy()
  })

  it('accepts all the confident ones, and says how many', async () => {
    const view = await show((api) => { api.generic['library.accept'] = () => ok({ accepted: 4 }) })
    fireEvent.click(await within(card()).findByRole('button', { name: 'Accept all confident' }))
    await within(card()).findByText('Accepted: 4.')
    expect(calls(view, 'library.accept')[0]![2]).toEqual({ min_confidence: 0.9 })
  })

  it('renames the accepted as a job, going to it, and undoes the last rename', async () => {
    const onShowJob = vi.fn()
    const view = await show((api) => {
      api.generic['library.rename'] = () => ok(job({ id: 31, kind: 'library-rename', status: 'queued', stage: null, result: null }))
      api.generic['library.renames'] = () => ok({ renames: [{ id: 2, file_id: 9, old_path: '/library/Lease.pdf', new_path: '/library/(2022) Lease (Rui Pereira).pdf', sha256: 'x', at: 'then', undone_at: null }] })
      api.generic['library.undo'] = () => ok({ restored: '/library/Lease.pdf', rename: 2 })
    }, { onShowJob })
    fireEvent.click(await within(card()).findByRole('button', { name: 'Rename accepted (1)' }))
    await waitFor(() => expect(onShowJob).toHaveBeenCalledWith(31))
    expect(calls(view, 'library.rename')).toHaveLength(1)
    await within(card()).findByText(/Last renamed: Lease\.pdf → \(2022\) Lease \(Rui Pereira\)\.pdf\./)
    fireEvent.click(within(card()).getByRole('button', { name: 'Undo last rename' }))
    await within(card()).findByText('Lease.pdf has its old name back.')
  })

  it('hands the ready ones to the organized import only after being told the originals are deleted', async () => {
    const onShowJob = vi.fn()
    const view = await show((api) => { api.generic['library.import'] = () => ok(job({ id: 51, kind: 'import', status: 'queued', stage: null, result: null })) }, { onShowJob })
    fireEvent.click(await within(card()).findByRole('button', { name: 'Import the ready ones (3)' }))
    const sure = screen.getByRole('alertdialog')
    expect(within(sure).getByText(/each original is DELETED from the folder once it is filed, and this cannot be undone/)).toBeTruthy()
    expect(calls(view, 'library.import')).toHaveLength(0)  // (not yet)
    fireEvent.click(within(sure).getByRole('button', { name: 'Cancel' }))
    expect(screen.queryByRole('alertdialog')).toBeNull()
    expect(calls(view, 'library.import')).toHaveLength(0)
    fireEvent.click(within(card()).getByRole('button', { name: 'Import the ready ones (3)' }))
    fireEvent.click(within(screen.getByRole('alertdialog')).getByRole('button', { name: 'Import and delete the originals' }))
    await waitFor(() => expect(onShowJob).toHaveBeenCalledWith(51))
    expect(calls(view, 'library.import')[0]![2]).toEqual({ confirm: true })
  })

  it('offers no hand-off when nothing is ready', async () => {
    await show((api) => { api.generic['library.status'] = () => ok({ ...STATUS, counts: { ready: 0, leftover: 3, reasons: {} } }) })
    await within(card()).findByText('/library')
    expect(within(card()).queryByRole('button', { name: /^Import the ready ones/ })).toBeNull()
  })

  it('scans a folder and proposes names with the limits typed, each as a job', async () => {
    const onShowJob = vi.fn()
    const view = await show((api) => {
      api.generic['library.scan'] = () => ok(job({ id: 41, kind: 'library-scan', status: 'queued', stage: null, result: null }))
      api.generic['library.analyze'] = () => ok(job({ id: 42, kind: 'library-analyze', status: 'queued', stage: null, result: null }))
    }, { onShowJob })
    const scan = await within(card()).findByRole('button', { name: 'Scan' })
    expect((scan as HTMLButtonElement).disabled).toBe(true)  // (no folder typed)
    fireEvent.change(within(card()).getByLabelText('Folder of PDFs'), { target: { value: ' /library ' } })
    fireEvent.click(scan)
    await waitFor(() => expect(onShowJob).toHaveBeenCalledWith(41))
    expect(calls(view, 'library.scan')[0]![2]).toEqual({ folder: '/library' })
    fireEvent.change(within(card()).getByLabelText('Stop after (minutes)'), { target: { value: '30' } })
    fireEvent.change(within(card()).getByLabelText('or after (documents)'), { target: { value: '5' } })
    fireEvent.click(within(card()).getByRole('button', { name: 'Propose names' }))
    await waitFor(() => expect(onShowJob).toHaveBeenCalledWith(42))
    expect(calls(view, 'library.analyze')[0]![2]).toEqual({ max_minutes: 30, max_documents: 5 })
  })

  it('shows a PDF over the page, from the route the sidecar serves, and closes it', async () => {
    await show()
    const row = (await within(card()).findByDisplayValue('Receipt')).closest('tr')!
    fireEvent.click(within(row).getByRole('button', { name: 'Open' }))
    const dialog = screen.getByRole('dialog', { name: 'Showing Receipt.pdf' })
    expect(within(dialog).getByTitle('Receipt.pdf').getAttribute('src')).toBe('/library/8')
    fireEvent.click(within(dialog).getByRole('button', { name: 'Close' }))
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  it('says what was refused', async () => {
    await show((api) => { api.generic['library.decide'] = () => fail('invalid_params', 'A name cannot be empty.') })
    const row = (await within(card()).findByDisplayValue('Receipt')).closest('tr')!
    fireEvent.click(within(row).getByRole('button', { name: 'Skip' }))
    await screen.findByText('Something went wrong: A name cannot be empty.')
  })

  it('offers nothing that changes anything in a box open read-only, but still lets a PDF be read', async () => {
    await show((api) => { api.readOnly = true })
    const row = (await within(card()).findByDisplayValue('Receipt')).closest('tr')!
    for (const name of ['Accept', 'Skip', 'Save edit']) expect(within(row).queryByRole('button', { name })).toBeNull()
    for (const name of ['Scan', 'Propose names', 'Accept all confident', /^Rename accepted/, /^Import the ready ones/, 'Undo last rename']) expect(within(card()).queryByRole('button', { name })).toBeNull()
    expect((within(row).getByLabelText('Proposed name for Receipt.pdf') as HTMLInputElement).disabled).toBe(true)
    expect(within(row).getByRole('button', { name: 'Open' })).toBeTruthy()
  })

  it('says so when nothing has been scanned', async () => {
    await show((api) => {
      api.generic['library.status'] = () => ok({ folders: [], folder: null, counts: { ready: 0, leftover: 0, reasons: {} }, files: [] })
      api.generic['library.proposals'] = () => ok({ folder: null, counts: { proposed: 0, accepted: 0, edited: 0, skipped: 0, waiting: 0 }, proposals: [] })
    })
    await within(card()).findByText('No folder has been scanned yet.')
  })
})
