// The Maintenance tab, in a real browser against the real worker: what is waiting for OCR and for a model, a run
// stopped after one document, the readiness for Phase 2, and nothing to start in a box open read-only.
import { mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { buildDocumentsBox, canRun, openCaixa, playwright, startCaixa, type Running } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip

run('the Maintenance tab, in a browser', () => {
  let running: Running
  let box: string

  beforeAll(async () => {
    running = await startCaixa()
    box = buildDocumentsBox(running.work)  // (OCR off at import: its scans wait for OCR)
    expect((await running.rpc('box.open', { path: box })).ok).toBe(true)
  }, 300_000)
  afterAll(async () => { await running?.stop() })

  it('shows what waits, readiness and tools, narrows by a filter, and runs one document of OCR', async () => {
    const documents = ((await running.rpc('documents.list', {})).result.documents as unknown[]).length
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      await page.getByRole('navigation').getByRole('button', { name: 'Maintenance' }).click()
      const text = page.getByRole('region', { name: 'Text: read scanned pages (OCR)' })
      await text.getByText(/^\d+ documents, \d+ pages, /).waitFor()
      const waiting = Number((await text.getByText(/^\d+ documents, \d+ pages, /).textContent())!.match(/^(\d+)/)![1])
      expect(waiting).toBeGreaterThanOrEqual(1)
      await page.getByRole('region', { name: 'Ready for Phase 2' }).getByText(new RegExp(`of ${documents} documents have text`)).waitFor()
      await page.getByRole('region', { name: 'Tools' }).getByText(/OCR is (ready|not ready)/).waitFor()
      await page.getByRole('region', { name: 'What reading organized documents was worth' }).getByText('No organized document has been read yet.').waitFor()
      // a filter that names nobody leaves nothing waiting
      await page.getByLabel('Identity').fill('Nobody At All')
      await page.getByRole('button', { name: 'Show' }).click()
      await text.getByText('Nothing is waiting.').waitFor()
      await page.getByLabel('Identity').fill('')
      await page.getByRole('button', { name: 'Show' }).click()
      await text.getByRole('button', { name: 'Read text' }).waitFor()
      // one document of OCR, then the job
      await text.getByLabel('or after (documents)').fill('1')
      await text.getByRole('button', { name: 'Read text' }).click()
      await page.getByRole('heading', { name: /Details of job/ }).waitFor({ timeout: 15_000 }).catch(() => undefined)
      const end = Date.now() + 120_000
      let result: any
      while (Date.now() < end) {
        const jobs = (await running.rpc('jobs.list', {})).result as { kind: string; status: string; result: any }[]
        const found = jobs.find(j => j.kind === 'documents-reprocess')
        if (found && ['done', 'failed'].includes(found.status)) { expect(found.status).toBe('done'); result = found.result; break }
        await new Promise(resolve => setTimeout(resolve, 300))
      }
      expect(result.done).toBe(1)
      expect(result.remaining).toBe(waiting - 1)
      expect(result.stopped_by).toBe(waiting > 1 ? 'documents' : 'finished')
    } finally {
      await browser.close()
    }
  }, 240_000)
})

run('the Maintenance tab, read-only', () => {
  let reader: Running
  const work = mkdtempSync(join(tmpdir(), 'caixa-maintenance-readonly-'))
  beforeAll(async () => {
    const maker = await startCaixa({ work })
    let box = ''
    try {
      box = buildDocumentsBox(maker.work)
      expect((await maker.rpc('box.open', { path: box })).ok).toBe(true)
    } finally { await maker.stop() }
    reader = await startCaixa({ work, args: ['--read-only', '--box', box] })
  }, 300_000)
  afterAll(async () => { await reader?.stop() })

  it('shows the numbers and nothing to start', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, reader)
      await page.getByRole('navigation').getByRole('button', { name: 'Maintenance' }).click()
      await page.getByText('This box is open read-only, so nothing can be started here.').waitFor()
      await page.getByRole('region', { name: 'Text: read scanned pages (OCR)' }).getByText(/documents, \d+ pages/).waitFor()
      expect(await page.getByRole('button', { name: 'Read text' }).count()).toBe(0)
      expect(await page.getByRole('button', { name: 'Embed for search by meaning' }).count()).toBe(0)
    } finally {
      await browser.close()
    }
  }, 120_000)
})
