// The whole way through a box with photos and videos of the same people, in a real browser against the real worker: from its
// index to someone's page, a video of theirs, back to their page, a photo of theirs, and to the box again (Istanbul/QVideo, R19).
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { buildMixed, canRun, playwright, shot, startCaixa, type Running } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip

run('from the box to a video and back, in a browser', () => {
  let running: Running, reading: Running
  const work = mkdtempSync(join(tmpdir(), 'caixa-way-'))
  const box = join(work, 'Box')

  beforeAll(async () => {
    running = await startCaixa({ work })
    expect((await running.rpc('box.create', { path: box, name: 'Our box', owner: 'Maria Costa' })).ok).toBe(true)
    const started = await running.rpc('import.start', { collector: 'photos', source: buildMixed(join(work, 'phone')) })
    expect(started.ok, JSON.stringify(started)).toBe(true)
    let job
    for (let i = 0; i < 600; i++) {
      job = (await running.rpc('jobs.get', { job: started.result.id })).result
      if (!['queued', 'running'].includes(job.status)) break
      await new Promise(resolve => setTimeout(resolve, 100))
    }
    expect(job.status, JSON.stringify(job)).toBe('done')
    expect(job.result.warnings[0]).toBe('3 photos are in Photos, and 4 videos in Video/Home Videos.')
    reading = await startCaixa({ work, args: ['--read-only', '--box', box] })
  }, 180_000)
  afterAll(async () => { await reading?.stop(); await running?.stop(); rmSync(work, { recursive: true, force: true }) })

  it.each(['folder', 'served', 'read-only'] as const)('leads all the way round, and nothing is missing: %s', async (mode) => {
    const at = mode === 'folder' ? `${pathToFileURL(box).href}/` : `${(mode === 'served' ? running : reading).link.replace(/\/$/, '')}/box/`
    const browser = await playwright()!.chromium.launch()
    try {
      const context = await browser.newContext({ viewport: { width: 1360, height: 900 } })
      context.setDefaultTimeout(10_000)
      const wrong: string[] = []
      context.on('weberror', (error: any) => wrong.push(String(error.error())))
      context.on('console', (message: any) => { if (message.type() === 'error') wrong.push(message.text()) })
      context.on('requestfailed', (request: any) => { if (request.failure()?.errorText !== 'net::ERR_ABORTED') wrong.push(`${request.url()} ${request.failure()?.errorText}`) })
      context.on('response', (response: any) => { if (response.status() >= 400) wrong.push(`${response.status()} ${response.url()}`) })
      // A link to another of the box's pages may open beside this one, so that what plays goes on.
      const follow = async (from: any, link: any) => {
        if (await link.getAttribute('target') !== '_blank') { await link.click(); return from }
        return (await Promise.all([from.waitForEvent('popup'), link.click()]))[0]
      }
      const theirs = async (page: any) => {
        await page.locator('h1', { hasText: 'Ana Cruz' }).first().waitFor()
        expect(decodeURIComponent(page.url())).toContain('/People/Ana Cruz/Ana Cruz.html')
      }

      let page = await context.newPage()
      await page.goto(`${at}index.html`)
      await page.locator('nav.sidebar a[href="#all"]').first().click()
      page = await follow(page, page.locator('a.tile:visible', { hasText: 'Ana Cruz' }).first())
      await theirs(page)
      await shot(page, `way-person-${mode}`)
      page = await follow(page, page.locator('section.pictures[data-source="video"] a.video').first())
      await page.waitForFunction(() => (window as any).qvideo?.page?.store?.whole)
      await page.getByRole('heading', { name: 'lake', exact: true }).waitFor()
      await shot(page, `way-video-${mode}`)
      // Whoever is named below it: first their videos, and from there their page in the box.
      await page.locator('main a:visible', { hasText: /^Ana Cruz$/ }).first().click()
      await page.getByRole('heading', { name: 'Ana Cruz', exact: true }).waitFor()
      page = await follow(page, page.locator('a[href*="People/Ana%20Cruz/"]').first())
      await theirs(page)
      page = await follow(page, page.locator('a[href*="Photos/index.html#photo="]').first())
      await page.waitForFunction(() => (document.querySelector<HTMLImageElement>('.detail img')?.naturalWidth ?? 0) > 0)
      await shot(page, `way-photo-${mode}`)
      await page.keyboard.press('Escape')
      page = await follow(page, page.getByRole('link', { name: /Our box$/ }).first())
      await page.locator('.ov-source').first().waitFor()
      expect(page.url()).toMatch(/\/index\.html$/)
      expect(wrong, mode).toEqual([])
    } finally {
      await browser.close()
    }
  }, 60_000)
})
