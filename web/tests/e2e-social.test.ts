// The Social pages in a real browser, opened straight from the box's folder (Social, tickets
// 20261210-10 onwards): the Posts page's years, its data pieces, a post's own link, the lightbox.
import { execFileSync } from 'node:child_process'
import { mkdtempSync, readFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { playwright, repository } from './e2e-support.ts'

const run = playwright() ? describe : describe.skip

/** A box of the social family: Facebook and Instagram imported (no messages), the Posts pages drawn
 *  with a first screen of three posts so the rest are data pieces. Returns the box's folder. */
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
    await page.goto(pathToFileURL(join(box, path)).href)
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
})
