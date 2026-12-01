// The box's pages in both modes (InterfaceUpdates, ticket 20261130-20, R12): every shell page from
// disk (file://) and through `caixa serve`, with scripts off, and with the read-only flag; and, served,
// what only Caixa running can do: sorting and merging identities, subcategories, the pause while
// Caixa works, Names to match, the identity page's filters and calendar, and find inside documents.
// (This replaces the tests of Chattr's index, which the shell replaced.)
import { execFileSync } from 'node:child_process'
import { existsSync, mkdtempSync, readFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { buildFixtures, canRun, playwright, shot, startCaixa, type Running } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip

run("the box's pages, from disk and served", () => {
  let running: Running
  let box: string

  const finished = async (started: { ok: boolean; result?: any; error?: any }) => {
    expect(started.ok, JSON.stringify(started)).toBe(true)
    for (let i = 0; i < 900; i++) {
      const job = (await running.rpc('jobs.get', { job: started.result.id })).result
      if (job.status === 'done') return job
      if (['failed', 'cancelled'].includes(job.status)) throw new Error(job.error)
      await new Promise(resolve => setTimeout(resolve, 200))
    }
    throw new Error('the job did not finish')
  }
  const imported = async (collector: string, source: string) => await finished(await running.rpc('import.start', { collector, source }))
  /** Caixa is idle: nothing queued or running. */
  const idle = async () => {
    for (let i = 0; i < 600; i++) {
      const jobs = (await running.rpc('jobs.list')).result as { status: string }[]
      if (!jobs.some(j => ['queued', 'running'].includes(j.status))) return
      await new Promise(resolve => setTimeout(resolve, 200))
    }
  }
  const people = async () => Object.fromEntries(
    ((await running.rpc('people.list')).result.people as { name: string; category: string | null }[]).map(p => [p.name, p.category]))
  /** The changes waiting are drawn (Update the pages), and the page shows them: it reloads itself
   *  once Caixa is idle, and is reloaded here too, until the drawing is there. */
  const drawn = async (page: any) => {
    await running.rpc('people.update')
    await idle()
    await page.waitForLoadState('networkidle')
    await page.reload({ waitUntil: 'networkidle' })  // (the same address: a reload, not a hash change)
  }
  /** Until `what` is on the page, reload it (a reload of its own may be under way). */
  const shows = async (page: any, what: any) => {
    for (let n = 0; n < 10 && !(await what.count()); n++) {
      await new Promise(resolve => setTimeout(resolve, 500))
      await page.reload({ waitUntil: 'networkidle' })
    }
    await what.waitFor({ timeout: 5_000 })
  }
  const shellPages = () => (JSON.parse(readFileSync(join(box, '.caixa', 'shell-pages.json'), 'utf8')) as string[])
    .filter(p => p.endsWith('.html'))
  const served = (relative: string) => `${running.base}/box/${relative.split('/').map(encodeURIComponent).join('/')}`
  const fromDisk = (relative: string) => pathToFileURL(join(box, relative)).href
  /** A browser page signed in to Caixa, its script errors kept. */
  const signedIn = async (browser: any, options: Record<string, unknown> = {}) => {
    const context = await browser.newContext({ viewport: { width: 1280, height: 900 }, ...options })
    const page = await context.newPage()
    const errors: string[] = []
    page.on('pageerror', (error: Error) => errors.push(String(error)))
    page.on('console', (message: any) => { if (message.type() === 'error' && !/favicon/.test(message.text())) errors.push(message.text()) })
    await page.goto(running.link)
    return { page, errors }
  }

  beforeAll(async () => {
    running = await startCaixa()
    box = join(running.work, 'Box')
    expect((await running.rpc('box.create', { path: box, name: 'Two modes box', owner: 'Maria Costa' })).ok).toBe(true)
    expect((await running.rpc('settings.set', { values: { 'documents.ocr': false, 'documents.enrich': false } })).ok).toBe(true)
    const fixtures = buildFixtures(mkdtempSync(join(tmpdir(), 'caixa-family-')))
    await imported('whatsapp', join(fixtures.whatsapp!, 'WhatsApp Chat - Ana Costa', '_chat.txt'))
    // voicemail from people not yet sorted, and from numbers no one is named for
    const archive = join(mkdtempSync(join(tmpdir(), 'caixa-vm-')), 'Voicemail.zip')
    execFileSync('python', ['-c', [
      'import sys, zipfile',
      'z = zipfile.ZipFile(sys.argv[1], "w")',
      'for n, who in enumerate(["Pedro Dias", "Luisa Gomes", "Sara Lima", "Rui Pinto"]): z.writestr(f"vm/(2019-01-0{n + 1}) 10 00 00 - {who}.amr", "a")',
      'z.writestr("vm/(2019-02-01) 10 00 00 - +15550000123.amr", "a")',
      'z.close()',
    ].join('\n'), archive])
    await imported('voicemail', archive)
    // PDFs with organized names: an author who becomes an identity, a person named, and tags
    const pdfs = mkdtempSync(join(tmpdir(), 'caixa-pdfs-'))
    execFileSync('python', ['-c', [
      'import sys, pymupdf',
      'for name, text in [("(2024-05-01) School trip (Escola Secundaria) [Ana Costa] [Travel].pdf", "Escola Secundaria. Visita de estudo."),',
      '                   ("(2023-03-12) Water bill (Aguas do Vale) [Utilities].pdf", "Aguas do Vale. Fatura da agua.")]:',
      '    d = pymupdf.open(); d.new_page().insert_text((72, 72), text, fontname="helv"); d.save(sys.argv[1] + "/" + name); d.close()',
    ].join('\n'), pdfs])
    await finished(await running.rpc('import.start', { collector: 'pdf', source: pdfs, options: { organized: true } }))
    await idle()
  }, 300_000)
  afterAll(async () => { await running?.stop() })

  it('opens every shell page from disk and served, with no script error', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const pages = shellPages()
      expect(pages).toEqual(expect.arrayContaining(['index.html', 'People/People.html', 'People/Names to match.html',
        'People/Ana Costa/Ana Costa.html', 'Groups/Group Texts.html', 'Mail/Mail.html']))
      const { page, errors } = await signedIn(browser)
      for (const relative of pages) {
        for (const url of [fromDisk(relative), served(relative)]) {
          await page.goto(url, { waitUntil: 'networkidle' })
          expect(errors, url).toEqual([])
        }
      }
      // the identities as tiles, from their data, both ways
      for (const url of [fromDisk('People/People.html'), served('People/People.html')]) {
        await page.goto(url, { waitUntil: 'networkidle' })
        await page.locator('.identities-tiles .tile', { hasText: 'Ana Costa' }).first().waitFor({ timeout: 15_000 })
      }
    } finally {
      await browser.close()
    }
  }, 300_000)

  it('with scripts off, every link lands and each list shows its first page', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await (await browser.newContext({ javaScriptEnabled: false })).newPage()
      const broken: string[] = []
      for (const relative of shellPages()) {
        await page.goto(fromDisk(relative))
        const links = await page.locator('a[href]').evaluateAll((all: HTMLAnchorElement[]) => all.map(a => a.href))
        for (const href of links) {
          if (!href.startsWith('file:')) continue
          const target = fileURLToPath(href.split('#')[0])
          if (!existsSync(target)) broken.push(`${relative} → ${href}`)
        }
        // what only scripts or Caixa running can do does not show
        expect(await page.locator('[data-served]:visible').count(), relative).toBe(0)
        expect(await page.locator('.shell-find:visible').count(), relative).toBe(0)
      }
      expect(broken).toEqual([])
      await page.goto(fromDisk('People/People.html'))
      expect(await page.locator('.identities-first li:visible').count()).toBeGreaterThan(3)
      await page.goto(fromDisk('People/Ana Costa/Ana Costa.html'))
      expect(await page.locator('.entries-static li:visible').count()).toBeGreaterThan(0)
      await page.goto(fromDisk('Documents/PDF/PDF.html'))
      expect(await page.locator('.first .entry-doc:visible').count()).toBe(2)
      await page.goto(fromDisk('People/Names to match.html'))
      expect(await page.locator('.names-drawn li:visible', { hasText: 'Travel' }).count()).toBe(1)
    } finally {
      await browser.close()
    }
  }, 300_000)

  it('served: selects, sorts by dragging onto a category, waits while Caixa works, and shows what it drew', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const { page, errors } = await signedIn(browser)
      await page.goto(served('People/People.html') + '#unassigned', { waitUntil: 'networkidle' })
      await page.locator('.identities-authoring').waitFor({ state: 'visible', timeout: 15_000 })
      const tile = (name: string) => page.locator('.identities-tiles .tile', { hasText: name }).first()
      // ⌘-click picks one and another; Shift-click a run
      await tile('Luisa Gomes').click({ modifiers: ['Meta'] })
      await tile('Pedro Dias').click({ modifiers: ['Meta'] })
      await page.getByText('2 selected').waitFor()
      await tile('Luisa Gomes').click()  // a plain click on a selected one: it alone
      await page.getByText('1 selected').waitFor()
      // a box drawn over empty space picks every tile it touches
      const area = page.locator('.identities-tiles')
      const box = (await area.boundingBox())!
      const last = (await tile('Sara Lima').boundingBox())!
      await page.mouse.move(box.x + box.width - 5, box.y + 2)
      await page.mouse.down()
      await page.mouse.move(last.x + 5, last.y + last.height - 5, { steps: 8 })
      await page.mouse.up()
      expect(Number((await page.locator('.identities-authoring .picked').textContent())!.split(' ')[0])).toBeGreaterThanOrEqual(1)
      await page.keyboard.press('Escape')
      // drag two onto Family in the sidebar
      await tile('Luisa Gomes').click({ modifiers: ['Meta'] })
      await tile('Pedro Dias').click({ modifiers: ['Meta'] })
      await tile('Pedro Dias').dragTo(page.locator('.shell-nav a[data-section="family"]'))
      await expect.poll(async () => (await people())['Pedro Dias'], { timeout: 15_000 }).toBe('family')
      expect((await people())['Luisa Gomes']).toBe('family')
      // the change waits to be drawn; Update draws it, and while Caixa works, changes wait
      const bar = page.locator('.workbar')
      await bar.getByText(/changes? waits? to be drawn/).waitFor({ timeout: 15_000 })
      await bar.locator('.update').click()
      await bar.getByText('Caixa is working', { exact: false }).waitFor({ timeout: 15_000 })
      await shot(page, 'shell-working')
      // once idle, the page shows what Caixa drew: they are in Family now
      await page.waitForEvent('load', { timeout: 60_000 })
      await page.goto(served('People/People.html') + '#family', { waitUntil: 'networkidle' })
      await tile('Pedro Dias').waitFor({ timeout: 15_000 })
      expect(errors).toEqual([])
    } finally {
      await browser.close()
    }
  }, 300_000)

  it('served: merges by dropping one onto another, and makes, renames and removes a subcategory', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const { page } = await signedIn(browser)
      page.on('dialog', async (dialog: any) => {
        if (dialog.type() === 'confirm') return await dialog.accept()
        await dialog.accept(dialog.message().startsWith('Rename') ? 'Primos' : 'Cousins')
      })
      await page.goto(served('People/People.html') + '#all', { waitUntil: 'networkidle' })
      await page.locator('.identities-authoring').waitFor({ state: 'visible', timeout: 15_000 })
      const tile = (name: string) => page.locator('.identities-tiles .tile', { hasText: name }).first()
      await tile('Rui Pinto').dragTo(tile('Sara Lima'))
      await expect.poll(async () => Object.keys(await people()), { timeout: 15_000 }).not.toContain('Rui Pinto')
      expect(Object.keys(await people())).toContain('Sara Lima')
      // a subcategory of Family: made here, then drawn by Update
      await page.locator('.shell-nav .sub-add[data-category="family"][data-parent=""]').click()
      await expect.poll(async () => ((await running.rpc('people.subcategories', {})).result?.subcategories ?? [])
        .map((s: { name: string }) => s.name), { timeout: 15_000 }).toContain('Cousins')
      await drawn(page)
      const cousins = page.locator('.shell-nav a[data-sub]', { hasText: 'Cousins' })
      await shows(page, cousins)
      await cousins.dblclick()
      await expect.poll(async () => ((await running.rpc('people.subcategories', {})).result?.subcategories ?? [])
        .map((s: { name: string }) => s.name), { timeout: 15_000 }).toContain('Primos')
      await drawn(page)
      const primos = page.locator('.shell-nav a[data-sub]', { hasText: 'Primos' })
      await shows(page, primos)
      const sub = (await primos.getAttribute('data-sub'))!
      await page.locator(`.shell-nav .sub-remove[data-sub="${sub}"]`).click()
      await expect.poll(async () => ((await running.rpc('people.subcategories', {})).result?.subcategories ?? []).length,
        { timeout: 15_000 }).toBe(0)
      await running.rpc('people.update')
      await idle()
    } finally {
      await browser.close()
    }
  }, 300_000)

  it('served: Names to match keeps a tag, and undoes it', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const { page, errors } = await signedIn(browser)
      await page.goto(served('People/Names to match.html'), { waitUntil: 'networkidle' })
      await page.locator('.names-tabs [data-source="filename_tag"]').click()
      const travel = page.locator('.names-rows li', { hasText: 'Travel' })
      await travel.waitFor({ timeout: 15_000 })
      expect(await page.locator('.names-drawn').isVisible()).toBe(false)  // the names as drawn give way
      await travel.locator('[data-do="tag"]').click()
      await travel.getByText('Kept as a tag').waitFor({ timeout: 15_000 })
      await travel.locator('[data-do="undo"]').click()
      await travel.locator('[data-do="tag"]').waitFor({ timeout: 15_000 })
      expect(errors).toEqual([])
    } finally {
      await browser.close()
    }
  }, 300_000)

  it("the identity page: its filters, its calendar's weeks, and its tools served", async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const { page, errors } = await signedIn(browser)
      for (const url of [fromDisk('People/Ana Costa/Ana Costa.html'), served('People/Ana Costa/Ana Costa.html')]) {
        await page.goto(url, { waitUntil: 'networkidle' })
        await page.locator('.identity.live').waitFor({ timeout: 15_000 })
        await page.locator('.identity .toggles [data-source="PDF"]').click()
        await page.locator('.identity .toggles [data-year="2024"]').click()
        await page.locator('.identity-entries').getByText('School trip').first().waitFor({ timeout: 15_000 })
        expect(page.url()).toContain('sources=PDF')
        await page.locator('.identity .reset').click()
        const week = page.locator('.identity-calendar .cal-week[role="button"]').first()
        await week.click()
        await page.locator('.identity-entries .jumped').waitFor({ timeout: 15_000 })
        expect(await page.locator('.identity-tools').isVisible()).toBe(url.startsWith('http'))
      }
      expect(errors).toEqual([])
    } finally {
      await browser.close()
    }
  }, 300_000)

  it('find: names, titles and tags by their letters from disk, and inside documents served', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const { page, errors } = await signedIn(browser)
      await page.goto(fromDisk('index.html'), { waitUntil: 'networkidle' })
      const find = page.locator('.shell-find .find-input')
      await find.fill('esc')
      const results = page.locator('.find-results')
      await results.locator('.find-group', { hasText: 'Identities' }).getByRole('link', { name: 'Escola Secundaria' }).waitFor({ timeout: 15_000 })
      await find.fill('trav')
      await results.locator('.find-group', { hasText: 'Tags' }).getByRole('link', { name: 'Travel' }).waitFor()
      await results.locator('.find-group', { hasText: 'Documents' }).getByRole('link', { name: 'School trip' }).waitFor()
      expect(await results.locator('.find-group', { hasText: 'Inside documents' }).count()).toBe(0)
      await page.goto(served('index.html'), { waitUntil: 'networkidle' })
      await find.fill('visita')
      const inside = results.locator('.find-group', { hasText: 'Inside documents' })
      await inside.waitFor({ timeout: 15_000 })
      // it leads to the file at its page (a headless browser downloads PDFs, so the address is checked)
      const link = inside.getByRole('link', { name: /School trip, page 1/ })
      const target = new URL((await link.getAttribute('href'))!, page.url())
      expect(target.hash).toBe('#page=1')
      expect((await page.request.get(target.href.split('#')[0])).status()).toBe(200)
      expect(errors).toEqual([])
    } finally {
      await browser.close()
    }
  }, 300_000)

  it('read-only: the pages, and no tool', async () => {
    const readOnly = await startCaixa({ args: ['--read-only'] })
    const browser = await playwright()!.chromium.launch()
    try {
      expect((await readOnly.rpc('box.open', { path: box })).ok).toBe(true)
      const page = await (await browser.newContext()).newPage()
      await page.goto(readOnly.link)
      for (const relative of ['People/People.html', 'People/Ana Costa/Ana Costa.html', 'People/Names to match.html']) {
        await page.goto(`${readOnly.base}/box/${relative.split('/').map(encodeURIComponent).join('/')}`, { waitUntil: 'networkidle' })
        await page.waitForFunction(() => document.body.classList.contains('caixa-read-only'), null, { timeout: 15_000 })
        expect(await page.locator('[data-served]:visible').count(), relative).toBe(0)
      }
      await page.locator('.names-drawn li', { hasText: 'Travel' }).waitFor()  // what was drawn still shows
    } finally {
      await browser.close()
      await readOnly.stop()
    }
  }, 300_000)
})

