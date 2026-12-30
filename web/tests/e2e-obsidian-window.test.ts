// A vault through Caixa's window, in a real browser against the real worker: brought in, read, changed, and brought up to date
// from Settings (Istanbul/Obsidian, D36, D37, R12).
import { execFileSync } from 'node:child_process'
import { mkdtempSync, renameSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { canRun, openCaixa, playwright, repository, shot, startCaixa, type Running } from './e2e-support.ts'

const run = canRun && playwright() ? describe : describe.skip

run('a vault of notes, in the window', () => {
  let running: Running, browser: any
  const work = mkdtempSync(join(tmpdir(), 'caixa-notes-window-'))
  const vault = join(work, 'from', 'My Vault')
  const python = (does: string) => execFileSync('python', ['-c', `from pathlib import Path\nfrom note_vaults import Repository, repository\nat = Path(${JSON.stringify(vault)})\n${does}`],
    { cwd: repository, env: { ...process.env, PYTHONPATH: `${join(repository, 'tests/fixtures')}:${repository}` } })

  beforeAll(async () => {
    python('repository(at)')
    running = await startCaixa({ work })
    expect((await running.rpc('box.create', { path: join(work, 'Box'), name: 'Our box', owner: 'Maria Costa' })).ok).toBe(true)
    browser = await playwright()!.chromium.launch()
  }, 120_000)
  afterAll(async () => { await browser?.close(); await running?.stop(); rmSync(work, { recursive: true, force: true }) })

  const go = (page: any, name: string) => page.getByRole('navigation').getByRole('button', { name, exact: true }).click()
  const note = async (page: any, path: string) => {
    await page.goto(`${running.link.replace(/\/$/, '')}/box/Obsidian/index.html#vault=My%20Vault&note=${encodeURIComponent(path)}`)
    await page.reload() // (another address of the same page alone loads nothing anew)
    await page.locator('.middle > *').first().waitFor()
    return page.locator('.middle').innerText()
  }

  it('is brought in, read, and brought up to date after a commit', async () => {
    const page = await openCaixa(browser, running)
    page.setDefaultTimeout(15_000)
    await go(page, 'Import')
    await page.getByRole('button', { name: /^Obsidian/ }).click()
    await shot(page, 'obsidian-window-which')
    await page.getByRole('button', { name: 'I know where it is' }).click()
    await page.getByLabel('Path to the vault').fill(vault)
    await page.getByRole('button', { name: 'Continue' }).click()
    await page.getByText('It is a Git repository, on its branch main', { exact: false }).waitFor()
    expect(await page.getByLabel(/name in the box/).inputValue()).toBe('My Vault')
    await shot(page, 'obsidian-window-asked')
    await page.getByRole('button', { name: 'Preview' }).click()
    await page.getByText('It becomes the vault My Vault of the box.').waitFor()
    await shot(page, 'obsidian-window-preview')
    await page.getByRole('button', { name: 'Import', exact: true }).last().click()
    await page.getByText('17 notes came in, 0 changed, 0 are as they were').waitFor({ timeout: 60_000 })

    const reading = await browser.newPage()
    expect(await note(reading, 'Letter')).toContain('Letter')

    python("Repository(at).commit('2021-06-01', 'Other words', {'Letter.md': 'Written anew.\\n', 'Latin.md': None})")
    await go(page, 'Settings')
    const card = page.getByRole('region', { name: 'Obsidian' })
    await card.getByText('17 notes. Up to date as of', { exact: false }).waitFor()
    const before = await card.innerText()
    await card.scrollIntoViewIfNeeded()
    await shot(page, 'obsidian-window-settings')
    await card.getByRole('button', { name: 'Update My Vault' }).click()
    await card.getByText('16 notes. Up to date as of', { exact: false }).waitFor({ timeout: 60_000 })
    const commit = (text: string) => /at the commit (\w+) of its branch main/.exec(text)?.[1]
    expect(commit(await card.innerText())).toMatch(/^[0-9a-f]{7}$/)
    expect(commit(await card.innerText())).not.toBe(commit(before))
    expect(await note(reading, 'Letter')).toContain('Written anew.')
    expect(await note(reading, 'Latin')).toContain('is not in My Vault')

    await card.getByRole('button', { name: 'Draw again' }).click()
    await go(page, 'Jobs')
    await page.getByText('Notes drawn again').first().waitFor()

    renameSync(vault, `${vault} away`)
    await go(page, 'Settings')
    await card.getByRole('button', { name: 'Update My Vault' }).click()
    await card.getByRole('alert').waitFor()
    expect(await card.getByRole('alert').innerText()).toContain('is not there')
    await go(page, 'Box')
    await page.getByText('My Vault: 16 notes').waitFor()
  }, 120_000)
})
