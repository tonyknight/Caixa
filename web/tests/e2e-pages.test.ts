// Every page of a box, in every mode: from disk, served by Caixa, and served read-only. Each opens with
// no script error (a policy refusal is one); with scripts off each still has its first screen and its
// links reach files that exist.
import { existsSync, mkdtempSync, readdirSync, rmSync, statSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, relative, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest'
import { buildFullBox, canRun, openCaixa, playwright, startCaixa, type Running } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip
vi.setConfig({ testTimeout: 600_000, hookTimeout: 120_000 })

const pagesOf = (box: string): string[] => {
  const found: string[] = []
  const walk = (folder: string) => {
    for (const name of readdirSync(folder)) {
      if (name === '.caixa') continue
      const path = join(folder, name)
      if (statSync(path).isDirectory()) walk(path)
      else if (name.endsWith('.html')) found.push(relative(box, path).split('\\').join('/'))
    }
  }
  walk(box)
  return found.sort()
}

run('Every page, in every mode', () => {
  const work = mkdtempSync(join(tmpdir(), 'caixa-pages-'))
  let box: string
  let pages: string[]
  let writable: Running
  let readOnly: Running

  beforeAll(async () => {
    const maker = await startCaixa({ work })
    try { box = await buildFullBox(maker) } finally { await maker.stop() }
    pages = pagesOf(box)
    writable = await startCaixa({ work, args: ['--box', box] })
  }, 600_000)
  afterAll(async () => { await writable?.stop(); await readOnly?.stop(); rmSync(work, { recursive: true, force: true }) })

  it('has pages of every kind to check', () => {
    expect(pages).toContain('index.html')
    for (const part of ['People/Ana Costa/Ana Costa.html', 'Documents/PDF/PDF.html', '/Mail/']) {
      expect(pages.some(p => p.includes(part)), part).toBe(true)
    }
    expect(pages.some(p => /^Documents\/PDF\/\d{4}\/[^/]+\/[^/]+\.html$/.test(p)), 'no author page is drawn').toBe(false)  // (round two: the documents are rows on the PDF page)
    expect(pages.some(p => p.startsWith('Groups/')), 'a group page').toBe(true)
  })

  const scriptsOff = async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const context = await browser.newContext({ javaScriptEnabled: false })
      const page = await context.newPage()
      for (const path of pages) {
        await page.goto(pathToFileURL(join(box, path)).href)
        const text = (await page.locator('body').innerText()).trim()
        expect(text.length, `${path} has something to read`).toBeGreaterThan(60)
        const links: string[] = await page.locator('a[href]').evaluateAll((els: HTMLAnchorElement[]) => els.map(a => a.getAttribute('href') ?? ''))
        const own = links.filter(href => href && !/^(https?:|mailto:|#|javascript:)/i.test(href))
        const folder = resolve(box, path, '..')
        for (const href of own.slice(0, 60)) {
          const target = resolve(folder, decodeURIComponent(href.split('#')[0]!.split('?')[0]!))
          expect(existsSync(target), `${path} links to ${href}`).toBe(true)
        }
        if (path === 'index.html') {
          expect(await page.locator('#people .tile').count(), 'the first screen of identities').toBeGreaterThan(0)
          expect(await page.locator('.sidebar a[href^="#"]').count()).toBeGreaterThan(5)
        }
      }
    } finally {
      await browser.close()
    }
  }

  const check = async (address: (page: string) => string, running: Running | null) => {
    const browser = await playwright()!.chromium.launch()
    try {
      const context = await browser.newContext({ viewport: { width: 1280, height: 900 } })
      const page = await context.newPage()
      if (running) { await page.goto(running.link, { waitUntil: 'networkidle' }) }
      const problems: string[] = []
      page.on('pageerror', (error: Error) => problems.push(String(error)))
      page.on('console', (message: any) => { if (message.type() === 'error') problems.push(message.text()) })
      for (const path of pages) {
        problems.length = 0
        await page.goto(address(path), { waitUntil: 'load' })
        await page.waitForTimeout(250)
        expect(problems, path).toEqual([])
      }
    } finally {
      await browser.close()
    }
  }

  it('opens every page from disk with no script error', async () => {
    await check(path => pathToFileURL(join(box, path)).href, null)
  })
  it('opens every page served with no script error', async () => {
    await check(path => `${writable.base}/box/${path.split('/').map(encodeURIComponent).join('/')}`, writable)
  })
  it('shows every page with scripts off, and its links reach files that exist', async () => {
    await scriptsOff()
  })
  it('opens every page served read-only with no script error', async () => {
    await writable.stop()  // (one Caixa has a box open at a time)
    readOnly = await startCaixa({ work, args: ['--read-only', '--box', box] })
    await check(path => `${readOnly.base}/box/${path.split('/').map(encodeURIComponent).join('/')}`, readOnly)
  })
})
