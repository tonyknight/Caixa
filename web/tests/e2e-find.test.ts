// The find box at the top of the sidebar, in a real browser: from disk (names, titles and tags, only the
// pieces of the letter typed loaded), served by `caixa serve` (also inside messages, mail and
// documents), with scripts off (it does not show) and on a document page.
import { readFileSync } from 'node:fs'
import { mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest'
import { buildDocumentsBox, buildFixtures, canRun, openCaixa, playwright, startCaixa, type Running } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip
vi.setConfig({ testTimeout: 180_000 })

run('The find box, in a browser', () => {
  let running: Running
  let box: string
  let tag: string

  const finished = async (started: { ok: boolean; result?: any }) => {
    expect(started.ok, JSON.stringify(started)).toBe(true)
    const end = Date.now() + 120_000
    while (Date.now() < end) {
      const job = (await running.rpc('jobs.get', { job: started.result.id })).result
      if (['done', 'failed', 'cancelled'].includes(job.status)) { expect(job.status, job.error).toBe('done'); return }
      await new Promise(resolve => setTimeout(resolve, 200))
    }
    throw new Error('the job did not finish')
  }
  const piece = (name: string): any[] => {
    const text = readFileSync(join(box, '.data', name), 'utf8')
    return JSON.parse(text.slice('Caixa.piece('.length, -3)).rows
  }

  beforeAll(async () => {
    running = await startCaixa()
    const fixtures = buildFixtures(mkdtempSync(join(tmpdir(), 'caixa-fixtures-')))
    box = buildDocumentsBox(running.work)  // the PDF family, read by the stand-in model
    expect((await running.rpc('box.open', { path: box })).ok).toBe(true)
    await finished(await running.rpc('import.start', { collector: 'whatsapp', source: join(fixtures.whatsapp!, 'WhatsApp Chat - Ana Costa', '_chat.txt') }))
    // a tag the find index holds, whatever the stand-in model gave
    const rows = piece('find-1.js').flatMap((m: { p: string[] }) => m.p).flatMap((p: string) => piece(p.replace('.data/', '')))
    tag = rows.find((r: { k: string }) => r.k === 'tag')!.n
  }, 300_000)
  afterAll(async () => { await running?.stop() })

  it('finds a name from disk, loading only the letter typed, and Escape clears it', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await browser.newPage({ viewport: { width: 1400, height: 900 } })
      const asked: string[] = []
      page.on('request', (request: any) => { if (request.url().includes('/.data/find-')) asked.push(decodeURIComponent(request.url().split('/.data/')[1]!)) })
      await page.goto(pathToFileURL(join(box, 'index.html')).href)
      const find = page.getByLabel('Find a name, title or tag')
      await find.waitFor()
      expect(asked).toEqual([])  // nothing is loaded until something is typed
      await find.fill('ana cos')
      await page.locator('.find-results h3', { hasText: 'Identities' }).waitFor()
      const link = page.locator('.find-results a', { hasText: 'Ana Costa' })
      expect(decodeURIComponent((await link.getAttribute('href'))!)).toBe('People/Ana Costa/Ana Costa.html')
      expect(asked).toEqual(['find-1.js', 'find-a-1.js', 'find-c-1.js'])  // the manifest and the pieces of "a" and "c" only
      await find.press('Escape')
      expect(await find.inputValue()).toBe('')
      expect(await page.locator('.find-results').isVisible()).toBe(false)
      // a tag, and a document by its title: each result says what it is
      await find.fill(tag.split(' ')[0]!.slice(0, 3))
      await page.locator('.find-results h3', { hasText: 'Tags' }).waitFor()
      expect(await page.locator('.find-results h3').allTextContents()).toContain('Tags')
      // a name nothing has
      await find.fill('zzzz')
      await page.locator('.find-none', { hasText: 'Nothing is called that.' }).waitFor()
      // with the link followed, it lands on the person's page
      await find.fill('ana')
      await page.locator('.find-results a', { hasText: 'Ana Costa' }).click()
      await page.getByRole('heading', { name: 'Ana Costa', level: 1 }).waitFor()
    } finally {
      await browser.close()
    }
  })

  it('does not show with scripts off', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const context = await browser.newContext({ javaScriptEnabled: false })
      const page = await context.newPage()
      await page.goto(pathToFileURL(join(box, 'index.html')).href)
      expect(await page.locator('form.find').isVisible()).toBe(false)
      expect(await page.locator('.sidebar a[data-view="dashboard"]').count()).toBe(1)  // (the rest of the sidebar is there)
    } finally {
      await browser.close()
    }
  })

  it('is on a document page too, from disk, and its links land from that folder', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await browser.newPage({ viewport: { width: 1400, height: 900 } })
      await page.goto(pathToFileURL(join(box, 'Documents', 'PDF', 'PDF.html')).href)
      const find = page.getByLabel('Find a name, title or tag')
      await find.fill('ana')
      await page.locator('.find-results a', { hasText: 'Ana Costa' }).click()
      await page.getByRole('heading', { name: 'Ana Costa', level: 1 }).waitFor()
      expect(page.url()).toContain('/People/Ana%20Costa/')
    } finally {
      await browser.close()
    }
  })

  it('also looks inside messages, mail and documents when served, and says what each is', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      await page.goto(`${running.base}/box/index.html`)
      const find = page.getByLabel('Search everything')
      await find.waitFor()
      await find.fill('lindo')
      const inside = page.locator('.find-results section', { has: page.locator('h3', { hasText: 'Inside messages and mail' }) })
      await inside.waitFor({ timeout: 30_000 })
      await inside.locator('mark').first().waitFor()
      expect(await inside.locator('li a').first().textContent()).toMatch(/^WhatsApp · \d{4}-\d{2}-\d{2}$/)
      await inside.locator('li a').first().click()
      await page.waitForURL(/\/box\/People\/Ana%20Costa\/Ana%20Costa\.html#m-/)
      // inside a document: its page, at the page
      await page.goto(`${running.base}/box/index.html`)
      await page.getByLabel('Search everything').fill('Supermercado')
      const docs = page.locator('.find-results section', { has: page.locator('h3', { hasText: 'Inside documents' }) })
      await docs.waitFor({ timeout: 30_000 })
      expect(await docs.locator('li a').first().textContent()).toMatch(/, page \d+$/)
      expect(await docs.locator('li a').first().getAttribute('href')).toMatch(/\.pdf#page=\d+$/)
    } finally {
      await browser.close()
    }
  })
})
