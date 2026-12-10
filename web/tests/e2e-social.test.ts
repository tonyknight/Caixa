// The Social pages in a real browser, opened straight from the box's folder (Social, tickets
// 20261210-10 onwards): the Posts page's years, its data pieces, a post's own link, the lightbox.
import { execFileSync } from 'node:child_process'
import { existsSync, mkdtempSync, readFileSync, readdirSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, relative, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest'
import { canRun, openCaixa, playwright, repository, startCaixa, type Running } from './e2e-support.ts'

const run = playwright() ? describe : describe.skip
vi.setConfig({ testTimeout: 300_000, hookTimeout: 600_000 })

/** A box of the social family: Facebook and Instagram imported (no messages), the Posts and Photos
 *  pages drawn with a first screen of three posts and five pictures, so the rest are data pieces.
 *  Returns the box's folder. */
function buildSocialBox(into: string): string {
  const code = [
    'import sys',
    "sys.path[:0] = ['tests/fixtures', 'tools/chattr/tests']",
    'from pathlib import Path',
    'from social_family import build_social_family',
    'from caixa.box import Box',
    'from caixa.collectors.social import Facebook, Instagram',
    'from caixa.social import pages',
    'base = Path(sys.argv[1])',
    "family = build_social_family(base / 'family')",
    "box = Box.create(base / 'Box', name='Social box')",
    "Facebook().run(box, family.facebook, {'import_messages': False, 'workers': 2}, lambda step: None)",
    "Instagram().run(box, family.instagram, {'import_messages': False, 'workers': 2}, lambda step: None)",
    'pages.FIRST_SCREEN = 3',
    'pages.FIRST_PICTURES = 5',
    'pages.draw_social(box)',
    'print(box.root)',
  ].join('\n')
  return execFileSync('python', ['-c', code, into], { cwd: repository, encoding: 'utf8' }).trim().split('\n').pop()!
}

run('The Social pages, from disk', () => {
  let box: string
  let browser: any

  beforeAll(async () => {
    box = buildSocialBox(mkdtempSync(join(tmpdir(), 'caixa-social-')))
    browser = await playwright()!.chromium.launch()
  }, 240_000)
  afterAll(async () => { await browser?.close() })

  async function open(path: string): Promise<{ page: any; errors: string[] }> {
    const page = await browser.newPage({ viewport: { width: 1280, height: 900 } })
    const errors: string[] = []
    page.on('pageerror', (error: Error) => errors.push(error.message))
    page.on('console', (message: any) => { if (message.type() === 'error') errors.push(message.text()) })
    const [file, anchor] = path.split('#')
    await page.goto(pathToFileURL(join(box, file)).href + (anchor ? `#${anchor}` : ''))
    return { page, errors }
  }

  const visible = (page: any) => page.locator('article.post:visible').count()

  it('shows every post once the pieces are in, and one year at a time', async () => {
    const { page, errors } = await open('Social/Facebook/Posts/Posts.html')
    await page.waitForFunction(() => document.querySelectorAll('article.post').length === 7)
    expect(await page.locator('.years-bar').isVisible()).toBe(true)
    await page.locator('.years-bar [data-year="2018"]').click()
    expect(await visible(page)).toBe(1)
    expect(await page.locator('.years-bar [data-year="2018"]').getAttribute('aria-pressed')).toBe('true')
    expect(await page.locator('.headline').textContent()).toContain('2018')
    await page.locator('.heatgrid .c[data-year="2016"]').first().click()
    expect(await visible(page)).toBe(1)
    expect(await page.locator('article.post:visible').getAttribute('data-year')).toBe('2016')
    await page.locator('.years-bar [data-year="all"]').click()
    expect(await visible(page)).toBe(7)
    expect(errors).toEqual([])
  })

  it('opens a picture full size, and closes it', async () => {
    const { page, errors } = await open('Social/Facebook/Posts/Posts.html')
    await page.locator('.attachment a > img').first().click()
    expect(await page.locator('.lightbox.open').isVisible()).toBe(true)
    await page.keyboard.press('Escape')
    expect(await page.locator('.lightbox.open').count()).toBe(0)
    expect(errors).toEqual([])
  })

  it('reaches a post by its own link when it is in a piece', async () => {
    const html = readFileSync(join(box, 'Social', 'Facebook', 'Posts', '.data', 'posts-1.js'), 'utf8')
    const anchor = [...html.matchAll(/id=\\"(post-[\w-]+)\\"/g)].pop()![1]  // the oldest post
    const page = await browser.newPage({ viewport: { width: 1280, height: 900 } })
    const errors: string[] = []
    page.on('pageerror', (error: Error) => errors.push(error.message))
    await page.goto(pathToFileURL(join(box, 'Social', 'Facebook', 'Posts', 'Posts.html')).href + '#' + anchor)
    const post = page.locator(`#${anchor}`)
    await post.waitFor()
    await page.waitForFunction((id: string) => {
      const box = document.getElementById(id)!.getBoundingClientRect()
      return box.top >= 0 && box.top < window.innerHeight
    }, anchor)
    expect(errors).toEqual([])
  })

  it('shows one album from its link, every picture with All, and the lightbox stays in the album', async () => {
    const first = await open('Social/Facebook/Photos/Photos.html')
    await first.page.waitForFunction(() => document.querySelectorAll('.grid .attachment').length === 13)
    const album = await first.page.locator('.albums-bar .pill', { hasText: 'João' }).getAttribute('data-album')
    const { page, errors } = await open(`Social/Facebook/Photos/Photos.html#album-${album}`)
    await page.waitForFunction(() => document.querySelectorAll('.grid .attachment').length === 3)
    expect(await page.locator(`.albums-bar [data-album="${album}"]`).getAttribute('aria-pressed')).toBe('true')
    expect(await page.locator('.headline').textContent()).toContain('3 pictures')
    await page.locator('.grid .attachment a > img').first().click()
    await page.keyboard.press('ArrowRight')
    await page.keyboard.press('ArrowRight')
    expect(await page.locator('.lightbox .lb-next').isDisabled()).toBe(true)  // the third of three
    await page.keyboard.press('Escape')
    await page.locator('.albums-bar [data-album="all"]').click()
    expect(await page.locator('.grid .attachment').count()).toBe(13)
    expect(page.url()).not.toContain('#album-')
    // a link to another album on the same page, as a left bar entry is (this box has no left bar: no messages)
    const timeline = await page.locator('.albums-bar .pill', { hasText: 'Timeline' }).getAttribute('data-album')
    await page.evaluate((key: string) => { location.hash = `album-${key}` }, timeline)
    await page.waitForFunction(() => document.querySelectorAll('.grid .attachment').length === 3)
    expect(await page.locator('.headline').textContent()).toContain('Timeline')
    expect(errors).toEqual([])
  })

  it('plays the videos in the page', async () => {
    const { page, errors } = await open('Social/Facebook/Videos/Videos.html')
    expect(await page.locator('video').count()).toBe(2)
    expect(errors).toEqual([])
  })

  it('filters the friends, and offers no tool from disk', async () => {
    const { page, errors } = await open('Social/Facebook/Friends.html')
    expect(await page.locator('.people-filters').isVisible()).toBe(true)
    await page.locator('.people-filters [data-filter="pending"]').click()
    expect(await page.locator('.tile.friend:visible').count()).toBe(5)  // (no messages, no identities: all wait)
    await page.locator('.people-filters [data-filter="matched"]').click()
    expect(await page.locator('.tile.friend:visible').count()).toBe(0)
    expect(await page.locator('.tile.friend input').count()).toBe(0)
    expect(await page.locator('.tile.friend[draggable="true"]').count()).toBe(0)
    expect(errors).toEqual([])
  })
})

/** The social family's exports, built into a new folder; returns {facebook, instagram}. */
function buildSocialFamily(into: string): { facebook: string; instagram: string } {
  const code = [
    'import json, sys',
    "sys.path[:0] = ['tests/fixtures', 'tools/chattr/tests']",
    'from pathlib import Path',
    'from social_family import build_social_family',
    'family = build_social_family(Path(sys.argv[1]))',
    "print(json.dumps({'facebook': str(family.facebook), 'instagram': str(family.instagram)}))",
  ].join('\n')
  return JSON.parse(execFileSync('python', ['-c', code, into], { cwd: repository, encoding: 'utf8' }).trim().split('\n').pop()!)
}

const served = canRun && playwright() ? describe : describe.skip

served('Friends, served by Caixa', () => {
  let running: Running
  let browser: any

  const finished = async (started: { ok: boolean; result?: any }) => {
    expect(started.ok, JSON.stringify(started)).toBe(true)
    const end = Date.now() + 240_000
    while (Date.now() < end) {
      const listed = (await running.rpc('jobs.list', { limit: 20 })).result
      const jobs = Array.isArray(listed) ? listed : listed.jobs
      if (jobs.every((job: any) => !['queued', 'running'].includes(job.status))) {
        const job = jobs.find((j: any) => j.id === started.result.id)
        expect(job.status, job.error).toBe('done')
        return
      }
      await new Promise(resolve => setTimeout(resolve, 300))
    }
    throw new Error('the job did not finish')
  }

  beforeAll(async () => {
    running = await startCaixa()
    const family = buildSocialFamily(mkdtempSync(join(tmpdir(), 'caixa-social-family-')))
    const fixtures = JSON.parse(execFileSync('python', ['-c', [
      'import json, sys', "sys.path.insert(0, 'tools/chattr/tests')", 'from pathlib import Path',
      'from fixtures import build_all', "print(json.dumps({k: str(v) for k, v in build_all(Path(sys.argv[1])).paths.items()}))",
    ].join('\n'), mkdtempSync(join(tmpdir(), 'caixa-family-'))], { cwd: repository, encoding: 'utf8' }).trim().split('\n').pop()!)
    expect((await running.rpc('box.create', { path: join(running.work, 'Box'), name: 'Social box', owner: 'Maria Costa' })).ok).toBe(true)
    await finished(await running.rpc('import.start', { collector: 'whatsapp', source: join(fixtures.whatsapp, 'WhatsApp Chat - Ana Costa', '_chat.txt') }))
    await finished(await running.rpc('import.start', { collector: 'facebook', source: family.facebook, options: { import_messages: false } }))
    browser = await playwright()!.chromium.launch()
  }, 300_000)
  afterAll(async () => { await browser?.close(); await running?.stop() })

  it('matches a friend by typing a name, and makes another an identity by dragging it onto Family', async () => {
    const page = await openCaixa(browser, running)
    const errors: string[] = []
    page.on('pageerror', (error: Error) => errors.push(error.message))
    await page.goto(`${running.base}/box/Social/Facebook/Friends.html`, { waitUntil: 'networkidle' })
    const beatriz = page.locator('.tile.friend[data-name="Beatriz Lima"]')
    await beatriz.locator('input.match').fill('Ana Costa')
    await beatriz.locator('input.match').press('Enter')
    await page.waitForFunction(() => document.querySelector('.tile.friend[data-name="Beatriz Lima"]')!.getAttribute('data-status') === 'matched')
    expect(await beatriz.locator('.identity').textContent()).toBe('Ana Costa')
    const friends = (await running.rpc('identities.names', { source: 'friend', every: true })).result.names
    expect(friends.find((n: any) => n.name === 'Beatriz Lima').person).toBe('Ana Costa')

    const carlos = page.locator('.tile.friend[data-name="Carlos Mendes"]')
    expect(await carlos.getAttribute('draggable')).toBe('true')
    await carlos.dragTo(page.locator('.sidebar a[data-category="family"]').first())
    await page.waitForFunction(() => document.querySelector('.tile.friend[data-name="Carlos Mendes"]')!.getAttribute('data-status') === 'matched')
    const people = (await running.rpc('people.list', {})).result.people
    expect(people.find((p: any) => p.name === 'Carlos Mendes').category).toBe('family')
    expect(errors).toEqual([])
  })
})

served('Every Social page, in every mode', () => {
  const work = mkdtempSync(join(tmpdir(), 'caixa-social-pages-'))
  let box: string
  let pages: string[]
  let writable: Running | undefined
  let readOnly: Running | undefined

  const finished = async (running: Running, started: { ok: boolean; result?: any }) => {
    expect(started.ok, JSON.stringify(started)).toBe(true)
    const end = Date.now() + 300_000
    while (Date.now() < end) {
      const listed = (await running.rpc('jobs.list', { limit: 20 })).result
      const jobs = Array.isArray(listed) ? listed : listed.jobs
      if (jobs.every((job: any) => !['queued', 'running'].includes(job.status))) {
        const job = jobs.find((j: any) => j.id === started.result.id)
        expect(job.status, job.error).toBe('done')
        return
      }
      await new Promise(resolve => setTimeout(resolve, 300))
    }
    throw new Error('the job did not finish')
  }

  beforeAll(async () => {
    const family = buildSocialFamily(mkdtempSync(join(tmpdir(), 'caixa-social-family-')))
    const fixtures = JSON.parse(execFileSync('python', ['-c', [
      'import json, sys', "sys.path.insert(0, 'tools/chattr/tests')", 'from pathlib import Path',
      'from fixtures import build_all', "print(json.dumps({k: str(v) for k, v in build_all(Path(sys.argv[1])).paths.items()}))",
    ].join('\n'), mkdtempSync(join(tmpdir(), 'caixa-family-'))], { cwd: repository, encoding: 'utf8' }).trim().split('\n').pop()!)
    const maker = await startCaixa({ work })
    try {
      box = join(work, 'Box')
      expect((await maker.rpc('box.create', { path: box, name: 'Social box', owner: 'Maria Costa' })).ok).toBe(true)
      await finished(maker, await maker.rpc('import.start', { collector: 'whatsapp', source: join(fixtures.whatsapp, 'WhatsApp Chat - Ana Costa', '_chat.txt') }))
      await finished(maker, await maker.rpc('import.start', { collector: 'facebook', source: family.facebook }))
      await finished(maker, await maker.rpc('import.start', { collector: 'instagram', source: family.instagram }))
    } finally { await maker.stop() }
    const walk = (folder: string): string[] => readdirSync(folder, { withFileTypes: true }).flatMap(entry =>
      entry.isDirectory() ? (entry.name.startsWith('.') ? [] : walk(join(folder, entry.name)))
        : entry.name.endsWith('.html') ? [relative(box, join(folder, entry.name)).split('\\').join('/')] : [])
    pages = [...walk(join(box, 'Social')), 'index.html', 'People/Ana Costa/Ana Costa.html']
    writable = await startCaixa({ work, args: ['--box', box] })
  }, 600_000)
  afterAll(async () => { await writable?.stop(); await readOnly?.stop(); rmSync(work, { recursive: true, force: true }) })

  it('has every Social page to check', () => {
    for (const page of ['Facebook/Facebook.html', 'Facebook/Posts/Posts.html', 'Facebook/Photos/Photos.html', 'Facebook/Videos/Videos.html',
      'Facebook/Friends.html', 'Instagram/Instagram.html', 'Instagram/Posts/Posts.html', 'Instagram/Photos/Photos.html',
      'Instagram/Videos/Videos.html', 'Instagram/Followers.html']) {
      expect(pages, page).toContain(`Social/${page}`)
    }
  })

  const check = async (address: (page: string) => string, running: Running | null, tools: boolean) => {
    const context = await browser.newContext({ viewport: { width: 1280, height: 900 } })
    const page = await context.newPage()
    try {
      if (running) await page.goto(running.link, { waitUntil: 'networkidle' })
      const problems: string[] = []
      page.on('pageerror', (error: Error) => problems.push(String(error)))
      page.on('console', (message: any) => { if (message.type() === 'error') problems.push(message.text()) })
      for (const path of pages) {
        problems.length = 0
        await page.goto(address(path), { waitUntil: 'networkidle' })
        await page.waitForTimeout(200)
        expect(problems, path).toEqual([])
        if (/Social\/[^/]+\/(Friends|Followers)\.html$/.test(path)) {
          expect(await page.locator('.tile.friend input.match').count() > 0, `${path}: the tools`).toBe(tools)
        }
      }
    } finally { await context.close() }
  }

  let browser: any
  beforeAll(async () => { browser = await playwright()!.chromium.launch() })
  afterAll(async () => { await browser?.close() })

  const served = (running: Running) => (path: string) => `${running.base}/box/${path.split('/').map(encodeURIComponent).join('/')}`

  it('opens every page from disk with no script error, and no tool', async () => {
    await check(path => pathToFileURL(join(box, path)).href, null, false)
  })
  it('opens every page served with no script error, the tools there', async () => {
    await check(served(writable!), writable!, true)
  })
  it('shows every page with scripts off, and its links reach files that exist', async () => {
    const context = await browser.newContext({ javaScriptEnabled: false })
    const page = await context.newPage()
    try {
      for (const path of pages) {
        await page.goto(pathToFileURL(join(box, path)).href)
        expect((await page.locator('body').innerText()).trim().length, `${path} has something to read`).toBeGreaterThan(60)
        const links: string[] = await page.locator('a[href], img[src], video[src]').evaluateAll((els: any[]) =>
          els.map(e => e.getAttribute('href') ?? e.getAttribute('src') ?? ''))
        const folder = resolve(box, path, '..')
        for (const href of links.filter(h => h && !/^(https?:|mailto:|#|javascript:)/i.test(h))) {
          expect(existsSync(resolve(folder, decodeURIComponent(href.split('#')[0]!.split('?')[0]!))), `${path} links to ${href}`).toBe(true)
        }
      }
    } finally { await context.close() }
  })
  it('opens every page served read-only with no script error, and no tool', async () => {
    await writable!.stop()  // (one Caixa has a box open at a time)
    writable = undefined
    readOnly = await startCaixa({ work, args: ['--read-only', '--box', box] })
    await check(served(readOnly), readOnly, false)
  })
})
