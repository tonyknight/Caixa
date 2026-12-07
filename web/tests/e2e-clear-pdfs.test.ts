// Remove the PDFs, from Settings, in a real browser against the real worker: every PDF goes, the messages stay.
import { existsSync, mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { buildDocumentsBox, buildFixtures, canRun, openCaixa, playwright, startCaixa, type Running } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip

run('removing the PDFs, in a browser', () => {
  let running: Running
  let box: string

  beforeAll(async () => {
    running = await startCaixa()
    box = buildDocumentsBox(running.work)
    expect((await running.rpc('box.open', { path: box })).ok).toBe(true)
    const fixtures = buildFixtures(mkdtempSync(join(tmpdir(), 'caixa-fixtures-')))
    const started = await running.rpc('import.start', { collector: 'whatsapp', source: join(fixtures.whatsapp!, 'WhatsApp Chat - Ana Costa', '_chat.txt') })
    expect(started.ok, JSON.stringify(started)).toBe(true)
    for (let i = 0; i < 600; i++) {
      const job = (await running.rpc('jobs.get', { job: started.result.id })).result
      if (job.status === 'done') break
      await new Promise(resolve => setTimeout(resolve, 200))
    }
  }, 300_000)
  afterAll(async () => { await running?.stop() })

  it('takes every PDF, its page and its tags out, and keeps the conversation', async () => {
    const before = (await running.rpc('box.status')).result.items
    const documents = ((await running.rpc('documents.list', {})).result.documents as unknown[]).length
    expect(documents).toBeGreaterThan(0)
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      await page.getByRole('navigation').getByRole('button', { name: 'Settings' }).click()
      const card = page.getByRole('region', { name: 'Remove the PDFs' })
      await card.getByRole('button', { name: 'Remove the PDFs…' }).click()
      await card.getByRole('alertdialog').getByRole('button', { name: 'Remove the PDFs', exact: true }).click()
      await page.getByTestId('clear-result').getByText(`${documents} documents removed`, { exact: false }).waitFor({ timeout: 60_000 })
    } finally {
      await browser.close()
    }
    expect(((await running.rpc('documents.list', {})).result.documents as unknown[]).length).toBe(0)
    expect((await running.rpc('box.status')).result.items).toBe(before - documents)  // (the messages stay)
    expect(existsSync(join(box, 'Documents'))).toBe(false)
  }, 180_000)
})
