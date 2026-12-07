// The PDF page with 2,000 documents, in a browser (InterfaceUpdates ticket 20261202-04, R18): the page
// carries its first screen of rows and reads the rest from pieces beside it (from disk by script tag, over
// http by fetch); only the rows near the screen are on the page, wherever it is scrolled to.
import { execFileSync } from 'node:child_process'
import { mkdtempSync, readFileSync, rmSync } from 'node:fs'
import { createServer, type Server } from 'node:http'
import { tmpdir } from 'node:os'
import { extname, join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest'
import { canRun, openCaixa, playwright, repository, startCaixa } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip
vi.setConfig({ testTimeout: 120_000 })

run('2,000 documents, in a browser', () => {
  let root: string
  let box: string
  let server: Server
  let base: string
  let browser: any

  beforeAll(async () => {
    root = mkdtempSync(join(tmpdir(), 'caixa-bigdocs-'))
    box = execFileSync('python', [join(repository, 'tests', 'bigdocs.py'), root, '2000'], { cwd: repository, encoding: 'utf8' }).trim().split('\n').pop()!
    const types: Record<string, string> = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8' }
    server = await new Promise<Server>(resolve => {
      const made = createServer((request, response) => {
        const path = decodeURIComponent(new URL(request.url ?? '/', 'http://x').pathname)
        try {
          const body = readFileSync(join(box, path))
          response.writeHead(200, { 'content-type': types[extname(path)] ?? 'application/octet-stream' })
          response.end(body)
        } catch { response.writeHead(404); response.end('missing') }
      })
      made.listen(0, '127.0.0.1', () => resolve(made))
    })
    base = `http://127.0.0.1:${(server.address() as { port: number }).port}`
    browser = await playwright()!.chromium.launch()
  }, 180_000)
  afterAll(async () => { await browser?.close(); server?.close(); if (root) rmSync(root, { recursive: true, force: true }) })

  for (const how of ['from disk', 'over http']) {
    const address = () => how === 'from disk' ? pathToFileURL(join(box, 'Documents', 'PDF', 'PDF.html')).href : `${base}/Documents/PDF/PDF.html`

    it(`holds every document and draws only the rows near the screen, ${how}`, async () => {
      const page = await browser.newPage({ viewport: { width: 1400, height: 900 } })
      const errors: string[] = []
      page.on('pageerror', (e: Error) => errors.push(String(e)))
      await page.goto(address())
      await page.locator('.docs .headline', { hasText: '2,000 documents' }).waitFor()
      expect(await page.locator('.drow').count()).toBeLessThan(80)
      const top = await page.locator('.drow').first().getAttribute('data-item')
      // the middle of the list: scrolled to, drawn, and still light
      await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight / 2))
      await page.waitForTimeout(400)
      const near = await page.locator('.drow').count()
      expect(near).toBeGreaterThan(10)
      expect(near).toBeLessThan(80)
      expect(await page.locator('.drow').first().getAttribute('data-item')).not.toBe(top)  // (other rows, not the same ones)
      // a category narrows the whole list, not just what is on the page, and its button says how many
      await page.evaluate(() => window.scrollTo(0, 0))
      const business = page.getByRole('button', { name: /^Business/ })
      const n = Number((await business.locator('.cnt').textContent())!.replace(/\D/g, ''))
      expect(n).toBeGreaterThan(100)
      await business.click()
      expect(await page.locator('.docs .headline').textContent()).toContain(`${n.toLocaleString()} documents`)
      expect(await page.locator('.drow').count()).toBeLessThan(80)
      const categories = await page.locator('.drow').evaluateAll((rows: HTMLElement[]) => [...new Set(rows.map(r => r.getAttribute('data-category')))])
      expect(categories).toEqual(['business'])
      expect(errors).toEqual([])
      await page.close()
    })
  }

  it('shows the first rows and their links when scripts are off', async () => {
    const context = await browser.newContext({ javaScriptEnabled: false })
    const page = await context.newPage()
    await page.goto(pathToFileURL(join(box, 'Documents', 'PDF', 'PDF.html')).href)
    expect(await page.locator('.drow').count()).toBe(60)
    expect(await page.locator('.drow a.open-document').first().getAttribute('href')).toMatch(/\.pdf$/)
    expect(await page.locator('.controls').isVisible()).toBe(false)  // (the filters wait for their script)
    await context.close()
  })

  it('reads the pieces through Caixa itself', async () => {
    const running = await startCaixa()
    try {
      expect((await running.rpc('box.open', { path: box })).ok).toBe(true)
      const page = await openCaixa(browser, running)
      await page.goto(`${running.base}/box/Documents/PDF/PDF.html`)
      await page.locator('.docs .headline', { hasText: '2,000 documents' }).waitFor()
      expect(await page.locator('.piece-problem').count()).toBe(0)
      expect(await page.locator('.drow').count()).toBeLessThan(80)
    } finally {
      await running.stop()
    }
  })
})
