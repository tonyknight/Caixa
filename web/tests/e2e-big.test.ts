// A big box's index, in a browser: 4,875 identities, 20,000 mail conversations and 450 groups, drawn
// by Chattr alone (tools/chattr/tests/bigbox.py). The index keeps each long list's first screen and
// reads the rest from pieces of data beside it (from disk by script tag, over http by fetch); only
// the rows near the screen are on the page, and selecting works on the whole list.
import { execFileSync } from 'node:child_process'
import { cpSync, mkdtempSync, readdirSync, readFileSync, rmSync, statSync } from 'node:fs'
import { createServer, type Server } from 'node:http'
import { tmpdir } from 'node:os'
import { extname, join } from 'node:path'
import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest'
import { canRun, playwright, repository } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip
vi.setConfig({ testTimeout: 120_000 })

run('a big box, in a browser', () => {
  let root: string
  let site: string
  let server: Server
  let base: string
  let browser: any
  const calls: { method: string; params: any }[] = []

  const serve = (folder: string) => new Promise<Server>(resolve => {
    const types: Record<string, string> = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8' }
    const made = createServer((request, response) => {
      const path = decodeURIComponent(new URL(request.url ?? '/', 'http://x').pathname).replace(/^\/(box|site)\//, '/')
      try {
        const body = readFileSync(join(folder, path))
        response.writeHead(200, { 'content-type': types[extname(path)] ?? 'application/octet-stream' })
        response.end(body)
      } catch { response.writeHead(404); response.end('missing') }
    })
    made.listen(0, '127.0.0.1', () => resolve(made))
  })
  const open = async (address: string, options: { scripts?: boolean } = {}) => {
    const context = await browser.newContext({ viewport: { width: 1400, height: 900 }, javaScriptEnabled: options.scripts !== false })
    const page = await context.newPage()
    // (Caixa itself is not here: the answers its page asks for are made up, and what it is asked is kept)
    await page.route('**/api/caixa/rpc', async (route: any) => {
      const sent = JSON.parse(route.request().postData() ?? '{}')
      calls.push(sent)
      const result: Record<string, unknown> = { 'jobs.list': [], 'pages.pending': { changes: 0, scope: null }, 'people.list': { people: [] } }
      await route.fulfill({ contentType: 'application/json', body: JSON.stringify({ ok: true, result: result[sent.method] ?? {} }) })
    })
    const errors: string[] = []
    page.on('pageerror', (error: Error) => errors.push(String(error)))
    await page.goto(address)
    return { page, context, errors }
  }
  const attached = (page: any, selector: string) => page.locator(selector).count()

  beforeAll(async () => {
    root = mkdtempSync(join(tmpdir(), 'caixa-big-'))
    execFileSync('python', [join(repository, 'tools', 'chattr', 'tests', 'bigbox.py'), root, '5000', '20000', '450'], { cwd: repository, stdio: 'ignore' })
    site = join(root, 'site')
    server = await serve(site)
    base = `http://127.0.0.1:${(server.address() as { port: number }).port}`
    browser = await playwright()!.chromium.launch()
  }, 180_000)
  afterAll(async () => { await browser?.close(); server?.close(); if (root) rmSync(root, { recursive: true, force: true }) })

  it('keeps the index under 300 KB and every piece under 2 MB', () => {
    expect(statSync(join(site, 'index.html')).size).toBeLessThan(300 * 1024)
    const pieces = readdirSync(join(site, '.data'))
    expect(pieces.filter(name => name.startsWith('identities-')).length).toBeGreaterThan(1)
    expect(pieces.filter(name => name.startsWith('mail-')).length).toBeGreaterThan(1)
    expect(pieces.filter(name => name.startsWith('groups-')).length).toBeGreaterThan(0)
    for (const name of pieces) expect(statSync(join(site, '.data', name)).size, name).toBeLessThanOrEqual(2 * 1024 * 1024)
  })

  it('shows the first screen, with its links, when scripts are off', async () => {
    const { page, context } = await open(`${base}/site/index.html`, { scripts: false })
    expect(await attached(page, '#people .tile')).toBe(60)
    expect(await page.getByText('Showing the first 60 of 4875 people', { exact: false }).count()).toBe(1)
    const links = await page.locator('#people .tile').evaluateAll((tiles: HTMLAnchorElement[]) => tiles.map(t => t.getAttribute('href')))
    expect(links.every(href => /^People\/.+\.html$/.test(decodeURIComponent(href ?? '')))).toBe(true)
    expect(await attached(page, '#mail li')).toBe(60)
    await context.close()
  })

  for (const [how, address] of [['from disk', () => `file://${join(site, 'index.html')}`], ['over http', () => `${base}/site/index.html`]] as const) {
    it(`lays out only the identities near the screen, ${how}`, async () => {
      const { page, context, errors } = await open(address())
      await page.locator('.sidebar a[data-view="all"]').click()
      await page.locator('#count', { hasText: '4,875 people' }).waitFor({ timeout: 30_000 })
      const names = () => page.locator('#people .cell .name').allTextContents()
      const folded = (text: string) => text.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
      let seen = await names()
      expect(seen.length).toBeGreaterThan(20)
      expect(seen.length).toBeLessThanOrEqual(500)
      const top = seen[0]!
      expect(folded(top)).toMatch(/^adriana/)
      await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight / 2))
      await page.waitForFunction((first: string) => document.querySelector('#people .cell .name')!.textContent !== first, top)
      seen = await names()
      expect(seen.length).toBeLessThanOrEqual(500)
      expect(seen.map(folded)).toEqual([...seen.map(folded)].sort((a, b) => a.localeCompare(b)))  // (in order, whole rows)
      const middle = folded(seen[Math.floor(seen.length / 2)]!)
      expect(middle > 'e' && middle < 'u').toBe(true)  // (the middle of the alphabet, not the start)
      await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight))
      await page.waitForFunction(() => { const s = document.querySelector('#people .spacer'); return !!s && s === document.getElementById('people')!.firstElementChild })  // (the end of the list: only the spacer above)
      expect((await names()).length).toBeLessThanOrEqual(500)
      // a letter of the rail goes to its first name, however far
      await page.locator('#rail button', { hasText: /^M$/ }).click()
      await page.waitForFunction(() => { const r = document.querySelector('#people .cell .name')!.getBoundingClientRect(); return !!r })
      const visible = await page.locator('#people .cell:visible .name').evaluateAll((els: HTMLElement[]) => els.filter(e => { const r = e.getBoundingClientRect(); return r.top >= 0 && r.top < innerHeight }).map(e => e.textContent))
      expect(visible.some(text => folded(text ?? '').startsWith('m'))).toBe(true)
      // a word narrows the whole list, not only what is on the page
      await page.locator('#filter').fill('adriana costa')
      await page.locator('#count', { hasText: '1 person' }).waitFor()
      expect(await names()).toEqual(['Adriana Costa'])
      expect(errors).toEqual([])
      await context.close()
    })

    it(`lists mail and groups a window at a time, ${how}`, async () => {
      const { page, context, errors } = await open(address())
      await page.locator('.sidebar a[data-view="mail"]').click()
      await page.locator('#count', { hasText: '20,000 conversations' }).waitFor({ timeout: 30_000 })
      const rows = () => page.locator('#mail li:not(.spacer)').count()
      expect(await rows()).toBeLessThanOrEqual(500)
      await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight / 4))
      await page.waitForFunction(() => { const first = document.querySelector('#mail li:not(.spacer)'); return !!first && !first.classList.contains('head') })
      expect(await rows()).toBeLessThanOrEqual(500)
      await page.evaluate(() => window.scrollTo(0, 0))
      await page.locator('#mail li.head', { hasText: '@Gmail' }).waitFor()
      // one account, and one of its labels
      await page.locator('.sidebar [data-fold="mail"]').click()
      await page.locator('.sidebar a[data-view="mail-a1"]').click()
      await page.locator('#count', { hasText: '10,000 conversations' }).waitFor()
      await page.locator('.sidebar a[data-view="groups"]').click()
      await page.locator('#count', { hasText: '450 groups' }).waitFor()
      expect(await attached(page, '#groups .tile')).toBeLessThanOrEqual(500)
      expect(await attached(page, '#groups .tile')).toBeGreaterThan(10)
      expect(errors).toEqual([])
      await context.close()
    })
  }

  it('names a piece it cannot read, and the rest works', async () => {
    const copy = join(root, 'copy')
    cpSync(site, copy, { recursive: true })
    rmSync(join(copy, '.data', 'identities-2.js'))
    const other = await serve(copy)
    try {
      for (const address of [`file://${join(copy, 'index.html')}`, `http://127.0.0.1:${(other.address() as { port: number }).port}/site/index.html`]) {
        const { page, context } = await open(address)
        await page.locator('.piece-problem', { hasText: 'identities-2.js' }).waitFor({ timeout: 30_000 })
        await page.locator('.sidebar a[data-view="all"]').click()
        expect(await attached(page, '#people .cell')).toBeGreaterThan(20)  // what did arrive is shown
        await context.close()
      }
    } finally { other.close() }
  })

  it('selects across the whole list, drags the lot, and keeps the choice while scrolled away', async () => {
    const { page, context, errors } = await open(`${base}/box/index.html`)
    calls.length = 0
    await page.locator('.sidebar a[data-view="unassigned"]').click()
    await page.locator('#count', { hasText: '975 people' }).waitFor({ timeout: 30_000 })
    await page.locator('#people .cell .tile').first().click()
    await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight))
    await page.waitForFunction(() => { const s = document.querySelector('#people .spacer'); return !!s && s === document.getElementById('people')!.firstElementChild })  // (the end of the list: only the spacer above)
    await page.locator('#people .cell .tile').last().click({ modifiers: ['Shift'] })
    await page.locator('#picked', { hasText: '975 selected' }).waitFor()
    // scrolled away and back, the first is still chosen
    await page.evaluate(() => window.scrollTo(0, 0))
    await page.waitForFunction(() => document.querySelector('#people .cell .tile')?.classList.contains('selected'))
    // dragged onto a category: Caixa is asked about every one of them, though few are on the page
    await page.locator('#people .cell .tile').first().evaluate((tile: HTMLElement) => {
      const goal = document.querySelector('.sidebar a[data-category="family"]')!
      const data = new DataTransfer()
      tile.dispatchEvent(new DragEvent('dragstart', { bubbles: true, cancelable: true, dataTransfer: data }))
      goal.dispatchEvent(new DragEvent('dragover', { bubbles: true, cancelable: true, dataTransfer: data }))
      goal.dispatchEvent(new DragEvent('drop', { bubbles: true, cancelable: true, dataTransfer: data }))
      tile.dispatchEvent(new DragEvent('dragend', { bubbles: true, cancelable: true, dataTransfer: data }))
    })
    await page.waitForFunction(() => /moved/i.test(document.getElementById('said')!.textContent ?? ''), null, { timeout: 15_000 })
    const asked = calls.find(call => call.method === 'people.categorize')!
    expect(asked.params.category).toBe('family')
    expect(new Set(asked.params.people).size).toBe(975)
    expect(errors).toEqual([])
    await context.close()
  })
})
