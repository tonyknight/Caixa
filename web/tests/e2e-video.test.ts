// Videos in a box, in a real browser against the real worker: their page from the folder, served and read-only.
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { buildVideo, canRun, playwright, shot, startCaixa, type Running } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip

run('videos, in a browser', () => {
  let running: Running, reading: Running
  const work = mkdtempSync(join(tmpdir(), 'caixa-video-'))
  const box = join(work, 'Box')

  beforeAll(async () => {
    running = await startCaixa({ work })
    const vaults = buildVideo(join(work, 'made'))
    expect((await running.rpc('box.create', { path: box, name: 'Video box', owner: 'Maria Costa' })).ok).toBe(true)
    await finished(await running.rpc('import.start', { collector: 'video', source: vaults }))
    reading = await startCaixa({ work, args: ['--read-only', '--box', box] })
  }, 180_000)
  afterAll(async () => { await reading?.stop(); await running?.stop(); rmSync(work, { recursive: true, force: true }) })

  async function finished(started: { ok: boolean; result?: any }) {
    expect(started.ok, JSON.stringify(started)).toBe(true)
    let job
    for (let i = 0; i < 600; i++) {
      job = (await running.rpc('jobs.get', { job: started.result.id })).result
      if (!['queued', 'running'].includes(job.status)) break
      await new Promise(resolve => setTimeout(resolve, 100))
    }
    expect(job.status, JSON.stringify(job)).toBe('done')
  }

  type Mode = 'folder' | 'served' | 'read-only'
  const address = (mode: Mode) => mode === 'folder' ? `${pathToFileURL(box).href}/` : `${(mode === 'served' ? running : reading).link.replace(/\/$/, '')}/box/`

  /** Open a page of the box, and note everything the browser refuses or cannot do. */
  async function open(mode: Mode, at: string, look: object, work: (page: any) => Promise<void>) {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await browser.newPage(look)
      page.setDefaultTimeout(8_000)
      const wrong: string[] = []
      page.on('pageerror', (error: Error) => wrong.push(String(error)))
      page.on('console', (message: any) => { if (message.type() === 'error') wrong.push(message.text()) })
      page.on('requestfailed', (request: any) => { if (request.failure()?.errorText !== 'net::ERR_ABORTED') wrong.push(`${request.url()} ${request.failure()?.errorText}`) })
      page.on('response', (response: any) => { if (response.status() >= 400) wrong.push(`${response.status()} ${response.url()}`) })
      await page.goto(address(mode) + at)
      await work(page)
      expect(wrong, mode).toEqual([])
    } finally {
      await browser.close()
    }
  }
  const ready = (page: any) => page.waitForFunction(() => (window as any).qvideo?.page?.store?.whole)

  const WIDE = { width: 1360, height: 900 }
  it.each(['folder', 'served', 'read-only'] as const)('plays them on their page, and keeps a star where one may be kept: %s', async (mode) => {
    await open(mode, 'Video/index.html#view=videos&vault=Home%20Videos', { viewport: WIDE }, async (page) => {
      await ready(page)
      expect(await page.evaluate(() => (window as any).qvideo.served || 'folder')).toBe(({ 'folder': 'folder', 'served': 'changes', 'read-only': 'read-only' } as const)[mode])
      await page.waitForFunction(() => [...document.querySelectorAll<HTMLImageElement>('.clip img')].filter(image => image.naturalWidth > 0).length > 3)
      await page.locator('.clip a', { hasText: 'notes' }).click()
      await page.waitForFunction(() => (window as any).qvideo.page.player.time > 0.1)
      await shot(page, `video-player-${mode}`)
      if (mode !== 'read-only') {
        await page.keyboard.press('4')
        await page.waitForTimeout(1200)
      }
    })
    if (mode === 'served') await open('read-only', 'Video/index.html#view=videos&vault=Home%20Videos', { viewport: WIDE }, async (page) => {
      await ready(page)
      const stars = await page.evaluate(() => [...(window as any).qvideo.page.store.stars])
      expect(stars.filter((one: number) => one === 4)).toHaveLength(1)
    })
  }, 60_000)
})
