// @vitest-environment jsdom
import { cleanup, fireEvent, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { JobsPage } from '../src/client/pages/JobsPage.tsx'
import { ToastHost } from '../src/client/Toasts.tsx'
import { fail, job, ok } from './fake-api.ts'
import { renderWith } from './render.tsx'

afterEach(cleanup)

const jobs = [
  job({ id: 3, status: 'running', stage: 'importing', message: 'chat.txt', result: null, finished_at: null }),
  job({ id: 2, status: 'failed', error: 'Nothing to import was found in there.', result: null, source: '/exports/empty' }),
  job({ id: 1 }),
]

describe('the jobs page', () => {
  it('says so when nothing has run', async () => {
    await renderWith(<JobsPage selected={undefined} onSelect={() => undefined} />)
    expect(screen.getByText('No imports have been run yet.')).toBeTruthy()
  })

  it('lists the jobs newest first, with collector names, sources, status and the running stage', async () => {
    await renderWith(<JobsPage selected={undefined} onSelect={() => undefined} />, (api) => { api.jobList = jobs })
    const rows = screen.getAllByRole('row').slice(1)
    expect(rows.map(row => within(row).getAllByRole('cell')[0]!.textContent)).toEqual(['3', '2', '1'])
    expect(within(rows[0]!).getByText('Running')).toBeTruthy()
    expect(within(rows[0]!).getByText('Importing — chat.txt')).toBeTruthy()
    expect(within(rows[0]!).getAllByText(/WhatsApp/).length).toBeGreaterThan(0)
    expect(within(rows[1]!).getByText('Failed')).toBeTruthy()
    expect(within(rows[1]!).getByText('/exports/empty')).toBeTruthy()
    expect(within(rows[2]!).getByText('Done')).toBeTruthy()
  })

  it('offers to cancel only the jobs that can still be cancelled', async () => {
    const view = await renderWith(<JobsPage selected={undefined} onSelect={() => undefined} />, (api) => { api.jobList = jobs })
    expect(screen.getAllByRole('button', { name: 'Cancel' })).toHaveLength(1)
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(view.api.calls).toContainEqual(['cancel', 3])
  })

  it('selects a job, shows its log, and says what went wrong', async () => {
    const onSelect = vi.fn()
    const view = await renderWith(<JobsPage selected={2} onSelect={onSelect} />, (api) => { api.jobList = jobs })
    const details = screen.getByRole('region', { name: 'Details of job 2' })
    expect(within(details).getByRole('alert').textContent).toContain('Nothing to import was found in there.')
    expect(within(details).getByText('hello from the collector', { exact: false })).toBeTruthy()
    expect(view.api.calls).toContainEqual(['jobLog', 2])
    fireEvent.click(screen.getAllByRole('button', { name: /Show details/ })[0]!)
    expect(onSelect).toHaveBeenCalledWith(3)
    fireEvent.click(screen.getAllByRole('button', { name: /Show details/ })[1]!)
    expect(onSelect).toHaveBeenLastCalledWith(undefined) // choosing the open one closes it
  })

  it('says how far a time-boxed OCR or reading run got, and what it left for the next one', async () => {
    const boxed = job({ id: 6, kind: 'documents-reprocess', collector: 'pdf', source: 'reprocess', options: { max_documents: 1 }, result: { done: 1, remaining: 2, stopped_by: 'documents' } as never })
    await renderWith(<JobsPage selected={6} onSelect={() => undefined} />, (api) => { api.jobList = [boxed] })
    const details = screen.getByRole('region', { name: 'Details of job 6' })
    expect(within(details).getByText('1 done, 2 left for the next run (stopped by the limit on documents)')).toBeTruthy()
    expect(within(details).queryByText(/new, .* updated/)).toBeNull()  // (not the import's counts)
    cleanup()
    const read = job({ id: 7, kind: 'documents-enrich', collector: 'pdf', source: 'enrich', options: {}, result: { done: 3, remaining: 0, stopped_by: 'finished' } as never })
    await renderWith(<JobsPage selected={7} onSelect={() => undefined} />, (api) => { api.jobList = [read] })
    expect(within(screen.getByRole('region', { name: 'Details of job 7' })).getByText('3 done, none left (finished)')).toBeTruthy()
    cleanup()
    const unable = job({ id: 8, kind: 'documents-enrich', collector: 'pdf', source: 'enrich', options: {}, result: { done: 0, remaining: 3, stopped_by: 'unavailable' } as never })
    await renderWith(<JobsPage selected={8} onSelect={() => undefined} />, (api) => { api.jobList = [unable] })
    expect(within(screen.getByRole('region', { name: 'Details of job 8' })).getByText('0 done, 3 left for the next run (not run: no model could be used)')).toBeTruthy()
  })

  it('says how far an analysis of a library got, as the other time-boxed runs do', async () => {
    const analysed = job({ id: 10, kind: 'library-analyze', collector: 'pdf', source: '/library', options: { max_documents: 5 }, result: { done: 5, remaining: 12, stopped_by: 'documents' } as never })
    await renderWith(<JobsPage selected={10} onSelect={() => undefined} />, (api) => { api.jobList = [analysed] })
    expect(within(screen.getAllByRole('row')[1]!).getByText('Library analysed')).toBeTruthy()
    expect(within(screen.getByRole('region', { name: 'Details of job 10' })).getByText('5 done, 12 left for the next run (stopped by the limit on documents)')).toBeTruthy()
  })

  it('says how many PDFs a rename in place renamed and how many it would not', async () => {
    const renamed = job({ id: 11, kind: 'library-rename', collector: 'pdf', source: 'library', options: {}, result: { renamed: 4, renames: [1, 2, 3, 4], refused: [{ file_id: 9, name: 'x.pdf', why: 'it changed' }] } as never })
    await renderWith(<JobsPage selected={11} onSelect={() => undefined} />, (api) => { api.jobList = [renamed] })
    expect(within(screen.getAllByRole('row')[1]!).getByText('Library renamed')).toBeTruthy()
    expect(within(screen.getByRole('region', { name: 'Details of job 11' })).getByText('4 PDFs renamed, 1 not renamed')).toBeTruthy()
  })

  it('says what looking after a vault of audio brought, and what looking up did', async () => {
    const scan = job({ id: 13, kind: 'audio-scan', collector: null, source: null, options: { vault: 'Songs' }, result: { inserted: 2, updated: 1, unchanged: 0, audio: { added: 2, changed: 1, moved: 0, missing: 3, found: 0 }, warnings: ['1 file could not be read: x.mp3.'] } as never })
    const lookup = job({ id: 14, kind: 'audio-lookup', collector: null, source: null, options: { vault: 'Songs' }, result: { inserted: 0, updated: 0, unchanged: 0, looked_up: { found: 12, nobody: 4, to_check: 2, together: 0, waiting: 0 }, warnings: [] } as never })
    await renderWith(<JobsPage selected={13} onSelect={() => undefined} />, (api) => { api.jobList = [lookup, scan] })
    expect(within(screen.getAllByRole('row')[1]!).getByText('Artists and albums looked up')).toBeTruthy()
    expect(screen.getByText('2 new, 1 changed, 0 moved, 0 found again, 3 no longer there. 1 file could not be read: x.mp3.')).toBeTruthy()
    cleanup()
    await renderWith(<JobsPage selected={14} onSelect={() => undefined} />, (api) => { api.jobList = [lookup, scan] })
    expect(screen.getByText('12 found, 4 not known to the sources. 2 could be several: say who is meant on their page, under To check.')).toBeTruthy()
  })

  it('says the same of a vault of videos', async () => {
    const scan = job({ id: 13, kind: 'video-scan', collector: null, source: null, options: { vault: 'Home Videos' }, result: { inserted: 2, updated: 1, unchanged: 0, video: { added: 2, changed: 1, moved: 0, missing: 3, found: 0 }, warnings: [] } as never })
    const lookup = job({ id: 14, kind: 'video-lookup', collector: null, source: null, options: { vault: 'Music Videos' }, result: { inserted: 0, updated: 0, unchanged: 0, looked_up: { found: 12, nobody: 4, to_check: 0, together: 0, waiting: 0 }, warnings: [] } as never })
    await renderWith(<JobsPage selected={13} onSelect={() => undefined} />, (api) => { api.jobList = [lookup, scan] })
    expect(screen.getAllByText('Videos scanned').length).toBeGreaterThan(0)
    expect(screen.getByText('2 new, 1 changed, 0 moved, 0 found again, 3 no longer there.')).toBeTruthy()
    cleanup()
    await renderWith(<JobsPage selected={14} onSelect={() => undefined} />, (api) => { api.jobList = [lookup, scan] })
    expect(screen.getAllByText('Artists of videos looked up').length).toBeGreaterThan(0)
    expect(screen.getByText('12 found, 4 not known to the sources.')).toBeTruthy()
  })

  it('says how many notes were drawn again, and which are not there', async () => {
    const drawn = job({ id: 15, kind: 'obsidian-draw', collector: null, source: null, options: {}, result: { pages: 1204, warnings: ['1 note is not in the box\u2019s folder any more: My Vault/A.md.'] } as never })
    await renderWith(<JobsPage selected={15} onSelect={() => undefined} />, (api) => { api.jobList = [drawn] })
    expect(screen.getAllByText('Notes drawn again').length).toBeGreaterThan(0)
    expect(screen.getByText('Notes drawn: 1,204. 1 note is not in the box\u2019s folder any more: My Vault/A.md.')).toBeTruthy()
  })

  it('says what is left in a library folder after the organized import', async () => {
    const imported = job({ id: 12, kind: 'import', collector: 'pdf', source: '/library', options: {}, result: { inserted: 2, updated: 0, unchanged: 0, library: { folder: '/library', ready: 0, leftover: 1 } } as never })
    await renderWith(<JobsPage selected={12} onSelect={() => undefined} />, (api) => { api.jobList = [imported] })
    expect(within(screen.getByRole('region', { name: 'Details of job 12' })).getByText('1 PDFs left in the folder, 0 ready')).toBeTruthy()
  })

  it('says what a scan of a folder of PDFs found', async () => {
    const scan = job({ id: 9, kind: 'library-scan', collector: 'pdf', source: '/library', options: {}, result: { seen: 8, ready: 3, leftover: 5, new: 8, changed: 0, gone: 0 } as never })
    await renderWith(<JobsPage selected={9} onSelect={() => undefined} />, (api) => { api.jobList = [scan] })
    const row = screen.getAllByRole('row')[1]!
    expect(within(row).getByText('Library scanned')).toBeTruthy()
    const details = screen.getByRole('region', { name: 'Details of job 9' })
    expect(within(details).getByText('8 PDFs: 3 ready for the organized import, 5 left over (8 new, 0 changed, 0 gone)')).toBeTruthy()
  })

  it('names a mail reading and says how many mails it read', async () => {
    const reading = job({ id: 4, kind: 'mail-read', collector: null, source: '/exports/takeout.zip', options: { account: 'Gmail' }, result: { mails: 60, sources: [] } as never })
    await renderWith(<JobsPage selected={4} onSelect={() => undefined} />, (api) => { api.jobList = [reading] })
    const row = screen.getAllByRole('row')[1]!
    expect(within(row).getByText('Mail read')).toBeTruthy()
    const details = screen.getByRole('region', { name: 'Details of job 4' })
    expect(within(details).getByText('60 mails read')).toBeTruthy()
    expect(within(details).queryByText(/new,/)).toBeNull()
  })

  it('names a mail cleaning and says what it kept and left out', async () => {
    const cleaning = job({ id: 6, kind: 'mail-clean', collector: null, source: '/exports/All mail.mbox', options: { source: 1 }, result: { path: '/exports/(2026-11-20) All mail [Cleaned].mbox', mails: 33, size: 20_000, left_out: 23, left_out_size: 9_000 } as never })
    await renderWith(<JobsPage selected={6} onSelect={() => undefined} />, (api) => { api.jobList = [cleaning] })
    expect(within(screen.getAllByRole('row')[1]!).getByText('Mail cleaned')).toBeTruthy()
    const details = screen.getByRole('region', { name: 'Details of job 6' })
    expect(within(details).getByText('33 mails kept, 23 left out')).toBeTruthy()
  })

  it('names a summarizing of mail and says how many summaries it wrote', async () => {
    const summarizing = job({ id: 7, kind: 'mail-summarize', collector: null, source: null, options: {}, result: { written: 5, left: 1, model: 'qwen2.5', error: null, warnings: [] } as never })
    await renderWith(<JobsPage selected={7} onSelect={() => undefined} />, (api) => { api.jobList = [summarizing] })
    expect(within(screen.getAllByRole('row')[1]!).getByText('Mail summarized')).toBeTruthy()
    const details = screen.getByRole('region', { name: 'Details of job 7' })
    expect(within(details).getByText('5 summaries written, 1 left')).toBeTruthy()
    expect(within(details).queryByText(/new,/)).toBeNull()
  })

  it('says why a mail import wrote no summaries', async () => {
    const imported = job({ id: 8, kind: 'mail-import', collector: 'mail', source: '/exports/x.mbox', options: { source: 4, translate: false, summarize: false }, result: { inserted: 5, updated: 0, unchanged: 0, mails: 5, conversations: 2, summaries: { written: 0, left: 2, model: '', error: null, reason: 'off_for_job' } } as never })
    await renderWith(<JobsPage selected={8} onSelect={() => undefined} />, (api) => { api.jobList = [imported] })
    const details = screen.getByRole('region', { name: 'Details of job 8' })
    expect(within(details).getByText('No summaries: Summarize was off for this import.')).toBeTruthy()
  })

  it('shows the result of a finished job and the options it ran with', async () => {
    await renderWith(<JobsPage selected={1} onSelect={() => undefined} />, (api) => { api.jobList = [job({ id: 1, options: { owner: 'Maria Costa' } })] })
    const details = screen.getByRole('region', { name: 'Details of job 1' })
    expect(within(details).getByText('7 new, 0 changed, 0 unchanged')).toBeTruthy()
    expect(within(details).getByText('owner: Maria Costa')).toBeTruthy()
  })

  it('handles an empty log and a cut one', async () => {
    const empty = await renderWith(<JobsPage selected={1} onSelect={() => undefined} />, (api) => {
      api.jobList = [job()]
      api.logReply = ok({ text: '', size: 0, truncated: false })
    })
    expect(screen.getByText('The log is empty.')).toBeTruthy()
    empty.unmount()
    await renderWith(<JobsPage selected={1} onSelect={() => undefined} />, (api) => {
      api.jobList = [job()]
      api.logReply = ok({ text: 'the last part', size: 999999, truncated: true })
    })
    expect(screen.getByText('Showing the end of the log.')).toBeTruthy()
    expect(screen.getByText('the last part')).toBeTruthy()
  })

  it('reads the log again when a running job moves on', async () => {
    const view = await renderWith(<JobsPage selected={3} onSelect={() => undefined} />, (api) => { api.jobList = jobs })
    const before = view.api.calls.filter(call => call[0] === 'jobLog').length
    await view.emit('job.progress', { job: 3, stage: 'rendering', current: 0, total: null, message: '' })
    expect(view.api.calls.filter(call => call[0] === 'jobLog').length).toBe(before + 1)
  })

  it('does not break when the log cannot be read', async () => {
    await renderWith(<JobsPage selected={1} onSelect={() => undefined} />, (api) => {
      api.jobList = [job()]
      api.jobLog = async () => fail('not_found', 'no log')
    })
    expect(screen.getByText('Reading the log…')).toBeTruthy()
  })
})

describe('the toasts', () => {
  const finished = (id: number, over = {}) => ({ ...job({ id, ...over }), job: id })

  it('announce a finished import with its count', async () => {
    const view = await renderWith(<ToastHost />)
    expect(screen.queryByRole('region')).toBeNull()
    await view.emit('job.finished', finished(5))
    expect(screen.getByRole('region', { name: 'Caixa notices' }).getAttribute('aria-live')).toBe('polite')
    expect(screen.getByText('WhatsApp: 7 new items imported.')).toBeTruthy()
  })

  it('announce a failure with its reason, a cancellation and an interruption', async () => {
    const view = await renderWith(<ToastHost />)
    await view.emit('job.finished', finished(6, { status: 'failed', error: 'Nothing to import', result: null }))
    await view.emit('job.finished', finished(7, { status: 'cancelled', result: null }))
    await view.emit('job.finished', finished(8, { status: 'interrupted', result: null }))
    expect(screen.getByText('WhatsApp import failed: Nothing to import')).toBeTruthy()
    expect(screen.getByText('WhatsApp import cancelled.')).toBeTruthy()
    expect(screen.getByText('WhatsApp import was interrupted.')).toBeTruthy()
  })

  it('go away when dismissed', async () => {
    const view = await renderWith(<ToastHost />)
    await view.emit('job.finished', finished(5))
    await view.emit('job.finished', finished(6))
    expect(screen.getAllByRole('button', { name: 'Dismiss' })).toHaveLength(2)
    fireEvent.click(screen.getAllByRole('button', { name: 'Dismiss' })[0]!)
    expect(screen.getAllByRole('button', { name: 'Dismiss' })).toHaveLength(1)
    fireEvent.click(screen.getByRole('button', { name: 'Dismiss' }))
    expect(screen.queryByRole('region')).toBeNull()
  })

  it('announce failed page updates in their own words, not as an import', async () => {
    const view = await renderWith(<ToastHost />)
    await view.emit('job.finished', finished(9, { kind: 'refresh', collector: null, status: 'failed', error: 'disk full', result: null }))
    expect(screen.getByText('Updating the pages failed: disk full')).toBeTruthy()
  })

  it('announce failed mail work in its own words', async () => {
    const view = await renderWith(<ToastHost />)
    await view.emit('job.finished', finished(10, { kind: 'mail-read', collector: null, status: 'failed', error: 'not an mbox', result: null }))
    expect(screen.getByText('Reading the mbox failed: not an mbox')).toBeTruthy()
    await view.emit('job.finished', finished(11, { kind: 'mail-clean', collector: null, status: 'failed', error: 'no room', result: null }))
    expect(screen.getByText('Writing the cleaned mbox failed: no room')).toBeTruthy()
    await view.emit('job.finished', finished(12, { kind: 'mail-import', collector: 'mail', status: 'failed', error: 'gone', result: null }))
    expect(screen.getByText('Importing the mail failed: gone')).toBeTruthy()
    await view.emit('job.finished', finished(13, { kind: 'mail-reduce', collector: null, status: 'failed', error: 'no room', result: null }))
    expect(screen.getByText('Writing the reduced mbox failed: no room')).toBeTruthy()
    await view.emit('job.finished', finished(14, { kind: 'mail-summarize', collector: null, status: 'failed', error: 'refused', result: null }))
    expect(screen.getByText('Summarizing the mail failed: refused')).toBeTruthy()
  })

  it('announce failed work on the audio in its own words, and nothing when it was stopped', async () => {
    const view = await renderWith(<ToastHost />)
    await view.emit('job.finished', finished(15, { kind: 'audio-lookup', collector: null, status: 'cancelled', result: null }))
    expect(screen.queryByRole('region')).toBeNull()
    await view.emit('job.finished', finished(16, { kind: 'audio-lookup', collector: null, status: 'failed', error: 'Nobody could be looked up.', result: null }))
    expect(screen.getByText('Looking up artists and albums: Nobody could be looked up.')).toBeTruthy()
    await view.emit('job.finished', finished(17, { kind: 'audio-rebuild', collector: null, status: 'failed', error: 'disk full', result: null }))
    expect(screen.getByText('Looking after the audio failed: disk full')).toBeTruthy()
  })

  it('announce that the notes could not be drawn, and nothing when it was stopped', async () => {
    const view = await renderWith(<ToastHost />)
    await view.emit('job.finished', finished(15, { kind: 'obsidian-draw', collector: null, status: 'cancelled', result: null }))
    expect(screen.queryByRole('region')).toBeNull()
    await view.emit('job.finished', finished(16, { kind: 'obsidian-draw', collector: null, status: 'failed', error: 'disk full', result: null }))
    expect(screen.getByText('Drawing the notes failed: disk full')).toBeTruthy()
  })

  it('announce failed work on the videos in its own words, and nothing when it was stopped', async () => {
    const view = await renderWith(<ToastHost />)
    await view.emit('job.finished', finished(15, { kind: 'video-lookup', collector: null, status: 'cancelled', result: null }))
    expect(screen.queryByRole('region')).toBeNull()
    await view.emit('job.finished', finished(16, { kind: 'video-lookup', collector: null, status: 'failed', error: 'Nobody could be looked up.', result: null }))
    expect(screen.getByText('Looking up artists: Nobody could be looked up.')).toBeTruthy()
    await view.emit('job.finished', finished(17, { kind: 'video-scan', collector: null, status: 'failed', error: 'disk full', result: null }))
    expect(screen.getByText('Looking after the videos failed: disk full')).toBeTruthy()
  })

  it('announce failed work on the photos in its own words, and nothing when it was stopped', async () => {
    const view = await renderWith(<ToastHost />)
    for (const [number, status] of ['cancelled', 'interrupted'].entries()) {
      await view.emit('job.finished', finished(18 + number, { kind: 'photos-maps', collector: null, status, result: null }))
    }
    expect(screen.queryByRole('region')).toBeNull()
    for (const [number, kind] of ['photos-scan', 'photos-rebuild', 'photos-maps'].entries()) {
      await view.emit('job.finished', finished(20 + number, { kind, collector: null, status: 'failed', error: `no ${kind}`, result: null }))
      expect(screen.getByText(`Looking after the photos failed: no ${kind}`)).toBeTruthy()
    }
    expect(screen.queryByText(/Updating the pages failed/)).toBeNull()
  })

  it('says what moving the videos out of the photos came to', async () => {
    const result = { inserted: 0, updated: 0, unchanged: 0, pages: 0, unresolved: [], warnings: ['1 video is still in the photo library.'], moved_videos: { vault: 'Home Videos', videos: 41, playlists: 3, left: 1 } }
    await renderWith(<JobsPage selected={6} onSelect={() => undefined} />, (api) => { api.jobList = [job({ id: 6, kind: 'photos-videos', collector: null, source: null, result: result as never })] })
    expect(screen.getByText('41 videos are in Home Videos now. Playlists made from albums: 3. 1 video is still in the photo library.')).toBeTruthy()
    expect(screen.getAllByText('Videos moved out of the photos').length).toBeGreaterThan(0)
  })

  it('speak Chinese when asked', async () => {
    const view = await renderWith(<ToastHost />, () => undefined, 'zh')
    await view.emit('job.finished', finished(5))
    expect(screen.getByText('WhatsApp：已导入 7 条新内容。')).toBeTruthy()
  })
})

describe('undoing the last import, and running one again', () => {
  const page = (setup: (api: any) => void) => renderWith(<JobsPage selected={undefined} onSelect={() => undefined} />, setup)
  const last = (api: any) => {
    api.jobList = [job({ id: 4 }), job({ id: 3, result: { inserted: 7, updated: 0, unchanged: 0, pages: 2, unresolved: [], warnings: [], undone: true } })]
    api.undoReply = ok({ job: 4, collector: 'whatsapp', source: '/exports/chat.txt', taken: '2024-05-01T10:00:00+00:00', people_changes: 0, reason: null })
  }

  it('says which import is the last and asks twice before undoing it', async () => {
    const view = await page(last)
    const card = screen.getByRole('region', { name: 'Undo the last import' })
    expect(within(card).getByText('The last import was #4: WhatsApp, from /exports/chat.txt.')).toBeTruthy()
    fireEvent.click(within(card).getByRole('button', { name: 'Undo this import' }))
    expect(view.api.calls.some(call => call[0] === 'undo')).toBe(false) // nothing yet
    fireEvent.click(within(card).getByRole('button', { name: 'No, keep it' }))
    fireEvent.click(within(card).getByRole('button', { name: 'Undo this import' }))
    fireEvent.click(within(card).getByRole('button', { name: 'Yes, undo it' }))
    await view.flush()
    expect(view.api.calls.filter(call => call[0] === 'undo')).toHaveLength(1)
    expect(within(card).getByRole('status').textContent).toContain('Undoing')
  })

  it('warns when naming people would be undone too', async () => {
    await page((api) => { last(api); api.undoReply = ok({ job: 4, collector: 'whatsapp', source: '/x', people_changes: 2, reason: null }) })
    expect(screen.getByText('This also undoes 2 change(s) made to people since that import.')).toBeTruthy()
  })

  it('says what undoing an import of notes puts back', async () => {
    await page((api) => { last(api); api.undoReply = ok({ job: 4, collector: 'obsidian', source: '/notes', people_changes: 0, since: [], reason: null }) })
    expect(screen.getByText(/puts the notes of that vault back as they were/)).toBeTruthy()
  })

  it('says what undoing an import of videos deletes', async () => {
    await page((api) => { last(api); api.undoReply = ok({ job: 4, collector: 'video', source: '/films', people_changes: 0, since: [], reason: null }) })
    expect(screen.getByText(/DELETES from the box the videos this import brought/)).toBeTruthy()
  })

  it('says what undoing an import of audio deletes, and what someone did in it since', async () => {
    const did = 'Someone listened in Music since this import. That goes with it.'
    await page((api) => { last(api); api.undoReply = ok({ job: 4, collector: 'audio', source: '/songs', people_changes: 0, since: [did], reason: null }) })
    const card = screen.getByRole('region', { name: 'Undo the last import' })
    expect(card.textContent).toContain('DELETES from the box the audio this import brought')
    expect(card.textContent).toContain(did)
    expect(card.textContent).not.toContain('export')
  })

  it('says what undoing an import of photos deletes', async () => {
    await page((api) => { last(api); api.undoReply = ok({ job: 4, collector: 'photos', source: '/photos', people_changes: 0, reason: null }) })
    const card = screen.getByRole('region', { name: 'Undo the last import' })
    expect(card.textContent).toContain('DELETES from the box the photos and videos this import brought')
    expect(card.textContent).toContain('the box has the only copies')
    expect(card.textContent).not.toContain('export')
  })

  it('says so when the last import cannot be undone, and why', async () => {
    await page((api) => { last(api); api.undoReply = ok({ job: null, blocked: 4, reason: 'This import deleted 12 original files once they were in the box.' }) })
    const card = screen.getByRole('region', { name: 'Undo the last import' })
    expect(card.textContent).toContain('The last import, #4, cannot be undone.')
    expect(card.textContent).toContain('deleted 12 original files')
    expect(within(card).queryByRole('button')).toBeNull()
  })

  it('offers nothing when there is nothing to undo, or the box is read-only', async () => {
    await page((api) => { api.jobList = [job({ id: 4 })] })
    expect(screen.queryByRole('region', { name: 'Undo the last import' })).toBeNull()
    cleanup()
    await page((api) => { last(api); api.readOnly = true })
    expect(screen.queryByRole('region', { name: 'Undo the last import' })).toBeNull()
    expect(screen.queryByRole('button', { name: /Run again/ })).toBeNull()
  })

  it('cannot be started while an import is running', async () => {
    await page((api) => { last(api); api.jobList = [job({ id: 5, status: 'running', stage: 'importing', result: null }), ...api.jobList] })
    expect((screen.getByRole('button', { name: 'Undo this import' }) as HTMLButtonElement).disabled).toBe(true)
  })

  it.each(['audio-lookup', 'video-lookup'])('can be started while artists are looked up: %s', async (kind) => {
    await page((api) => { last(api); api.jobList = [job({ id: 5, kind, collector: null, status: 'running', stage: 'looking-up', result: null, options: { vault: 'Songs' } }), ...api.jobList] })
    expect((screen.getByRole('button', { name: 'Undo this import' }) as HTMLButtonElement).disabled).toBe(false)
  })

  it('says why when the worker refuses', async () => {
    const view = await page((api) => { last(api); api.undoResult = fail('busy', 'Wait for the import that is running to finish, then undo.') })
    fireEvent.click(screen.getByRole('button', { name: 'Undo this import' }))
    fireEvent.click(screen.getByRole('button', { name: 'Yes, undo it' }))
    await view.flush()
    expect(screen.getByRole('status').textContent).toBe('It could not be undone: Wait for the import that is running to finish, then undo.')
  })

  it('marks an import that was undone, and runs any import again', async () => {
    const view = await page(last)
    const rows = screen.getAllByRole('row')
    expect(within(rows[2]!).getByText('Undone')).toBeTruthy()
    expect(within(rows[1]!).queryByText('Undone')).toBeNull()
    fireEvent.click(within(rows[2]!).getByRole('button', { name: /Run again/ }))
    await view.flush()
    expect(view.api.calls).toContainEqual(['again', 3])
  })

  it('calls an undo an undo in the list', async () => {
    await page((api) => { api.jobList = [job({ id: 8, kind: 'undo', collector: 'whatsapp' })] })
    expect(within(screen.getAllByRole('row')[1]!).getByText('Undo')).toBeTruthy()
    expect(screen.queryByRole('button', { name: /Run again/ })).toBeNull()
  })
})
