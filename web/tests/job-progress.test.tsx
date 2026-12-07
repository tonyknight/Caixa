// @vitest-environment jsdom
import { cleanup, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { JobProgress } from '../src/client/pages/JobProgress.tsx'
import { job } from './fake-api.ts'
import { renderWith } from './render.tsx'

afterEach(cleanup)

const running = (over = {}) => job({ id: 7, kind: 'library-look', status: 'running', stage: 'analyzing', current: 37, total: 201, message: 'Receipt.pdf', result: null, ...over })

describe('the progress line', () => {
  it('shows nothing when no job was started', async () => {
    await renderWith(<JobProgress jobId={undefined} onDone={() => undefined} onShowJob={() => undefined} />)
    expect(screen.queryByRole('status')).toBeNull()
  })

  it('says where a running job is, and offers to cancel it or to see it in Jobs', async () => {
    const onShowJob = vi.fn()
    const view = await renderWith(<JobProgress jobId={7} onDone={() => undefined} onShowJob={onShowJob} />, (api) => { api.jobList = [running()] })
    const line = screen.getByRole('status', { name: 'Progress' })
    expect(within(line).getByText('Receipt.pdf')).toBeTruthy()
    expect(within(line).getByText('37 of 201')).toBeTruthy()
    expect(within(line).getByRole('progressbar').getAttribute('aria-valuenow')).toBe('37')
    fireEvent.click(within(line).getByRole('button', { name: 'Details in Jobs' }))
    expect(onShowJob).toHaveBeenCalledWith(7)
    fireEvent.click(within(line).getByRole('button', { name: 'Cancel' }))
    await waitFor(() => expect(view.api.calls.filter(c => c[0] === 'cancel')).toHaveLength(1))
  })

  it('follows the progress the worker announces', async () => {
    const view = await renderWith(<JobProgress jobId={7} onDone={() => undefined} onShowJob={() => undefined} />, (api) => { api.jobList = [running()] })
    await view.emit('job.progress', { job: 7, stage: 'analyzing', current: 150, total: 201, message: 'Lease.pdf' })
    const line = screen.getByRole('status', { name: 'Progress' })
    expect(within(line).getByText('150 of 201')).toBeTruthy()
    expect(within(line).getByText('Lease.pdf')).toBeTruthy()
  })

  it('says a job is waiting to start, with no count to show', async () => {
    await renderWith(<JobProgress jobId={7} onDone={() => undefined} onShowJob={() => undefined} />, (api) => { api.jobList = [running({ status: 'queued', stage: null, current: 0, total: null, message: '' })] })
    expect(within(screen.getByRole('status', { name: 'Progress' })).getByText('Waiting to start…')).toBeTruthy()
  })

  it('finds a job the store has not heard of yet', async () => {
    const view = await renderWith(<JobProgress jobId={7} onDone={() => undefined} onShowJob={() => undefined} />)
    view.api.jobList = [running()]
    await view.emit('job.progress', { job: 7, stage: 'analyzing', current: 1, total: 2, message: 'x.pdf' })
    await within(screen.getByRole('status', { name: 'Progress' })).findByText('37 of 201')  // (as the worker lists it)
  })

  it('tells its section once when the job ends, so it can read again', async () => {
    const onDone = vi.fn()
    const view = await renderWith(<JobProgress jobId={7} onDone={onDone} onShowJob={() => undefined} />, (api) => { api.jobList = [running()] })
    expect(onDone).not.toHaveBeenCalled()
    await view.emit('job.finished', { ...running({ status: 'done', result: { analyzed: 3 } as never }), job: 7 })
    await waitFor(() => expect(onDone).toHaveBeenCalledTimes(1))
    expect(onDone.mock.calls[0]![0].status).toBe('done')
    expect(screen.queryByRole('button', { name: 'Cancel' })).toBeNull()
    await view.emit('job.finished', { ...running({ status: 'done' }), job: 7 })
    expect(onDone).toHaveBeenCalledTimes(1)
  })

  it('says why a job stopped', async () => {
    const onDone = vi.fn()
    const view = await renderWith(<JobProgress jobId={7} onDone={onDone} onShowJob={() => undefined} />, (api) => { api.jobList = [running()] })
    await view.emit('job.finished', { ...running({ status: 'failed', error: 'No model could be used' }), job: 7 })
    expect((await screen.findByRole('alert')).textContent).toContain('No model could be used')
    expect(onDone).toHaveBeenCalledTimes(1)
  })

  it('has the box read again when a hand-off ends, as it is after an import, so what changed is shown', async () => {
    const view = await renderWith(<JobProgress jobId={7} onDone={() => undefined} onShowJob={() => undefined} />, (api) => { api.jobList = [running({ kind: 'library-handoff' })] })
    const before = view.api.calls.filter(c => c[0] === 'boxStatus').length
    await view.emit('job.finished', { ...running({ kind: 'library-handoff', status: 'done', result: { inserted: 2 } as never }), job: 7 })
    await waitFor(() => expect(view.api.calls.filter(c => c[0] === 'boxStatus').length).toBeGreaterThan(before))
    const other = view.api.calls.filter(c => c[0] === 'boxStatus').length
    await view.emit('job.finished', { ...running({ kind: 'library-look', status: 'done', result: { analyzed: 1 } as never }), job: 8 })
    expect(view.api.calls.filter(c => c[0] === 'boxStatus').length).toBe(other)  // (a look changes nothing in the box)
  })
})
