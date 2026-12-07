// Improve PDFs already in Caixa, in a real browser against the real worker: who needs OCR by identity, a run for the
// identities ticked that recounts when it ends, a summary trial that saves nothing until the summaries are kept and then
// adds only the summary, and nothing to start in a box open read-only. It never leaves the Maintenance tab.
import { execFileSync } from 'node:child_process'
import { createServer, type Server } from 'node:http'
import type { AddressInfo } from 'node:net'
import { mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { buildDocumentsBox, canRun, openCaixa, playwright, repository, startCaixa, type Running } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip

/** The synthetic PDF family imported with OCR and the model off at import: its scans wait for OCR and nothing has a summary. */
function buildPlainBox(into: string): string {
  const code = [
    'import sys',
    "sys.path[:0] = ['tests/fixtures', 'tools/chattr/tests']",
    'from pathlib import Path',
    'from pdf_family import build_pdf_family',
    'from caixa import settings',
    'from caixa.box import Box',
    'from caixa.collectors.pdfImport import PdfCollector',
    'base = Path(sys.argv[1])',
    "family = build_pdf_family(base / 'pdfs')",
    "(base / 'pdfs' / 'answers.json').unlink()",
    "box = Box.create(base / 'Box', name='Plain box')",
    "settings.save(box, {'documents.ocr': False, 'documents.enrich': False, 'workers': 2})",
    "PdfCollector().run(box, base / 'pdfs', {'workers': 1}, lambda step: None)",
    'print(box.root)',
  ].join('\n')
  return execFileSync('python', ['-c', code, into], { cwd: repository, encoding: 'utf8' }).trim().split('\n').pop()!
}

/** A model on this computer that answers every request with the same valid reading (so a summary can be tried). */
const READING = { category: 'other', type: 'other', title: 'A document', author: null, date: null, other_dates: [], people: [], organizations: [], tags: [], summary: 'A synthetic summary of the document.', filename_conflicts: [] }

run('improving the PDFs in Caixa, in a browser', () => {
  let running: Running
  let model: Server
  let box: string

  beforeAll(async () => {
    model = createServer((request, response) => {
      request.on('data', () => undefined)
      request.on('end', () => {
        response.writeHead(200, { 'Content-Type': 'application/json' })
        response.end(JSON.stringify({ choices: [{ message: { content: JSON.stringify(READING) } }] }))
      })
    })
    await new Promise<void>(resolve => model.listen(0, '127.0.0.1', resolve))
    running = await startCaixa()
    box = buildPlainBox(running.work)
    expect((await running.rpc('box.open', { path: box })).ok).toBe(true)
    const endpoint = `http://127.0.0.1:${(model.address() as AddressInfo).port}/v1`
    expect((await running.rpc('settings.set', { values: { 'summaries.provider': 'endpoint', 'summaries.endpoint': endpoint, 'summaries.model': 'e2e-model', 'documents.enrich': true } })).ok).toBe(true)
  }, 300_000)
  afterAll(async () => { await running?.stop(); model?.close() })

  const groups = async (task: string) => (await running.rpc('maintenance.groups', { task })).result as { groups: { identity: string; documents: number }[]; totals: { documents: number } }
  const named = async () => JSON.stringify(((await running.rpc('documents.list', {})).result.documents as Record<string, unknown>[]).map(d => [d.item_id, d.title, d.date, d.author, d.file_path, d.type, d.category]))

  it('lists who needs what, reads the scans of the identities ticked, and recounts', async () => {
    const before = await groups('text')
    expect(before.totals.documents).toBeGreaterThanOrEqual(1)
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      await page.getByRole('navigation').getByRole('button', { name: 'Maintenance' }).click()
      await page.getByRole('tab', { name: 'Improve PDFs already in Caixa' }).click()
      await page.getByText(/^\d+ PDFs in Caixa: \d+ have searchable text, 0 have a summary, 0 can be found by meaning\.$/).waitFor()
      const table = page.getByRole('table', { name: 'Who needs it' })
      await table.waitFor()
      await page.getByText(/^Selected: 0 of \d+ identities, 0 documents, /).waitFor()
      // a task says what it gives and what it never changes
      await page.getByText('Name, date, author, tags, folder.').waitFor()
      const ocr = (await running.rpc('maintenance.tools', {})).result.ocr.ready as boolean
      if (!ocr) return  // (no OCR tools here: the run itself is tried where they are)
      const nobody = table.getByRole('row').filter({ hasText: '(no identity)' })
      await nobody.getByRole('checkbox').check()
      const chosen = before.groups.find(g => g.identity === '')!.documents
      await page.getByText(new RegExp(`^Selected: 1 of \\d+ identities, ${chosen} documents, `)).waitFor()
      await page.getByRole('button', { name: 'Read the scans' }).click()
      await page.getByText(/^\d+ read, \d+ made searchable, \d+ not; \d+ left/).waitFor({ timeout: 240_000 })
      await page.getByRole('tab', { name: 'Improve PDFs already in Caixa', selected: true }).waitFor()  // (still here)
      const after = await groups('text')
      expect(after.totals.documents).toBeLessThan(before.totals.documents)  // (the list recounts)
    } finally {
      await browser.close()
    }
  }, 360_000)

  it('tries a model on summaries, saves nothing until they are kept, and then adds only the summaries', async () => {
    const waiting = await groups('summary')
    const who = waiting.groups.find(g => g.identity)!
    expect(who).toBeTruthy()
    const before = await named()
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      await page.getByRole('navigation').getByRole('button', { name: 'Maintenance' }).click()
      await page.getByRole('tab', { name: 'Improve PDFs already in Caixa' }).click()
      await page.getByRole('tab', { name: 'Write summaries' }).click()
      const table = page.getByRole('table', { name: 'Who needs it' })
      await table.getByRole('row').filter({ hasText: who.identity }).getByRole('checkbox').check()
      await page.getByLabel('Model for the trial').selectOption('endpoint')
      await page.getByRole('button', { name: 'Try on up to 100 documents' }).click()
      const trial = page.getByRole('region', { name: /^Trial \d+$/ })
      await trial.waitFor({ timeout: 120_000 })
      await trial.getByText('A synthetic summary of the document.').first().waitFor()
      // a trial saves nothing to the documents
      expect((await groups('summary')).totals.documents).toBe(waiting.totals.documents)
      expect(await named()).toBe(before)
      await trial.getByRole('button', { name: /^Keep the ticked summaries \(\d+\)$/ }).click()
      await page.getByText(/^Kept: \d+\. Nothing else of a document changed\.$/).waitFor()
      // keeping adds the summaries and nothing else
      expect((await groups('summary')).totals.documents).toBe(waiting.totals.documents - who.documents)
      expect(await named()).toBe(before)
    } finally {
      await browser.close()
    }
  }, 240_000)

  it('says what search by meaning gives, and what it never changes', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      await page.getByRole('navigation').getByRole('button', { name: 'Maintenance' }).click()
      await page.getByRole('tab', { name: 'Improve PDFs already in Caixa' }).click()
      await page.getByRole('tab', { name: 'Find by meaning' }).click()
      await page.getByText('Search and Ask find documents by what they are about, not only by the exact words.').waitFor()
      await page.getByText('The documents themselves.').waitFor()
      expect(await page.getByRole('button', { name: 'Build the search index' }).isDisabled()).toBe(true)  // (nobody ticked)
    } finally {
      await browser.close()
    }
  }, 120_000)
})

run('improving the PDFs in Caixa, read-only', () => {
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

  it('shows who needs what and nothing to start', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, reader)
      await page.getByRole('navigation').getByRole('button', { name: 'Maintenance' }).click()
      await page.getByText('This box is open read-only, so nothing can be started here.').waitFor()
      await page.getByRole('tab', { name: 'Improve PDFs already in Caixa' }).click()
      await page.getByRole('table', { name: 'Who needs it' }).waitFor()
      expect(await page.getByRole('button', { name: 'Read the scans' }).count()).toBe(0)
      for (const name of ['Write summaries', 'Find by meaning']) {
        await page.getByRole('tab', { name }).click()
        expect(await page.getByRole('button', { name: /^(Try on up to 100 documents|Build the search index)$/ }).count()).toBe(0)
      }
    } finally {
      await browser.close()
    }
  }, 120_000)
})
