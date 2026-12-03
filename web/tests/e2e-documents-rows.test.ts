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
      const page = await browser.newPage({ viewport: { width: 1280, height: 1600 } })  // (tall: every row of this small box is near the screen)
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

  it('finds a document by its author or its title, and offers no selection from disk', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await browser.newPage({ viewport: { width: 1280, height: 1600 } })
      await page.goto(pathToFileURL(join(box, 'Documents', 'PDF', 'PDF.html')).href)
      await page.locator('.drow').first().waitFor()
      const total = await page.locator('.drow').count()
      const search = page.getByRole('searchbox', { name: 'Find by author or title' })
      const field = page.getByRole('combobox', { name: 'Search by' })
      expect(await field.locator('option').allTextContents()).toEqual(['Author', 'Title'])
      await search.fill('atlantico')  // accents and case aside
      const byAuthor = await page.locator('.drow').count()
      expect(byAuthor).toBeGreaterThan(0)
      expect(byAuthor).toBeLessThan(total)
      expect(await page.locator('.drow').evaluateAll((rows: HTMLElement[]) => [...new Set(rows.map(r => r.getAttribute('data-identity')))])).toEqual(['Banco Atlântico'])
      // by title the same words find the documents whose title has them, not their author
      await field.selectOption('title')
      const byTitle = await page.locator('.drow').count()
      expect(byTitle).toBeLessThanOrEqual(byAuthor)
      await field.selectOption('author')
      // the buttons count what the search leaves
      expect(Number((await page.getByRole('button', { name: /^All/ }).first().locator('.cnt').textContent())!.replace(/\D/g, ''))).toBe(byAuthor)
      await search.fill('')
      expect(await page.locator('.drow').count()).toBe(total)
      // reading only: no checkboxes, no select all
      expect(await page.locator('input.pick:visible').count()).toBe(0)
      expect(await page.locator('.selbar').isHidden()).toBe(true)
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

  it('corrects a document from its row, and offers what is known', async () => {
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
      await page.locator('.page-note.on', { hasText: 'Update the pages' }).waitFor({ timeout: 30_000 })
      await dialog.waitFor({ state: 'hidden' })
      const titles = ((await running.rpc('documents.list', {})).result.documents as { title: string }[]).map(d => d.title)
      expect(titles).toContain('Corrected From A Row')
    } finally {
      await browser.close()
    }
  }, 120_000)
  it('Author offers the identities already made, and a name that is none makes one', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      await page.goto(`${running.base}/box/Documents/PDF/PDF.html`)
      await page.locator('.drow').first().waitFor()
      const names = async () => ((await running.rpc('people.list', {})).result.people as { name: string }[]).map(p => p.name)
      // the selection squares: larger, a dark line round a paler inside
      const square = await page.locator('.drow input.pick').first().evaluate((e: HTMLElement) => {
        const c = getComputedStyle(e)
        return { w: c.width, border: c.borderTopColor, bg: c.backgroundColor }
      })
      expect(parseFloat(square.w)).toBeGreaterThan(18)  // (larger than the browser's own)
      expect({ border: square.border, bg: square.bg }).toEqual({ border: 'rgb(59, 66, 83)', bg: 'rgb(67, 77, 94)' })
      const dialog = page.locator('dialog.correct-dialog')
      const correct = async (row: number, author: string) => {
        const one = page.locator('.drow').nth(row)
        await one.hover()
        await one.getByRole('button', { name: /^Correct/ }).click()
        await dialog.waitFor()
        await expect.poll(async () => await dialog.getByLabel('Author').getAttribute('list')).toBeTruthy()
        const list = await dialog.getByLabel('Author').getAttribute('list')
        const offered = await page.locator(`datalist#${list} option`).evaluateAll((options: HTMLOptionElement[]) => options.map(o => o.value))
        await dialog.getByLabel('Author').fill(author)
        await dialog.getByRole('button', { name: 'Apply' }).click()
        await page.locator('.page-note.on', { hasText: 'Update the pages' }).waitFor({ timeout: 30_000 })
        await dialog.waitFor({ state: 'hidden' })  // (the form closes: the note says when the pages show it)
        return offered
      }
      // a name that is no identity makes one ...
      expect(await names()).not.toContain('Padaria Estrela Nova')
      await correct(0, 'Padaria Estrela Nova')
      expect(await names()).toContain('Padaria Estrela Nova')
      // ... and the next form offers it, to choose instead of typing another: no second identity is made
      const before = (await names()).length
      const offered = await correct(1, 'Padaria Estrela Nova')
      expect(offered).toContain('Padaria Estrela Nova')
      expect((await names()).length).toBe(before)
      const listed = (await running.rpc('documents.list', {})).result.documents as { author: string }[]
      expect(listed.filter(d => d.author === 'Padaria Estrela Nova').length).toBe(2)
    } finally {
      await browser.close()
    }
  }, 120_000)
  it('selects several rows, and Correct changes only what was typed, in every one', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      await page.goto(`${running.base}/box/Documents/PDF/PDF.html`)
      await page.locator('.drow').first().waitFor()
      const rows = page.locator('.drow')
      await expect.poll(() => page.locator('.selbar .shown').textContent()).toMatch(/^\(\d+\)$/)
      const n = Number((await page.locator('.selbar .shown').textContent())!.replace(/\D/g, ''))
      expect(n).toBeGreaterThanOrEqual(3)
      const before = Object.fromEntries(((await running.rpc('documents.list', {})).result.documents as any[]).map(d => [d.item_id, d]))
      // select all, unselect one: the others are chosen
      const all = page.getByRole('checkbox', { name: /^Select all/ })
      await all.check()
      await expect.poll(() => page.locator('.selbar .picked').textContent()).toBe(`${n} selected`)
      await rows.nth(0).locator('input.pick').uncheck()
      await expect.poll(() => page.locator('.selbar .picked').textContent()).toBe(`${n - 1} selected`)
      // a range with Shift
      await all.check()   // (a click on the half-chosen box chooses all, a second one clears)
      await all.uncheck()
      await expect.poll(() => page.locator('.selbar .picked').textContent()).toBe('')
      await rows.nth(0).locator('input.pick').check()
      await rows.nth(2).locator('input.pick').click({ modifiers: ['Shift'] })
      await expect.poll(() => page.locator('.selbar .picked').textContent()).toBe('3 selected')
      const ids = await rows.evaluateAll((els: HTMLElement[]) => els.filter(e => e.classList.contains('picked')).map(e => e.getAttribute('data-item')!))
      expect(ids.length).toBe(3)
      // Correct on one of the selected rows corrects all three: only the title is typed
      await rows.nth(1).hover()
      await rows.nth(1).getByRole('button', { name: /^Correct/ }).click()
      const dialog = page.locator('dialog.correct-dialog')
      await dialog.getByRole('heading', { name: 'Correct 3 selected documents' }).waitFor()
      expect(await dialog.locator('input[name="title"]').inputValue()).toBe('')  // nothing is filled in for several
      await dialog.locator('input[name="title"]').fill('Bulk Title')
      await dialog.getByRole('button', { name: 'Apply' }).click()
      await page.locator('.page-note.on', { hasText: '3 documents will be shown as corrected at the next Update the pages' }).waitFor({ timeout: 30_000 })
      await dialog.waitFor({ state: 'hidden' })  // (it closed, and the three are no longer chosen)
      expect(await page.locator('.selbar .picked').textContent()).toBe('')
      const after = Object.fromEntries(((await running.rpc('documents.list', {})).result.documents as any[]).map(d => [d.item_id, d]))
      for (const id of ids) {
        expect(after[id].title).toBe('Bulk Title')
        expect(after[id].author).toBe(before[id].author)   // not typed: as it was
        expect(after[id].date).toBe(before[id].date)
      }
      const others = Object.keys(before).filter(id => !ids.includes(id))
      for (const id of others) expect(after[id].title).toBe(before[id].title)
      // nothing typed: it says so, stays open and writes nothing
      await rows.nth(0).locator('input.pick').check()
      await rows.nth(2).locator('input.pick').click({ modifiers: ['Shift'] })
      await rows.nth(1).hover()
      await rows.nth(1).getByRole('button', { name: /^Correct/ }).click()
      await dialog.getByRole('heading', { name: 'Correct 3 selected documents' }).waitFor()
      await dialog.getByRole('button', { name: 'Apply' }).click()
      await dialog.getByText(/Fill in what is to change/).waitFor()
      await dialog.getByRole('button', { name: 'Cancel' }).click()
      // changing the search drops the rows that left it from the selection
      await page.getByRole('searchbox', { name: 'Find by author or title' }).fill('zzz-nothing')
      await expect.poll(() => page.locator('.selbar .picked').textContent()).toBe('')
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
