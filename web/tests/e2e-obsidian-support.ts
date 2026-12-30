// What the browser tests of the notes share: the reader of made-up vaults, and opening it with an eye on what must not happen.
import { execFileSync } from 'node:child_process'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { expect } from 'vitest'
import { repository } from './e2e-support.ts'

/** Make the reader of some made-up vaults, without a box. */
export function reader(at: string, ...kinds: string[]): string {
  execFileSync('python', ['tests/fixtures/note_reader.py', at, ...kinds], { cwd: repository, env: { ...process.env, PYTHONPATH: repository } })
  return `${pathToFileURL(join(at, 'Obsidian', 'index.html')).href}`
}

/** Open the page, and note everything the browser refuses, cannot do, or asks for outside the folder, or of others than `server`. */
export async function openNotes(browser: any, address: string, work: (page: any) => Promise<void>, look: object = {}, server = 'file:') {
  const context = await browser.newContext(look)
  try {
    const page = await context.newPage()
    page.setDefaultTimeout(5_000)
    const wrong: string[] = []
    page.on('pageerror', (error: Error) => wrong.push(String(error)))
    page.on('console', (message: any) => { if (message.type() === 'error') wrong.push(message.text()) })
    page.on('dialog', (dialog: any) => { wrong.push(`dialog ${dialog.message()}`); void dialog.dismiss() })
    context.on('request', (request: any) => { if (!request.url().startsWith(server)) wrong.push(request.url()) })
    await page.goto(address)
    await page.locator('.middle > *').first().waitFor()
    await work(page)
    expect(wrong).toEqual([])
  } finally {
    await context.close()
  }
}
