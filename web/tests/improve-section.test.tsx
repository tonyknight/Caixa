// @vitest-environment jsdom
import { cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ImproveSection } from '../src/client/pages/ImproveSection.tsx'
import { job, ok } from './fake-api.ts'
import { renderWith } from './render.tsx'

afterEach(cleanup)

const READINESS = { documents: 10, with_text: 8, with_summary: 2, with_embeddings: 0 }
const group = (identity: string, category: string, documents: number, pages: number, seconds: number, withWorkers: number) => ({ identity, category, documents, pages, seconds, seconds_with_workers: withWorkers })
const PEOPLE = [group('Maria Costa', 'family', 3, 9, 540, 135), group('Rui Pereira', 'friends', 2, 4, 240, 60), group('', 'unrecognized', 1, 2, 120, 30)]
const groups = (task: string, list = PEOPLE) => ok({
  task, groups: list, workers: 4, basis: { per_page: 6, per_document: 25 }, readiness: READINESS,
  totals: { documents: list.reduce((n, g) => n + g.documents, 0), pages: list.reduce((n, g) => n + g.pages, 0), seconds: list.reduce((n, g) => n + g.seconds, 0), seconds_with_workers: list.reduce((n, g) => n + g.seconds_with_workers, 0) },
})
const TOOLS = { ocr: { ready: true, versions: {}, languages: [], missing: [], advice: '' }, model: { available: true, provider: 'apple', model: 'Apple Intelligence' } }
const trial = (id: number, model: string, provider: string, rows = 2) => ({ id, provider, model, made_at: 'then', requested: rows, seconds: 12, status: 'done', rows, kept: 0, agreement: { date: { agree: 1, of: 2 }, author: { agree: 2, of: 2 } } })
const rowsOf = (id: number) => [
  { trial_id: id, item_id: 'a', filename: '(2024-03-12) Water bill (Águas do Vale).pdf', name_date: '2024-03-12', name_author: 'Águas do Vale', summary: `Summary A by ${id}`, model_date: '2024-03-12', model_author: 'Águas do Vale', date_agrees: 1, author_agrees: 1, error: null, kept: 0 },
  { trial_id: id, item_id: 'b', filename: '(2021-05-10) Insurance (Seguradora).pdf', name_date: '2021-05-10', name_author: 'Seguradora', summary: `Summary B by ${id}`, model_date: '2022-05-10', model_author: 'Seguradora', date_agrees: 0, author_agrees: 1, error: null, kept: 0 },
  { trial_id: id, item_id: 'c', filename: 'Scan.pdf', name_date: null, name_author: null, summary: null, model_date: null, model_author: null, date_agrees: null, author_agrees: null, error: 'it has no text yet: read its scans first (OCR)', kept: 0 },
]

async function show(setup: (api: import('./fake-api.ts').FakeApi) => void = () => undefined, onShowJob = vi.fn()) {
  const view = await renderWith(<ImproveSection onShowJob={onShowJob} />, (api) => {
    api.generic['maintenance.groups'] = params => groups(String(params.task))
    api.generic['maintenance.tools'] = () => ok(TOOLS)
    api.generic['documents.summaries.trials'] = () => ok({ trials: [] })
    api.generic['documents.reprocess'] = () => ok(job({ id: 51, kind: 'documents-reprocess', status: 'running', stage: 'reprocessing', current: 0, total: null, message: '', result: null }))
    api.generic['documents.embed'] = () => ok(job({ id: 52, kind: 'documents-embed', status: 'running', stage: 'embedding', current: 0, total: null, message: '', result: null }))
    api.generic['documents.summaries.try'] = () => ok(job({ id: 53, kind: 'documents-summaries-try', status: 'running', stage: 'trying', current: 0, total: null, message: '', result: null }))
    api.jobList = [51, 52, 53].map(id => job({ id, kind: 'x', status: 'running', stage: 'working', current: 0, total: null, message: '', result: null }))
    setup(api)
  })
  return { ...view, onShowJob }
}
const calls = (view: { api: { calls: unknown[][] } }, name: string) => view.api.calls.filter(c => c[0] === 'call' && c[1] === name)
const table = () => screen.getByRole('table', { name: 'Who needs it' })
const row = (name: string) => within(table()).getByText(name).closest('tr')!

describe('improving the PDFs already in Caixa', () => {
  it('says what the box has in one line and offers three tasks that say what they give and what they never change', async () => {
    await show()
    await screen.findByText('10 PDFs in Caixa: 8 have searchable text, 2 have a summary, 0 can be found by meaning.')
    for (const name of ['Make scans searchable', 'Write summaries', 'Find by meaning']) expect(screen.getByRole('tab', { name })).toBeTruthy()
    expect(screen.getByText('Words on scanned pages can be found by Search and Ask.')).toBeTruthy()
    expect(screen.getByText('Name, date, author, tags, folder.')).toBeTruthy()
    fireEvent.click(screen.getByRole('tab', { name: 'Find by meaning' }))
    expect(await screen.findByText('Search and Ask find documents by what they are about, not only by the exact words.')).toBeTruthy()
    expect(screen.getByText('The documents themselves.')).toBeTruthy()
  })

  it('lists who needs it by identity, with documents, pages and the time for the workers', async () => {
    await show()
    await within(table()).findByText('Maria Costa')
    expect(within(row('Maria Costa')).getByText('family')).toBeTruthy()
    expect(within(row('Maria Costa')).getByText('3')).toBeTruthy()
    expect(within(row('Maria Costa')).getByText('9')).toBeTruthy()
    expect(within(row('Maria Costa')).getByText('about 2 minutes')).toBeTruthy()  // 135 s
    expect(within(table()).getByText('(no identity)')).toBeTruthy()
    expect(within(row('Rui Pereira')).getByText('about 1 minute')).toBeTruthy()
  })

  it('totals what is ticked, with the time for the Settings workers', async () => {
    await show()
    await within(table()).findByText('Maria Costa')
    expect(screen.getByText('Selected: 0 of 3 identities, 0 documents, less than a minute (workers in Settings: 4)')).toBeTruthy()
    fireEvent.click(within(row('Maria Costa')).getByRole('checkbox'))
    expect(screen.getByText('Selected: 1 of 3 identities, 3 documents, about 2 minutes (workers in Settings: 4)')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Select all' }))
    expect(screen.getByText('Selected: 3 of 3 identities, 6 documents, about 4 minutes (workers in Settings: 4)')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Select none' }))
    expect(screen.getByText(/^Selected: 0 of 3 identities/)).toBeTruthy()
  })

  it('narrows the table by a search and selects only what is shown', async () => {
    await show()
    await within(table()).findByText('Maria Costa')
    fireEvent.change(screen.getByLabelText('Search the identities'), { target: { value: 'rui' } })
    expect(within(table()).queryByText('Maria Costa')).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: 'Select all' }))
    expect(screen.getByText(/^Selected: 1 of 3 identities, 2 documents/)).toBeTruthy()
  })

  it('reads the scans of the identities ticked, in the tab, and recounts when it ends', async () => {
    const onShowJob = vi.fn()
    const view = await show(() => undefined, onShowJob)
    await within(table()).findByText('Maria Costa')
    const run = screen.getByRole('button', { name: 'Read the scans' }) as HTMLButtonElement
    expect(run.disabled).toBe(true)  // (nobody ticked)
    fireEvent.click(within(row('Maria Costa')).getByRole('checkbox'))
    fireEvent.click(within(row('(no identity)')).getByRole('checkbox'))
    fireEvent.change(screen.getByLabelText('Stop after (minutes)'), { target: { value: '30' } })
    fireEvent.click(run)
    await waitFor(() => expect(calls(view, 'documents.reprocess')).toHaveLength(1))
    expect(calls(view, 'documents.reprocess')[0]![2]).toEqual({ identities: ['Maria Costa', ''], max_minutes: 30 })
    expect(onShowJob).not.toHaveBeenCalled()
    await view.emit('job.progress', { job: 51, stage: 'reprocessing', current: 2, total: 4, message: 'scan.pdf' })
    expect(within(screen.getByRole('status', { name: 'Progress' })).getByText('2 of 4')).toBeTruthy()
    const before = calls(view, 'maintenance.groups').length
    await view.emit('job.finished', { ...job({ id: 51, kind: 'documents-reprocess', status: 'done', result: { reprocessed: 4, improved: 3, failed: 1, done: 4, remaining: 0, stopped_by: 'finished' } as never }), job: 51 })
    await waitFor(() => expect(calls(view, 'maintenance.groups').length).toBeGreaterThan(before))
    expect(await screen.findByText('4 read, 3 made searchable, 1 not; 0 left.')).toBeTruthy()
  })

  it('says what is left when a run stopped at its limit', async () => {
    const view = await show()
    await within(table()).findByText('Maria Costa')
    fireEvent.click(within(row('Maria Costa')).getByRole('checkbox'))
    fireEvent.click(screen.getByRole('button', { name: 'Read the scans' }))
    await waitFor(() => expect(calls(view, 'documents.reprocess')).toHaveLength(1))
    await view.emit('job.finished', { ...job({ id: 51, kind: 'documents-reprocess', status: 'done', result: { reprocessed: 1, improved: 1, failed: 0, done: 1, remaining: 2, stopped_by: 'minutes' } as never }), job: 51 })
    expect(await screen.findByText('1 read, 1 made searchable, 0 not; 2 left for the next run.')).toBeTruthy()
  })

  it('builds the search index for the identities ticked', async () => {
    const view = await show()
    fireEvent.click(await screen.findByRole('tab', { name: 'Find by meaning' }))
    await within(table()).findByText('Maria Costa')
    fireEvent.click(within(row('Rui Pereira')).getByRole('checkbox'))
    fireEvent.click(screen.getByRole('button', { name: 'Build the search index' }))
    await waitFor(() => expect(calls(view, 'documents.embed')).toHaveLength(1))
    expect(calls(view, 'documents.embed')[0]![2]).toEqual({ identities: ['Rui Pereira'] })
    expect(calls(view, 'maintenance.groups').some(c => (c[2] as Record<string, unknown>).task === 'embed')).toBe(true)
  })

  it('says when nothing is waiting', async () => {
    await show((api) => { api.generic['maintenance.groups'] = params => groups(String(params.task), []) })
    await screen.findByText('Nothing is waiting for this.')
    expect(screen.queryByRole('table', { name: 'Who needs it' })).toBeNull()
  })

  it('offers nothing that changes anything in a box open read-only', async () => {
    await show((api) => { api.readOnly = true })
    await within(table()).findByText('Maria Costa')
    expect(screen.queryByRole('button', { name: 'Read the scans' })).toBeNull()
    expect((within(row('Maria Costa')).getByRole('checkbox') as HTMLInputElement).disabled).toBe(true)
    fireEvent.click(screen.getByRole('tab', { name: 'Write summaries' }))
    await screen.findByRole('tab', { name: 'Write summaries', selected: true })
    expect(screen.queryByRole('button', { name: 'Try on up to 100 documents' })).toBeNull()
  })

  it('says what was refused', async () => {
    await show((api) => { api.generic['documents.reprocess'] = () => ({ ok: false, error: { code: -32000, message: 'Name at least one identity.', kind: 'invalid_params' } }) })
    await within(table()).findByText('Maria Costa')
    fireEvent.click(within(row('Maria Costa')).getByRole('checkbox'))
    fireEvent.click(screen.getByRole('button', { name: 'Read the scans' }))
    await screen.findByText('Something went wrong: Name at least one identity.')
  })
})

describe('trying a model on summaries before keeping any', () => {
  const choose = async () => {
    fireEvent.click(await screen.findByRole('tab', { name: 'Write summaries' }))
    await within(table()).findByText('Maria Costa')
    fireEvent.click(within(row('Maria Costa')).getByRole('checkbox'))
  }
  const tried = (view: Awaited<ReturnType<typeof show>>, id: number, model: string, provider: string) =>
    view.emit('job.finished', { ...job({ id, kind: 'documents-summaries-try', status: 'done', result: { trial: id, provider, model, done: 2, remaining: 0, stopped_by: 'finished' } as never }), job: id })

  it('says nothing is saved until the summaries are kept, and tries Apple Intelligence first', async () => {
    const view = await show((api) => { api.generic['documents.summaries.trials'] = () => ok({ trials: [] }) })
    await choose()
    expect(screen.getByText(/Nothing is saved to your documents until you keep it/)).toBeTruthy()
    expect((screen.getByLabelText('Model for the trial') as HTMLSelectElement).value).toBe('apple')
    fireEvent.click(screen.getByRole('button', { name: 'Try on up to 100 documents' }))
    await waitFor(() => expect(calls(view, 'documents.summaries.try')).toHaveLength(1))
    expect(calls(view, 'documents.summaries.try')[0]![2]).toEqual({ identities: ['Maria Costa'], provider: 'apple' })
  })

  it('shows the trial row by row, with whether the date and author agree, and keeps the ticked ones', async () => {
    const view = await show((api) => {
      api.generic['documents.summaries.trials'] = (params) => params.trial ? ok({ trials: [trial(53, 'Apple Intelligence', 'apple')], trial: trial(53, 'Apple Intelligence', 'apple'), rows: rowsOf(53) }) : ok({ trials: [trial(53, 'Apple Intelligence', 'apple')] })
      api.generic['documents.summaries.keep'] = () => ok({ kept: 1, trial: 53, model: 'Apple Intelligence', pending: {} })
    })
    await choose()
    fireEvent.click(screen.getByRole('button', { name: 'Try on up to 100 documents' }))
    await waitFor(() => expect(calls(view, 'documents.summaries.try')).toHaveLength(1))
    await tried(view, 53, 'Apple Intelligence', 'apple')
    const panel = await screen.findByRole('region', { name: 'Trial 53' })
    expect(within(panel).getByText('Apple Intelligence (apple), 2 documents. Its date agrees with the name 1 of 2, its author 2 of 2.')).toBeTruthy()
    const water = within(panel).getByText('(2024-03-12) Water bill (Águas do Vale).pdf').closest('tr')!
    expect(within(water).getByText('Summary A by 53')).toBeTruthy()
    expect(within(water).getByText('its date agrees')).toBeTruthy()
    const insurance = within(panel).getByText('(2021-05-10) Insurance (Seguradora).pdf').closest('tr')!
    expect(within(insurance).getByText('its date differs: 2022-05-10')).toBeTruthy()
    const scan = within(panel).getByText('Scan.pdf').closest('tr')!
    expect((within(scan).getByRole('checkbox') as HTMLInputElement).disabled).toBe(true)  // (no summary: nothing to keep)
    expect(within(scan).getByText('it has no text yet: read its scans first (OCR)')).toBeTruthy()
    fireEvent.click(within(insurance).getByRole('checkbox'))  // (untick the one that disagrees)
    fireEvent.click(within(panel).getByRole('button', { name: 'Keep the ticked summaries (1)' }))
    await waitFor(() => expect(calls(view, 'documents.summaries.keep')).toHaveLength(1))
    expect(calls(view, 'documents.summaries.keep')[0]![2]).toEqual({ trial: 53, item_ids: ['a'] })
    expect(await screen.findByText('Kept: 1. Nothing else of a document changed.')).toBeTruthy()
  })

  it('tries the same documents again with the other model, and compares the two side by side', async () => {
    const both = [trial(54, 'stand-in', 'endpoint'), trial(53, 'Apple Intelligence', 'apple')]
    const view = await show((api) => {
      api.generic['documents.summaries.trials'] = (params) => params.trial
        ? ok({ trials: [both.find(t => t.id === params.trial)!], trial: both.find(t => t.id === params.trial)!, rows: rowsOf(Number(params.trial)) })
        : ok({ trials: both })
    })
    fireEvent.click(await screen.findByRole('tab', { name: 'Write summaries' }))
    const panel = await screen.findByRole('region', { name: 'Trial 54' })  // (the newest, shown at once)
    fireEvent.click(within(panel).getByRole('button', { name: 'Try again with Apple Intelligence' }))
    await waitFor(() => expect(calls(view, 'documents.summaries.try')).toHaveLength(1))
    expect(calls(view, 'documents.summaries.try')[0]![2]).toEqual({ item_ids: ['a', 'b', 'c'], provider: 'apple' })
    fireEvent.change(within(panel).getByLabelText('Compare with'), { target: { value: '53' } })
    await within(panel).findByText('Summary A by 53')
    expect(within(panel).getByText('Summary A by 54')).toBeTruthy()
  })
})
