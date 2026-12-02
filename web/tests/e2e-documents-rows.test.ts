// The PDF page as the documents view, in a real browser (InterfaceUpdates ticket 20261202-04, R18):
// every document is a row, narrowed by the category of its identity, year, tags and words; the buttons
// count what a click shows; a row opens the PDF over the page.
import { mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { buildDocumentsBox, canRun, openCaixa, playwright, startCaixa, type Running } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip

run('The documents view as rows, from disk', () => {
  let box: string
  beforeAll(() => { box = buildDocumentsBox(mkdtempSync(join(tmpdir(), 'caixa-documents-rows-'))) }, 300_000)

  it('shows every document as a row, and the buttons count the rows a click shows', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await browser.newPage()
      const errors: string[] = []
      page.on('pageerror', (e: Error) => errors.push(String(e)))
      await page.goto(pathToFileURL(join(box, 'Documents', 'PDF', 'PDF.html')).href)
      await page.locator('.drow').first().waitFor()
      expect(await page.locator('.authors, .tile').count()).toBe(0)  // no author tiles
      const total = Number((await page.locator('.docs .headline').textContent())!.match(/([\d,]+) document/)![1].replace(/,/g, ''))
      expect(await page.locator('.drow').count()).toBe(total)
      const count = async (name: RegExp) => Number((await page.getByRole('button', { name }).locator('.cnt').textContent())!.replace(/\D/g, ''))
      expect(await count(/^All/)).toBe(total)
      // none of this box's authors is an identity yet: every document is Unrecognized
      expect(await count(/^Unrecognized/)).toBe(total)
      expect(await count(/^Business/)).toBe(0)
      await page.getByRole('button', { name: /^Business/ }).click()
      expect(await page.locator('.drow').count()).toBe(0)
      expect(await page.locator('.docs .none').isVisible()).toBe(true)
      await page.getByRole('button', { name: /^Unrecognized/ }).click()
      expect(await page.locator('.drow').count()).toBe(total)
      // the words (accents and case aside) narrow the rows, and each button's count follows them
      await page.getByRole('button', { name: /^All/ }).first().click()
      await page.getByLabel('Find documents by their words').fill('atlantico checking')
      const narrowed = await page.locator('.drow').count()
      expect(narrowed).toBeGreaterThan(0)
      expect(narrowed).toBeLessThan(total)
      expect(await count(/^All/)).toBe(narrowed)
      expect(await count(/^Unrecognized/)).toBe(narrowed)
      await page.getByLabel('Find documents by their words').fill('')
      // a year, then every year
      await page.locator('.strip .yr', { hasText: '2024' }).click()
      const inYear = await page.locator('.drow').count()
      expect(inYear).toBeGreaterThan(0)
      expect(await count(/^All/)).toBe(inYear)
      expect(await page.locator('.heatyears span:not([hidden])').count()).toBe(1)
      await page.getByRole('button', { name: 'All years' }).click()
      expect(await page.locator('.drow').count()).toBe(total)
      // the tags, Or by default
      if (await page.locator('.tags-button').count()) {
        await page.locator('.tags-button').click()
        expect(await page.locator('.mode-switch').getAttribute('aria-checked')).toBe('false')
        await page.locator('.tag-choice').first().click()
        const tagged = await page.locator('.drow').count()
        expect(tagged).toBeGreaterThan(0)
        expect(await count(/^All/)).toBe(tagged)
      }
      expect(errors).toEqual([])
    } finally {
      await browser.close()
    }
  }, 120_000)

  it('opens a row\'s PDF over the page', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await browser.newPage()
      await page.goto(pathToFileURL(join(box, 'Documents', 'PDF', 'PDF.html')).href)
      await page.locator('.drow a.open-document').first().click()
      await page.getByRole('dialog', { name: 'Document' }).waitFor()
      expect(await page.locator('.document-overlay iframe').getAttribute('src')).toMatch(/\.pdf/)
      await page.keyboard.press('Escape')
      await page.locator('.document-overlay.open').waitFor({ state: 'detached' })
    } finally {
      await browser.close()
    }
  }, 120_000)
})

run('The documents view as rows, served', () => {
  let running: Running
  let box: string
  beforeAll(async () => {
    running = await startCaixa()
    box = buildDocumentsBox(running.work)
    expect((await running.rpc('box.open', { path: box })).ok).toBe(true)
  }, 300_000)
  afterAll(async () => { await running?.stop() })

  it('reads the rows from the pieces beside the page, and corrects a document from its row', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      await page.goto(`${running.base}/box/Documents/PDF/PDF.html`)
      await page.locator('.drow').first().waitFor()
      const first = page.locator('.drow').first()
      await first.hover()
      await first.getByRole('button', { name: /^Correct/ }).click()
      const dialog = page.locator('dialog.correct-dialog')
      await dialog.waitFor()
      // what is known when it opens: its own values, then what could be chosen
      await expect.poll(async () => await dialog.locator('input[name="title"]').inputValue()).not.toBe('')
      await dialog.locator('input[name="title"]').fill('Corrected From A Row')
      await dialog.getByRole('button', { name: 'Apply' }).click()
      await dialog.locator('.said', { hasText: 'Filed as' }).waitFor({ timeout: 30_000 })
      const titles = ((await running.rpc('documents.list', {})).result.documents as { title: string }[]).map(d => d.title)
      expect(titles).toContain('Corrected From A Row')
    } finally {
      await browser.close()
    }
  }, 120_000)
})

run('The documents view as rows, read-only', () => {
  let reader: Running
  const work = mkdtempSync(join(tmpdir(), 'caixa-documents-readonly-'))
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

  it('shows no Correct button', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, reader)
      await page.goto(`${reader.base}/box/Documents/PDF/PDF.html`)
      await page.locator('.drow').first().waitFor()
      await page.locator('.drow').first().hover()
      expect(await page.locator('.drow button.correct:visible').count()).toBe(0)
      expect(await page.locator('ol.drows.can-correct').count()).toBe(0)
    } finally {
      await browser.close()
    }
  }, 120_000)
})
