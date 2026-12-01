// The Browse and Settings sections in a real browser, served by the real `caixa serve`, against the
// real worker: page, photo and links of an imported chat, the policy the pages are served under, and a
// setting that is saved and kept across a reload.
import { join } from 'node:path'
import { mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { pathToFileURL } from 'node:url'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { buildFixtures, canRun, openCaixa, playwright, shot, startCaixa, type Running } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip

run('Browse and Settings, in a browser', () => {
  let running: Running
  let box: string

  const finished = async (started: { ok: boolean; result?: any }) => {
    expect(started.ok, JSON.stringify(started)).toBe(true)
    const end = Date.now() + 120_000
    while (Date.now() < end) {
      const job = (await running.rpc('jobs.get', { job: started.result.id })).result
      if (['done', 'failed', 'cancelled'].includes(job.status)) { expect(job.status, job.error).toBe('done'); return job }
      await new Promise(resolve => setTimeout(resolve, 200))
    }
    throw new Error('the job did not finish')
  }
  const imported = async (collector: string, source: string) => finished(await running.rpc('import.start', { collector, source }))
  /** Mail comes in through the mail workflow: read, choose, import. */
  const mailed = async (mbox: string, senders: string[]) => {
    const read = await finished(await running.rpc('mail.read', { source: mbox, account: 'Gmail' }))
    const source = read.result.sources[0].source_id
    expect((await running.rpc('mail.choose', { source, addresses: senders })).ok).toBe(true)
    await finished(await running.rpc('mail.import', { source }))
  }

  beforeAll(async () => {
    running = await startCaixa()
    const fixtures = buildFixtures(mkdtempSync(join(tmpdir(), 'caixa-fixtures-')))
    box = join(running.work, 'Box')
    expect((await running.rpc('box.create', { path: box, name: 'Browse box', owner: 'Maria Costa' })).ok).toBe(true)
    await imported('whatsapp', join(fixtures.whatsapp!, 'WhatsApp Chat - Ana Costa', '_chat.txt'))
    await mailed(fixtures.mbox!, ['joao.costa@example.org', 'ana.costa@example.com'])
  }, 180_000)
  afterAll(async () => { await running?.stop() })

  it('shows a generated page with its photo and links, safely', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      await page.getByRole('navigation').getByRole('button', { name: 'Browse' }).click()

      // From the root to the page.
      await page.getByRole('button', { name: 'People/' }).click()
      await page.getByRole('button', { name: 'Ana Costa/' }).click()
      // a page opens in the box window, beside Caixa's, not in a frame inside it
      const [frame] = await Promise.all([page.waitForEvent('popup'), page.getByRole('button', { name: 'Open Ana Costa.html' }).click()])
      expect(decodeURIComponent(new URL(frame.url()).pathname)).toBe('/box/People/Ana Costa/Ana Costa.html')
      expect(new URL(frame.url()).search).toMatch(/^\?fresh=\d+$/)  // a fresh copy each time it is opened
      expect(await page.locator('iframe').count()).toBe(0)
      await page.getByText('Ana Costa.html is open in its own window.', { exact: false }).waitFor()
      // her page opens on her latest year (2025, a mail); the chat is 2024's: toggle that year on
      await frame.locator('.identity [data-year="2024"]').click()
      await frame.locator('.identity-entries').getByText('Que lindo! Buy two.').first().waitFor({ timeout: 30_000 })

      // Its photo comes from the box at its own address (the page's relative links work as they are).
      // (pictures load when scrolled to)
      const photo = frame.locator('.identity-entries .attachment img').first()
      await photo.waitFor({ state: 'attached' })
      await photo.evaluate((image: HTMLElement) => image.scrollIntoView({ block: 'center' }))
      await expect.poll(() => photo.evaluate((image: HTMLImageElement) => image.naturalWidth), { timeout: 30_000 }).toBeGreaterThan(0)
      expect(await photo.getAttribute('src')).toMatch(/^WhatsApp\//)
      expect(await photo.evaluate((image: HTMLImageElement) => image.src)).toMatch(/^http.*\/box\/People\/Ana%20Costa\/WhatsApp\//)

      // Clicking it shows it full size over the page (the one script Caixa lets a page run), and
      // Escape closes it.
      const errors: string[] = []
      frame.on('console', (message: any) => { if (message.type() === 'error') errors.push(message.text()) })
      await photo.click()
      const lightbox = frame.getByRole('dialog', { name: 'Picture' })
      await lightbox.waitFor({ timeout: 15_000 })
      expect(await lightbox.locator('img').getAttribute('src')).toMatch(/^http.*\/box\/People\/Ana%20Costa\/WhatsApp\//)
      await frame.keyboard.press('Escape')
      await lightbox.waitFor({ state: 'hidden', timeout: 15_000 })
      expect(errors.filter(text => /Content Security Policy|Refused to execute/i.test(text))).toEqual([])

      // The box's index page opens in the same box window, and links on to the person's page there.
      await page.getByRole('navigation', { name: 'Where you are' }).getByRole('button', { name: 'Box' }).click()
      await page.getByRole('button', { name: "Open the box's index page" }).click()
      const index = frame  // the same window, reused
      await expect.poll(() => new URL(index.url()).pathname).toBe('/box/index.html')
      // the dashboard's sidebar leads to everyone, and on to her one page: every source, every year
      await index.locator('.shell-nav a[data-section="all"]').click()
      await index.locator('.identities-tiles .tile', { hasText: 'Ana Costa' }).first().click()
      await index.getByRole('heading', { name: 'Ana Costa', level: 1 }).waitFor({ timeout: 30_000 })
      await index.locator('.identity [data-source="WhatsApp"]').waitFor()
      await index.locator('.identity [data-year="2024"]').click()
      await index.locator('.identity-entries').getByText('Que lindo! Buy two.').first().waitFor({ timeout: 30_000 })
      // and back to everyone
      await index.locator('.shell-nav a[data-section="all"]').click()
      await index.locator('.identities-tiles .tile').first().waitFor({ timeout: 30_000 })

      // Served under a policy that forbids scripts, and nothing outside the box can be asked for.
      const served = await page.context().request.get(`${running.base}/box/People/Ana%20Costa/Ana%20Costa.html`)
      expect(served.status()).toBe(200)
      expect(served.headers()['content-security-policy']).toContain("default-src 'none'")
      expect(served.headers()['x-content-type-options']).toBe('nosniff')
      for (const path of ['../outside', '.caixa/caixa.sqlite', '/etc/passwd']) {
        const refused = await page.context().request.get(`${running.base}/api/caixa/box?path=${encodeURIComponent(path)}`)
        expect([403, 404], path).toContain(refused.status())
      }
      const noCookie = await fetch(`${running.base}/box/index.html`)
      expect(noCookie.status).toBe(401) // owner-only, like every Caixa route
    } finally {
      await browser.close()
    }
  }, 180_000)

  it('shows a mail conversation over the person page, from the box and from disk', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      const errors: string[] = []
      page.on('console', (message: any) => { if (message.type() === 'error') errors.push(message.text()) })
      const check = async (address: string) => {
        await page.goto(address, { waitUntil: 'load' })
        const read = page.locator('a.read-conversation').first()
        await read.waitFor({ timeout: 30_000 })
        const target = await read.getAttribute('href')
        await read.click()
        const dialog = page.getByRole('dialog', { name: 'Conversation' })
        await dialog.waitFor({ timeout: 15_000 })
        const shown = dialog.locator('iframe')
        await expect.poll(async () => decodeURIComponent((await shown.getAttribute('src')) ?? '')).toContain(decodeURIComponent(target!).replace(/^(\.\.\/)+/, ''))
        // the conversation itself, drawn in the frame
        const inside = page.frameLocator('.conversation-overlay iframe')
        await inside.locator('article.card').first().waitFor({ timeout: 30_000 })
        expect(await dialog.getByRole('link', { name: 'Open in its own window' }).getAttribute('target')).toBe('_blank')
        await page.keyboard.press('Escape')
        await dialog.waitFor({ state: 'hidden', timeout: 15_000 })
        // and the cross closes it too
        await read.click()
        await dialog.waitFor()
        await dialog.getByRole('button', { name: 'Close' }).click()
        await dialog.waitFor({ state: 'hidden', timeout: 15_000 })
      }
      await check(`${running.base}/box/People/Ana%20Costa/Ana%20Costa.html`)
      await check(pathToFileURL(join(box, 'People', 'Ana Costa', 'Ana Costa.html')).href)
      expect(errors.filter(text => /Content Security Policy|Refused to (execute|frame|load)/i.test(text))).toEqual([])
    } finally {
      await browser.close()
    }
  }, 180_000)

  it('shows Mail by account, and an account by its labels', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      await page.goto(`${running.base}/box/index.html`, { waitUntil: 'load' })
      // the sidebar: Mail, and beneath it each account with its conversations
      const gmail = page.locator('.shell-nav a', { hasText: 'Gmail' }).first()
      await gmail.waitFor({ timeout: 30_000 })
      const badge = Number((await gmail.locator('.n').textContent())!.replace(/,/g, ''))
      await gmail.click()
      expect(await page.getByRole('heading', { level: 1 }).textContent()).toBe('Gmail')
      const shown = page.locator('.mail-rows .mail-row')
      await expect.poll(() => shown.count(), { timeout: 30_000 }).toBe(Math.min(badge, await shown.count() || badge))
      expect(await shown.count()).toBeGreaterThan(0)
      // a label shows only the conversations carrying it; All shows them all again
      const label = page.locator('.mail-labels [data-label]:not([data-label=""])').first()
      const name = (await label.getAttribute('data-label'))!
      await label.click()
      expect(await label.getAttribute('aria-pressed')).toBe('true')
      const labelled = await shown.count()
      expect(labelled).toBeGreaterThan(0)
      await shot(page, 'mail-accounts')
      expect(await page.locator('.shell-nav .sub-remove').count()).toBe(0)  // (accounts and labels are not deleted here)
      await page.locator('.mail-labels [data-label=""]').click()
      expect(await shown.count()).toBeGreaterThanOrEqual(labelled)
      expect(name.length).toBeGreaterThan(0)
    } finally {
      await browser.close()
    }
  }, 180_000)

  it('saves a setting and keeps it across a reload', async () => {
    const browser = await playwright()!.chromium.launch()
    try {
      const page = await openCaixa(browser, running)
      await page.getByRole('navigation').getByRole('button', { name: 'Settings' }).click()
      await page.getByText(`Location: ${box}`).waitFor()
      expect(await page.getByLabel('Who can see new items').inputValue()).toBe('private')
      await page.getByLabel('Who can see new items').selectOption('family')
      await page.getByRole('button', { name: 'Save settings' }).click()
      await page.getByText('Settings saved.').waitFor()
      expect((await running.rpc('settings.get')).result.values['privacy.default']).toBe('family')

      await page.reload({ waitUntil: 'networkidle' })
      await page.locator('[data-testid="caixa-page"]').waitFor()
      await page.getByRole('navigation').getByRole('button', { name: 'Settings' }).click()
      await expect.poll(() => page.getByLabel('Who can see new items').inputValue()).toBe('family')
    } finally {
      await browser.close()
    }
  }, 180_000)
})
