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
      await expect.poll(() => page.locator('.drow').count()).toBeLessThan(total)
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
      await expect.poll(() => page.locator('.drow').count()).toBeLessThan(total)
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

  it('groups the documents by identity with the toggle, and offers nothing to change from disk', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await browser.newPage({ viewport: { width: 1200, height: 3000 } })
      await page.goto(pathToFileURL(join(box, 'Documents', 'PDF', 'PDF.html')).href)
      await page.locator('.drow').first().waitFor()
      await expect.poll(() => page.locator('.selbar .shown').textContent()).toMatch(/^\(\d+\)$/)
      const total = Number((await page.locator('.selbar .shown').textContent())!.replace(/\D/g, ''))
      const names = new Set(await page.locator('.drow').evaluateAll((els: HTMLElement[]) => els.map(e => e.getAttribute('data-identity'))))
      expect(await page.locator('.vm-list').getAttribute('data-on')).toBe('true')
      await page.getByRole('button', { name: /Group the documents by identity/ }).click()
      await page.locator('.ptile').first().waitFor()
      expect(await page.locator('.drows').isHidden()).toBe(true)
      expect(await page.locator('.vm-people').getAttribute('data-on')).toBe('true')
      expect(await page.locator('.ptile').count()).toBe(names.size)
      const counts = (await page.locator('.ptile .pcount').allTextContents()).map(t => Number(t.replace(/\D/g, '')))
      expect(counts.reduce((a, b) => a + b, 0)).toBe(total)
      expect(await page.locator('.headline').textContent()).toContain(`${names.size} ${names.size === 1 ? 'identity' : 'identities'}`)
      expect(await page.locator('.ptile .pname[readonly]').count()).toBe(names.size)   // nothing to change from disk
      expect(await page.locator('.ptile .pungroup').count()).toBe(0)
      // a tile's face lists its documents
      const named = page.locator('.ptile', { hasNot: page.locator('.pname[value="Unrecognized"]') }).first()
      const who = (await named.getAttribute('data-name'))!
      await named.locator('.pface').click()
      await page.locator('.drow').first().waitFor()
      expect(await page.locator('.drows').isVisible()).toBe(true)
      expect(await page.locator('.rs-text').inputValue()).toBe(who)
      for (const identity of await page.locator('.drow').evaluateAll((els: HTMLElement[]) => els.map(e => e.getAttribute('data-identity')))) expect(identity!.toLowerCase()).toContain(who.toLowerCase().split(' ')[0])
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
      const said = await page.locator('.drow a.open-document').first().getAttribute('data-summary')
      {  // (a document the model read: its summary shows over the page, marked as the model's, and as a tooltip)
        expect(said).toBeTruthy()
        expect(await page.locator('.document-overlay .do-summary').textContent()).toMatch(/^Summary by .+: /)
        expect(await page.locator('.drow a.open-document').first().getAttribute('title')).toBe(said)
      }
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
  it('starts reading text and reading with the model for the rows chosen', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      await page.goto(`${running.base}/box/Documents/PDF/PDF.html`)
      await page.locator('.drow').first().waitFor()
      const text = page.getByRole('button', { name: 'Read text', exact: true })
      const model = page.getByRole('button', { name: 'Read with model', exact: true })
      expect(await text.isVisible()).toBe(false)  // (nothing chosen)
      await page.locator('.drow input.pick').nth(0).check()
      await page.locator('.drow input.pick').nth(1).check()
      await text.waitFor()
      const before = ((await running.rpc('jobs.list', {})).result as unknown[]).length
      await text.click()
      await page.locator('.page-note.on', { hasText: 'Started job' }).waitFor({ timeout: 30_000 })
      expect(await page.locator('.page-note.on').textContent()).toContain('2 documents')
      await model.click()
      await page.locator('.page-note.on', { hasText: 'reading with the model' }).waitFor({ timeout: 30_000 })
      expect(((await running.rpc('jobs.list', {})).result as unknown[]).length).toBe(before + 2)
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
  it('shows the people, corrects whose documents they are, merges by dropping, and ungroups', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      await page.goto(`${running.base}/box/Documents/PDF/PDF.html`)
      await page.locator('.drow').first().waitFor()
      const docs = async () => (await running.rpc('documents.list', {})).result.documents as { item_id: string; author: string | null }[]
      const tiles = page.locator('.ptile')
      const named = () => page.locator('.ptile:not([data-name="Unrecognized"])')
      await page.getByRole('button', { name: /Group the documents by identity/ }).click()
      await tiles.first().waitFor()
      // the field: a name that is no identity makes one, and the tile follows
      const first = named().first()
      const was = (await first.getAttribute('data-name'))!
      const n = Number((await first.locator('.pcount').textContent())!.replace(/\D/g, ''))
      const field = first.locator('.pname')
      await field.fill('Mercearia Nova')
      await field.press('Enter')
      await page.locator('.page-note.on', { hasText: 'Mercearia Nova' }).waitFor()
      await page.locator('.ptile[data-name="Mercearia Nova"]').waitFor()
      expect((await docs()).filter(d => d.author === 'Mercearia Nova').length).toBe(n)
      expect(await page.locator(`.ptile[data-name="${was}"]`).count() + (await docs()).filter(d => d.author === was).length).toBe(0)
      expect(((await running.rpc('people.list', {})).result.people as { name: string }[]).map(p => p.name)).toContain('Mercearia Nova')
      // the lookup offers the identities
      const offered = await page.locator('datalist#people-known option').evaluateAll((os: HTMLOptionElement[]) => os.map(o => o.value))
      expect(offered).toContain('Mercearia Nova')
      // dropping a tile on another merges them
      const others = (await named().evaluateAll((els: HTMLElement[]) => els.map(e => e.getAttribute('data-name')!))).filter(x => x !== 'Mercearia Nova')
      expect(others.length).toBeGreaterThan(0)
      const into = others[0]
      const before = (await docs()).filter(d => d.author === into).length
      await page.locator('.ptile[data-name="Mercearia Nova"] .pface').dragTo(page.locator(`.ptile[data-name="${into}"]`))
      await page.locator('.page-note.on', { hasText: `Mercearia Nova is now part of ${into}` }).waitFor()
      await expect.poll(async () => await page.locator('.ptile[data-name="Mercearia Nova"]').count()).toBe(0)
      const after = await docs()
      expect(after.filter(d => d.author === into).length).toBe(before + n)
      expect(after.filter(d => d.author === 'Mercearia Nova').length).toBe(0)
      expect(Number((await page.locator(`.ptile[data-name="${into}"] .pcount`).textContent())!.replace(/\D/g, ''))).toBe(before + n)
      // Unrecognized cannot be dragged or dropped on, and cannot be edited
      expect(await page.locator('.ptile[data-name="Unrecognized"] .pface[draggable="true"]').count()).toBe(0)
      // Ungroup: the documents have no author and wait in Unrecognized
      const unrecognized = async () => (await docs()).filter(d => !d.author).length
      const freed = await unrecognized()
      await page.locator(`.ptile[data-name="${into}"] .pungroup`).click()
      await page.locator('.page-note.on', { hasText: 'ungrouped' }).waitFor()
      await page.locator('.ptile[data-name="Unrecognized"]').waitFor()
      expect(await unrecognized()).toBe(freed + before + n)
      expect(await page.locator(`.ptile[data-name="${into}"]`).count()).toBe(0)
      const loose = Number((await page.locator('.ptile[data-name="Unrecognized"] .pcount').textContent())!.replace(/\D/g, ''))
      expect(loose).toBe(await unrecognized())
      // the list: chosen rows are ungrouped too
      await page.getByRole('button', { name: /Group the documents by identity/ }).click()
      await page.locator('.drow').first().waitFor()
      const row = page.locator('.drow:not([data-identity="Unrecognized"])').first()
      const item = (await row.getAttribute('data-item'))!
      await row.locator('input.pick').check()
      await page.getByRole('button', { name: 'Ungroup', exact: true }).click()
      await page.locator('.page-note.on', { hasText: '1 document ungrouped' }).waitFor()
      expect((await docs()).find(d => d.item_id === item)!.author).toBeFalsy()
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
