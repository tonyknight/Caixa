// Videos in a box, in a real browser against the real worker: from the box to their page, to the audio of an artist and back,
// from the folder, served and read-only.
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { buildAudio, buildVideo, canRun, playwright, shot, startCaixa, type Running } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip

run('videos, in a browser', () => {
  let running: Running, reading: Running
  const work = mkdtempSync(join(tmpdir(), 'caixa-video-'))
  const box = join(work, 'Box')

  beforeAll(async () => {
    running = await startCaixa({ work })
    const vaults = buildVideo(join(work, 'made'))
    expect((await running.rpc('box.create', { path: box, name: 'Video box', owner: 'Maria Costa' })).ok).toBe(true)
    await finished(await running.rpc('import.start', { collector: 'audio', source: join(buildAudio(join(work, 'heard')), 'Songs') }))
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

  const LOOKS = [
    { mode: 'folder', look: { colorScheme: 'light', viewport: WIDE } },
    { mode: 'folder', look: { colorScheme: 'dark', viewport: { width: 420, height: 860 } } },
    { mode: 'served', look: { colorScheme: 'dark', viewport: WIDE } },
    { mode: 'read-only', look: { colorScheme: 'light', viewport: WIDE } },
  ] as const
  it.each(LOOKS)('goes from the box to an artist, to their music, back to their videos and to the box: $mode, $look.colorScheme, $look.viewport.width', async ({ mode, look }) => {
    await open(mode, 'index.html', look, async (page) => {
      const see = async (what: string) => {
        expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), `${what} is wider than the window`).toBeLessThanOrEqual(0)
        await shot(page, `video-${what}-${mode}-${look.colorScheme}`)
      }
      const heading = (on: any) => on.locator('h1', { hasText: 'The Paper Lanterns' }).first().waitFor()
      // (another page opens beside this one, so that what plays goes on)
      const beside = async (from: any, name: string) =>
        (await Promise.all([from.waitForEvent('popup'), from.getByRole('link', { name }).first().click()]))[0]
      await page.locator('.ov-source').first().waitFor()
      await see('index')
      await page.locator('.find-input').first().fill('paper lanterns')
      await page.locator('.find-results a[href*="Video/index.html"]').first().waitFor()
      await see('found')
      await page.locator('.find-results a[href*="Video/index.html"][href*="artist="]').first().click()
      await heading(page)
      await see('artist')
      const heard = await beside(page, 'The Paper Lanterns in Songs')
      await heading(heard)
      expect(heard.url()).toMatch(/Audio\/index\.html/)
      await shot(heard, `video-their-music-${mode}-${look.colorScheme}`)
      const seen = await beside(heard, 'The Paper Lanterns in Music Videos')
      await heading(seen)
      expect(seen.url()).toMatch(/Video\/index\.html/)
      await seen.getByRole('link', { name: /Video box$/ }).first().click()
      await seen.locator('.ov-source').first().waitFor()
    })
  }, 60_000)

  it.each(['folder', 'served', 'read-only'] as const)('finds artists, videos, people, subjects and days from the box, and every result leads to its own: %s', async (mode) => {
    await open(mode, 'index.html', { viewport: WIDE }, async (page) => {
      const found: string[] = []
      for (const word of ['a', 'e', 'i', 'o', 'n', 't', 's', 'b', 'r', 'h', 'm', 'l', 'j', '2']) {
        await page.locator('.find-input').first().fill(word)
        await page.waitForTimeout(250)
        found.push(...await page.locator('.find-results a[href*="Video/index.html"]').evaluateAll((all: HTMLAnchorElement[]) => all.map(one => one.href)))
      }
      const each = [...new Set(found)]
      for (const kind of ['artist=', 'video=', 'person=', 'tag=', 'day=']) expect(each.some(href => href.includes(kind)), kind).toBe(true)
      await page.goto(each[0]!)
      for (const href of each) {
        await page.evaluate((to: string) => { location.hash = new URL(to).hash }, href)
        // It is in its own vault, and says nowhere that it is not there.
        const vault = decodeURIComponent(/vault=([^&]*)/.exec(href)![1]!)
        await page.waitForFunction((name: string) => (window as any).qvideo?.page?.store?.whole && (window as any).qvideo.page.store.folder === name, vault)
        expect(await page.locator('main, body').first().innerText(), href).not.toMatch(/is not here|There is no vault/i)
      }
    })
  }, 90_000)

  it('asks once who or what a tag is, and keeps each answer', async () => {
    await open('served', 'index.html#names', { viewport: WIDE }, async (page) => {
      const row = (name: string) => page.locator('.names-grid .row', { has: page.locator('b', { hasText: new RegExp(`^${name}$`) }) })
      const waiting = async () => Number(await page.locator('.sidebar a[data-view="names"] .n').textContent())
      const lake = row('Lake House')
      await lake.waitFor()
      expect(await waiting()).toBe(3)
      expect(await lake.locator('.sub').first().textContent()).toMatch(/^\d videos?$/)
      expect(await lake.locator('.where').textContent()).toBe('Video')
      await page.waitForFunction(() => [...document.querySelectorAll<HTMLImageElement>('.names-grid img')].filter(image => image.naturalWidth > 0).length === 3)
      await shot(page, 'video-names')
      const [videos] = await Promise.all([page.waitForEvent('popup'), lake.getByRole('link', { name: 'See the videos' }).click()])
      await videos.locator('h1', { hasText: 'Lake House' }).first().waitFor()
      await videos.close()

      const answered = (name: string, text: string) => row(name).locator('.decision', { hasText: text }).waitFor()
      await lake.getByRole('button', { name: 'A subject' }).click()
      await answered('Lake House', 'Kept as a subject')
      expect(await waiting()).toBe(2)
      await lake.getByRole('button', { name: 'Undo' }).click()
      await lake.getByRole('button', { name: 'A subject' }).click()
      await answered('Lake House', 'Kept as a subject')
      await row('José Árbol').getByRole('button', { name: 'A new person' }).click()
      await answered('José Árbol', 'New identity: José Árbol')
      await row('Ana & Teo').locator('input').fill('maria')  // (the owner of the box is in videos, too)
      await row('Ana & Teo').locator('.options button', { hasText: 'Maria Costa' }).click()
      await answered('Ana & Teo', 'Linked to Maria Costa')
      expect(await waiting()).toBe(0)
      await shot(page, 'video-names-answered')
      await page.reload()
      await page.getByText('No names are waiting.').waitFor()
    })
    const names = (await running.rpc('identities.names', { source: 'video_tag', every: true })).result.names as { name: string; person: string | null; status: string }[]
    const said = Object.fromEntries(names.map(one => [one.name, one.person || one.status]))
    expect(said).toMatchObject({ 'Lake House': 'tag', 'José Árbol': 'José Árbol', 'Ana & Teo': 'Maria Costa' })
    // and the page of the videos has it so
    await open('served', 'Video/index.html#vault=Home%20Videos&person=Jos%C3%A9%20%C3%81rbol', { viewport: { width: 420, height: 860 } }, async (page) => {
      await page.locator('h1', { hasText: 'José Árbol' }).first().waitFor()
    })
  }, 60_000)

  const PAGES = [
    { mode: 'folder', look: { colorScheme: 'light', viewport: WIDE } },
    { mode: 'folder', look: { colorScheme: 'dark', viewport: { width: 420, height: 860 } } },
    { mode: 'served', look: { colorScheme: 'dark', viewport: WIDE } },
    { mode: 'read-only', look: { colorScheme: 'light', viewport: { width: 420, height: 860 } } },
  ] as const
  it.each(PAGES)('goes from the page of a person to their videos, to those of one day, and back: $mode, $look.colorScheme, $look.viewport.width', async ({ mode, look }) => {
    await open(mode, 'People/Ana%20Cruz/Ana%20Cruz.html', look, async (page) => {
      const row = page.locator('.pictures[data-source="video"]')
      await row.waitFor()
      await page.waitForFunction(() => [...document.querySelectorAll<HTMLImageElement>('.pictures img')].filter(image => image.naturalWidth > 0).length > 3)
      expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0)
      await shot(page, `video-person-${mode}-${look.colorScheme}-${look.viewport.width}`)
      const own = page.url()
      /** How many videos the page says that it shows. */
      const videos = async () => { await ready(page); return Number(/(\d+) videos?/.exec(await page.locator('main').innerText())![1]) }

      // all of them, on the page that plays them, and from there to their own page again
      await row.getByRole('link', { name: /See all \d+ videos/ }).click()
      await page.locator('h1', { hasText: 'Ana Cruz' }).first().waitFor()
      expect(page.url()).toMatch(/Video\/index\.html#vault=Home%20Videos&person=Ana%20Cruz/)
      const all = await videos()
      const [again] = await Promise.all([page.waitForEvent('popup'), page.locator('.elsewhere a').first().click()])
      await again.locator('.pictures[data-source="video"]').waitFor()
      expect(again.url()).toBe(own)
      await again.close()

      // the videos of one day
      await page.goto(own)
      const day = page.locator('article[data-source="video"][data-date="2004-07-04"]').first().locator('a.out')
      const said = Number(/^\d+/.exec((await day.textContent())!)![0])
      await day.click()
      expect(await videos()).toBe(said)
      expect(said).toBeLessThan(all)
      // one video, which plays
      await page.goto(own)
      await row.locator('.row a').first().click()
      await page.waitForFunction(() => location.hash.includes('video=') && document.querySelector('video'))
    })
  }, 60_000)

  it('lists the vaults in Settings, and scans one', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await browser.newPage({ viewport: { width: 1280, height: 1000 } })
      page.setDefaultTimeout(8_000)
      await page.goto(running.link)
      await page.getByRole('button', { name: 'Settings', exact: true }).or(page.getByRole('link', { name: 'Settings', exact: true })).first().click()
      const card = page.getByRole('region', { name: 'Video', exact: true })
      const home = card.getByRole('group', { name: 'Home Videos' })
      await home.getByText(/^Home videos: \d+ videos, .*\. [\d.,]+ (KB|MB)$/).waitFor()
      await card.getByRole('group', { name: 'Music Videos' }).getByRole('button', { name: 'Look up artists Music Videos' }).waitFor()
      expect(await home.getByRole('button').allTextContents()).toEqual(['Scan', 'Rebuild the database'])
      await card.scrollIntoViewIfNeeded()
      await shot(page, 'video-settings')
      await home.getByRole('button', { name: 'Scan Home Videos' }).click()
      await page.getByRole('link', { name: 'Jobs', exact: true }).or(page.getByRole('button', { name: 'Jobs', exact: true })).first().click()
      await page.getByText('Videos scanned').first().waitFor()
      await page.waitForFunction(() => /Videos scanned/.test(document.body.innerText) && !/Running/.test(document.body.innerText))
      await shot(page, 'video-jobs')
    } finally {
      await browser.close()
    }
  }, 60_000)
})
