// Audio in a box, in a real browser against the real worker: from the box to the player, to an artist, an album and a song,
// and back; from the folder, served and read-only; and the vaults in Settings.
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { buildAudio, canRun, openCaixa, playwright, shot, startCaixa, type Running } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip

run('audio, in a browser', () => {
  let running: Running, reading: Running
  const work = mkdtempSync(join(tmpdir(), 'caixa-audio-'))
  const box = join(work, 'Box')

  beforeAll(async () => {
    running = await startCaixa({ work })
    const vaults = buildAudio(join(work, 'made'))
    expect((await running.rpc('box.create', { path: box, name: 'Audio box', owner: 'Maria Costa' })).ok).toBe(true)
    await finished(await running.rpc('import.start', { collector: 'audio', source: vaults }))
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
      page.setDefaultTimeout(15_000)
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

  /** Go to a link or button by keyboard alone, and press it: Tab until it has the focus, which has to show. */
  async function tabTo(page: any, name: RegExp, most = 90) {
    for (let i = 0; i < most; i++) {
      await page.keyboard.press('Tab')
      const at = await page.evaluate(() => {
        const one = document.activeElement as HTMLElement
        const area = one.getBoundingClientRect(), style = getComputedStyle(one)
        return { name: (one.getAttribute('aria-label') || one.textContent || '').replace(/\s+/g, ' ').trim(),
          seen: area.width > 0 && area.height > 0 && (style.outlineStyle !== 'none' || style.boxShadow !== 'none') }
      })
      if (!name.test(at.name)) continue
      expect(at.seen, `the focus on ${at.name}`).toBe(true)
      await page.keyboard.press('Enter')
      return
    }
    throw new Error(`Tab never came to ${name}`)
  }
  const heading = (page: any, title: string) => page.locator('.middle h1', { hasText: title }).first().waitFor()

  const WIDE = { width: 1360, height: 900 }, NARROW = { width: 420, height: 860 }
  const MODES: { mode: Mode; look: { colorScheme: string; viewport: typeof WIDE } }[] = [
    { mode: 'folder', look: { colorScheme: 'light', viewport: WIDE } },
    { mode: 'folder', look: { colorScheme: 'dark', viewport: NARROW } },
    { mode: 'served', look: { colorScheme: 'dark', viewport: WIDE } },
    { mode: 'served', look: { colorScheme: 'light', viewport: NARROW } },
    { mode: 'read-only', look: { colorScheme: 'light', viewport: WIDE } },
  ]
  it.each(MODES)('goes the whole way and back by keyboard alone: $mode, $look.colorScheme, $look.viewport.width', async ({ mode, look }) => {
    await open(mode, 'index.html', look, async (page) => {
      const see = async (what: string) => {
        expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), `${what} is wider than the window`).toBeLessThanOrEqual(0)
        await shot(page, `audio-${what}-${mode}-${look.colorScheme}`)
      }
      await page.locator('.ov-source').first().waitFor()
      await see('index')
      await tabTo(page, /^Songs/)
      await page.waitForURL(/Audio\/index\.html#vault=Songs/)
      await page.waitForFunction(() => (window as any).qaudio?.page?.stores?.length === 2)
      expect(await page.evaluate(() => (window as any).qaudio.served || 'folder')).toBe(({ 'folder': 'folder', 'served': 'changes', 'read-only': 'read-only' } as const)[mode])
      await see('player')
      // An artist, found by typing; an album of theirs; and a song of it, which plays.
      await page.keyboard.press('/')
      await page.keyboard.type('paper lanterns', { delay: 10 })
      await page.locator('.suggestions [role=option]').first().waitFor()
      await page.keyboard.press('Enter')
      await heading(page, 'The Paper Lanterns')
      await see('artist')
      await tabTo(page, /^Night Ferry/)
      await heading(page, 'Night Ferry')
      await page.waitForFunction(() => [...document.querySelectorAll<HTMLImageElement>('.about img')].some(image => image.naturalWidth > 0))
      await see('album')
      await tabTo(page, /^Play$/)
      await page.waitForFunction(() => { const { player, queue } = (window as any).qaudio.page; return player.time > 0 || queue.at > 0 })
      await page.waitForFunction(() => !(window as any).qaudio.page.player.playing) // (these songs are short; while one plays, the way back opens a window of its own)
      await tabTo(page, /Audio box$/)
      await page.waitForURL(/\/index\.html$/)
      await page.locator('.ov-source').first().waitFor()
    })
  }, 90_000)

  it.each(['folder', 'served', 'read-only'] as const)('finds artists, albums, songs, shows and episodes from the box, and every result leads to its own: %s', async (mode) => {
    await open(mode, 'index.html', { viewport: WIDE }, async (page) => {
      const found: Record<string, string>[] = []
      for (const word of ['a', 'e', 'i', 'o', 'n', 't', 's', 'b', 'r', 'h']) {
        await page.locator('.find-input').first().fill(word)
        await page.waitForTimeout(250)
        found.push(...await page.locator('.find-results a[href*="Audio/index.html"]').evaluateAll((all: HTMLAnchorElement[]) =>
          all.map(one => ({ name: (one.querySelector('.find-name, b, strong') ?? one).textContent!.trim(), href: one.href }))))
      }
      const each = [...new Map(found.map(one => [one['href']!, one['name']!])).entries()]
      for (const kind of ['artist=', 'album=', 'recording=']) expect(each.some(([href]) => href.includes(kind)), kind).toBe(true)
      expect(each.length).toBeGreaterThan(15)
      await page.goto(each[0]![0])
      for (const [href, name] of each) {
        await page.evaluate((to: string) => { location.hash = new URL(to).hash }, href)
        const song = href.includes('recording=')
        await page.waitForFunction(([title, one]: [string, boolean]) => {
          const heads = [...document.querySelectorAll('.middle h1, .details h1, .details h2')].map(head => head.textContent!)
          return one ? document.querySelector('[aria-selected=true], .details, .song.now, .song.chosen') : heads.some(head => title.includes(head.trim()) && head.trim())
        }, [name, song]).catch(() => { throw new Error(`${href} does not show ${name}`) })
      }
    })
  }, 120_000)

  it('lists the vaults in Settings, and scans one', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      await page.getByRole('button', { name: 'Settings', exact: true }).or(page.getByRole('link', { name: 'Settings', exact: true })).first().click()
      const card = page.getByRole('region', { name: 'Audio', exact: true })
      await card.getByText(/^Music: 6 artists, 8 albums, 28 songs/).waitFor()
      await card.getByText(/^Spoken word: /).waitFor()
      await card.scrollIntoViewIfNeeded()
      await shot(page, 'audio-settings')
      expect(await card.getByRole('button', { name: 'Look up artists and albums Songs' }).isDisabled()).toBe(true) // (this vault asks nobody)
      const before = (await running.rpc('jobs.list')).result.length
      await card.getByRole('button', { name: 'Scan Songs' }).click()
      await expect.poll(async () => { const jobs = (await running.rpc('jobs.list')).result; return jobs.length > before && jobs[0].status }, { timeout: 30_000 }).toBe('done')
      expect((await running.rpc('jobs.list')).result[0].result.audio).toEqual({ added: 0, changed: 0, moved: 0, missing: 0, found: 0 })
    } finally {
      await browser.close()
    }
  }, 60_000)

  it('has a name for every control', async () => {
    for (const at of ['index.html', 'Audio/index.html#vault=Songs']) await open('served', at, { viewport: WIDE }, async (page) => {
      await page.waitForLoadState('networkidle')
      await page.waitForTimeout(300)
      const session = await page.context().newCDPSession(page)
      const { nodes } = await session.send('Accessibility.getFullAXTree')
      const nameless = nodes.filter((node: any) => !node.ignored && !['RootWebArea', 'main'].includes(node.role.value) && !node.name?.value.trim()
        && (node.role.value === 'image' || node.properties?.some((one: any) => one.name === 'focusable' && one.value.value)))
      expect(nameless.map((node: any) => node.role.value), at).toEqual([])
    })
  }, 60_000)
})
