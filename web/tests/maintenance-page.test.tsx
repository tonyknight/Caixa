// @vitest-environment jsdom
import { cleanup, fireEvent, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { MaintenancePage } from '../src/client/pages/MaintenancePage.tsx'
import { ok } from './fake-api.ts'
import { renderWith } from './render.tsx'

afterEach(cleanup)

async function show(setup: (api: import('./fake-api.ts').FakeApi) => void = () => undefined) {
  const onShowJob = vi.fn()
  const view = await renderWith(<MaintenancePage onShowJob={onShowJob} />, (api) => {
    api.generic['maintenance.tools'] = () => ok({ ocr: { ready: true, versions: {}, languages: [], missing: [], advice: '' }, model: { available: false, message: 'none' } })
    api.generic['library.status'] = () => ok({ folders: [], folder: null, counts: { ready: 0, leftover: 0, reasons: {} }, files: [] })
    api.generic['library.proposals'] = () => ok({ folder: null, counts: { proposed: 0, accepted: 0, edited: 0, skipped: 0, waiting: 0, groups: { ready: 0, partial: 0, none: 0 } }, proposals: [] })
    api.generic['maintenance.groups'] = params => ok({ task: params.task, groups: [], workers: 4, basis: {}, totals: { documents: 0, pages: 0, seconds: 0, seconds_with_workers: 0 }, readiness: { documents: 10, with_text: 8, with_summary: 2, with_embeddings: 0 } })
    api.generic['documents.summaries.trials'] = () => ok({ trials: [] })
    setup(api)
  })
  return { ...view, onShowJob }
}

describe('the maintenance page', () => {
  it('has two jobs, the leftovers first, and says that documents already in Caixa keep their names', async () => {
    await show()
    expect(screen.getByText(/Documents already in Caixa keep their names, dates, authors, tags and folders/)).toBeTruthy()
    const tabs = screen.getByRole('tablist', { name: 'Maintenance' })
    expect(within(tabs).getAllByRole('tab').map(tab => tab.textContent)).toEqual(['Name leftover PDFs', 'Improve PDFs already in Caixa'])
    expect(within(tabs).getByRole('tab', { name: 'Name leftover PDFs', selected: true })).toBeTruthy()
    expect(screen.getByRole('region', { name: '1. Folder' })).toBeTruthy()
    expect((await screen.findByText(/PDFs in Caixa:/)).closest('[hidden]')).not.toBeNull()  // (the other section is there, out of sight)
  })

  it('shows the other job, and keeps what was typed in the first when it comes back', async () => {
    await show()
    fireEvent.change(await screen.findByLabelText('Folder of PDFs to name'), { target: { value: '/my/leftovers' } })
    fireEvent.click(screen.getByRole('tab', { name: 'Improve PDFs already in Caixa' }))
    expect(await screen.findByText('10 PDFs in Caixa: 8 have searchable text, 2 have a summary, 0 can be found by meaning.')).toBeTruthy()
    expect(screen.queryByRole('region', { name: '1. Folder' })).toBeNull()
    fireEvent.click(screen.getByRole('tab', { name: 'Name leftover PDFs' }))
    expect((screen.getByLabelText('Folder of PDFs to name') as HTMLInputElement).value).toBe('/my/leftovers')
  })

  it('says a box open read-only starts nothing', async () => {
    await show((api) => { api.readOnly = true })
    expect(screen.getByText('This box is open read-only, so nothing can be started here.')).toBeTruthy()
  })
})
