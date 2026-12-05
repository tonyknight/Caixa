// @vitest-environment jsdom
import { cleanup, fireEvent, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { MaintenancePage } from '../src/client/pages/MaintenancePage.tsx'
import { job, ok } from './fake-api.ts'
import { renderWith } from './render.tsx'

afterEach(cleanup)

const queue = (name: string, totals: Record<string, number>, candidates: Record<string, unknown>[]) => ({ queue: name, candidates, totals, basis: { per_page: 6, per_document: 25, measured: { ocr: 0, enrich: 0 } } })
const REPORT = {
  text: queue('text', { documents: 2, pages: 5, characters: 0, seconds: 1200, organized: 0 }, [
    { item_id: 'a', filename: 'scan_00482.pdf', title: '', identity: '', category: 'unrecognized', year: '2022', pages: 3, characters: 0, why: 'needs OCR (scanned pages, not yet read)', organized: false },
  ]),
  reading: queue('reading', { documents: 3, pages: 6, characters: 900, seconds: 1800, organized: 2 }, [
    { item_id: 'b', filename: '(2024-03-12) Water bill (Águas do Vale) [Utilities].pdf', title: 'Water bill', identity: 'Águas do Vale', category: 'unassigned', year: '2024', pages: 1, characters: 300, why: 'organized: not read yet (advisory, the name is kept)', organized: true },
  ]),
  readiness: { documents: 10, with_text: 8, with_summary: 2, with_embeddings: 0 },
}
const TOOLS = { ocr: { ready: true, versions: { ocrmypdf: '17.1', tesseract: '5.3' }, languages: ['eng'], missing: [], advice: '' }, model: { available: true, provider: 'endpoint', model: 'stand-in' } }
const VALUE = { read: 2, date: { agree: 1, of: 2 }, author: { agree: 2, of: 2 }, disagreements: [{ item_id: 'b', filename: 'insurance.pdf', field: 'date', name: '2021-05-10', model: '2022-05-10' }] }

async function show(setup: (api: import('./fake-api.ts').FakeApi) => void = () => undefined, onShowJob = vi.fn()) {
  const view = await renderWith(<MaintenancePage onShowJob={onShowJob} />, (api) => {
    api.generic['maintenance.documents'] = () => ok(REPORT)
    api.generic['maintenance.tools'] = () => ok(TOOLS)
    api.generic['maintenance.value'] = () => ok(VALUE)
    api.generic['documents.reprocess'] = () => ok(job({ id: 21, kind: 'documents-reprocess', status: 'queued', stage: null, result: null }))
    api.generic['documents.enrich'] = () => ok(job({ id: 22, kind: 'documents-enrich', status: 'queued', stage: null, result: null }))
    api.generic['documents.embed'] = () => ok(job({ id: 23, kind: 'documents-embed', status: 'queued', stage: null, result: null }))
    setup(api)
  })
  return { ...view, onShowJob }
}
const calls = (view: { api: { calls: unknown[][] } }, name: string) => view.api.calls.filter(c => c[0] === 'call' && c[1] === name)

describe('the maintenance page', () => {
  it('says what is waiting for OCR and for reading, with pages and an estimate', async () => {
    await show()
    const text = screen.getByRole('region', { name: 'Text: read scanned pages (OCR)' })
    expect(within(text).getByText('2 documents, 5 pages, about 20 minutes')).toBeTruthy()
    expect(within(text).getByText('scan_00482.pdf')).toBeTruthy()
    const reading = screen.getByRole('region', { name: 'Reading: a model on this computer' })
    expect(within(reading).getByText('3 documents (2 organized, read advisorily), about 30 minutes')).toBeTruthy()
  })

  it('starts OCR with the limits typed, and goes to the job', async () => {
    const view = await show()
    const text = screen.getByRole('region', { name: 'Text: read scanned pages (OCR)' })
    fireEvent.change(within(text).getByLabelText('Stop after (minutes)'), { target: { value: '30' } })
    fireEvent.change(within(text).getByLabelText('or after (documents)'), { target: { value: '5' } })
    fireEvent.click(within(text).getByRole('button', { name: 'Read text' }))
    await view.flush()
    expect(view.api.calls.find(c => c[0] === 'call' && c[1] === 'documents.reprocess')![2]).toEqual({ failed: true, max_minutes: 30, max_documents: 5 })
    expect(view.onShowJob).toHaveBeenCalledWith(21)
  })

  it('reads the organized documents advisorily by default, and the others in full when asked', async () => {
    const view = await show()
    const reading = screen.getByRole('region', { name: 'Reading: a model on this computer' })
    fireEvent.click(within(reading).getByRole('button', { name: 'Read with the model' }))
    await view.flush()
    expect(calls(view, 'documents.enrich')[0]![2]).toEqual({ advisory: true })
    fireEvent.change(within(reading).getByLabelText('Read'), { target: { value: 'others' } })
    fireEvent.click(within(reading).getByRole('button', { name: 'Read with the model' }))
    await view.flush()
    expect(calls(view, 'documents.enrich')[1]![2]).toEqual({ advisory: false })
    expect(view.onShowJob).toHaveBeenLastCalledWith(22)
  })

  it('narrows both queues by the filter typed', async () => {
    const view = await show()
    fireEvent.change(screen.getByLabelText('From year'), { target: { value: '2024' } })
    fireEvent.change(screen.getByLabelText('Identity'), { target: { value: 'Águas do Vale' } })
    fireEvent.click(screen.getByRole('button', { name: 'Show' }))
    await view.flush()
    const asked = calls(view, 'maintenance.documents')
    expect(asked[asked.length - 1]![2]).toEqual({ year_from: 2024, identity: 'Águas do Vale' })
    const text = screen.getByRole('region', { name: 'Text: read scanned pages (OCR)' })
    fireEvent.click(within(text).getByRole('button', { name: 'Read text' }))  // (a run is narrowed the same way)
    await view.flush()
    expect(calls(view, 'documents.reprocess')[0]![2]).toEqual({ filter: { year_from: 2024, identity: 'Águas do Vale' } })
  })

  it('shows readiness, the tools and what reading organized documents was worth', async () => {
    const view = await show()
    expect(screen.getByText('8 of 10 documents have text')).toBeTruthy()
    expect(screen.getByText('2 have a summary')).toBeTruthy()
    expect(screen.getByText('OCR is ready (ocrmypdf 17.1, tesseract 5.3).')).toBeTruthy()
    expect(screen.getByText('A model can be used: stand-in (endpoint).')).toBeTruthy()
    expect(screen.getByText('The model has read 2: its date agrees with the name in 1 of 2, its author in 2 of 2.')).toBeTruthy()
    expect(screen.getByText('insurance.pdf: date 2021-05-10 (the model: 2022-05-10)')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Embed for search by meaning' }))
    await view.flush()
    expect(view.onShowJob).toHaveBeenCalledWith(23)
  })

  it('says what is missing when OCR or a model cannot be used, and when nothing has been read', async () => {
    await show((api) => {
      api.generic['maintenance.tools'] = () => ok({ ocr: { ready: false, versions: {}, languages: [], missing: ['tesseract'], advice: 'brew install ocrmypdf' }, model: { available: false, reason: 'off', message: 'Reading documents with a model is turned off in Settings.' } })
      api.generic['maintenance.value'] = () => ok({ read: 0, date: { agree: 0, of: 0 }, author: { agree: 0, of: 0 }, disagreements: [] })
    })
    expect(screen.getByText('OCR is not ready: missing tesseract. brew install ocrmypdf')).toBeTruthy()
    expect(screen.getByText('No model can be used: Reading documents with a model is turned off in Settings.')).toBeTruthy()
    expect(screen.getByText('No organized document has been read yet.')).toBeTruthy()
  })

  it('shows the numbers and no buttons in a box open read-only', async () => {
    await show((api) => { api.readOnly = true })
    expect(screen.getByText('2 documents, 5 pages, about 20 minutes')).toBeTruthy()
    expect(screen.queryByRole('button', { name: 'Read text' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Read with the model' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Embed for search by meaning' })).toBeNull()
    expect(screen.getByText('This box is open read-only, so nothing can be started here.')).toBeTruthy()
  })

  it('says so when nothing is waiting', async () => {
    await show((api) => {
      api.generic['maintenance.documents'] = () => ok({ ...REPORT, text: queue('text', { documents: 0, pages: 0, characters: 0, seconds: 0, organized: 0 }, []) })
    })
    const text = screen.getByRole('region', { name: 'Text: read scanned pages (OCR)' })
    expect(within(text).getByText('Nothing is waiting.')).toBeTruthy()
    expect(within(text).queryByRole('button', { name: 'Read text' })).toBeNull()
  })
})
