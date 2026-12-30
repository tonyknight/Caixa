// @vitest-environment jsdom
import { cleanup, fireEvent, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SettingsPage } from '../src/client/pages/SettingsPage.tsx'
import { BOX, fail, job, ok } from './fake-api.ts'
import { renderWith } from './render.tsx'

afterEach(cleanup)

type Setup = NonNullable<Parameters<typeof renderWith>[1]>
const page = (setup: Setup) => renderWith(<SettingsPage onChangeBox={vi.fn()} />, setup)
const MINE = { name: 'My Vault', kind: 'repository', notes: 17, holds: '17 notes', updated: '2024-05-01T10:00:00+00:00', source: '/notes/My Vault', there: true, branch: 'main', commit: 'abc1234' } as const
const LOOSE = { ...MINE, name: 'Loose', source: '/notes/Loose', branch: null } as const
const PLAIN = { ...MINE, name: 'Plain', kind: 'folder', source: '/stick/Plain', there: false, branch: null, commit: null } as const
const notes = (...vaults: (typeof MINE | typeof LOOSE | typeof PLAIN)[]) => ok({ ...BOX, obsidian: { vaults } })
const card = () => screen.getByRole('region', { name: 'Obsidian' })
const vault = (name: string) => within(within(card()).getByRole('group', { name }))
const asked = (view: Awaited<ReturnType<typeof page>>) => view.api.calls.filter(call => call[0] === 'call' && String(call[1]).startsWith('obsidian.')).map(call => call.slice(1))
const WHEN = new Date(MINE.updated).toLocaleString()

describe('looking after the notes', () => {
  it('is there only when the box has notes and can be changed', async () => {
    await page(() => {})
    expect(screen.queryByRole('region', { name: 'Obsidian' })).toBeNull()
    cleanup()
    await page((api) => { api.box = notes(MINE); api.readOnly = true })
    expect(screen.queryByRole('region', { name: 'Obsidian' })).toBeNull()
  })

  it('says of each vault what the box has, as of when, to which commit, and from where', async () => {
    await page((api) => { api.box = notes(MINE, LOOSE, PLAIN) })
    expect(vault('My Vault').getByText(`17 notes. Up to date as of ${WHEN}, at the commit abc1234 of its branch main.`)).toBeTruthy()
    expect(vault('My Vault').getByText('From /notes/My Vault')).toBeTruthy()
    expect(vault('Loose').getByText(`17 notes. Up to date as of ${WHEN}, at the commit abc1234.`)).toBeTruthy()
    expect(vault('Plain').getByText(`17 notes. Up to date as of ${WHEN}.`)).toBeTruthy()
    expect(vault('Plain').getByText('From /stick/Plain, which is not there now')).toBeTruthy()
    expect(screen.getByRole('region', { name: 'Start this box again' }).textContent).toContain('The vaults in the folder Obsidian go with everything else')
  })

  it('brings one up to date, and draws all of them again', async () => {
    const view = await page((api) => {
      api.box = notes(MINE, PLAIN)
      api.generic['obsidian.update'] = () => ok(job({ id: 9, kind: 'import', collector: 'obsidian', source: '/notes/My Vault', status: 'queued', result: null }))
      api.generic['obsidian.draw'] = () => ok(job({ id: 10, kind: 'obsidian-draw', collector: null, source: null, status: 'queued', result: null }))
    })
    for (const name of ['Update My Vault', 'Draw again']) {
      fireEvent.click(within(card()).getByRole('button', { name }))
      await view.flush()
      expect(within(card()).getByRole('status').textContent).toContain('Started')
    }
    expect(asked(view)).toEqual([['obsidian.update', { vault: 'My Vault' }], ['obsidian.draw', {}]])
  })

  it('says why a vault cannot be brought up to date', async () => {
    const view = await page((api) => {
      api.box = notes(PLAIN)
      api.generic['obsidian.update'] = () => fail('input', 'The folder /stick/Plain is not there.')
    })
    fireEvent.click(within(card()).getByRole('button', { name: 'Update Plain' }))
    await view.flush()
    expect(within(card()).getByRole('alert').textContent).toContain('The folder /stick/Plain is not there.')
  })

  it('offers neither while it is being done', async () => {
    await page((api) => {
      api.box = notes(MINE, PLAIN)
      api.jobList = [
        job({ id: 4, kind: 'import', collector: 'obsidian', source: '/notes/My Vault', status: 'running', result: null }),
        job({ id: 5, kind: 'obsidian-draw', collector: null, source: null, status: 'queued', result: null }),
      ]
    })
    const off = (name: string) => (within(card()).getByRole('button', { name }) as HTMLButtonElement).disabled
    expect([off('Update My Vault'), off('Update Plain'), off('Draw again')]).toEqual([true, false, true])
    expect(vault('My Vault').getByText(/^This vault is being brought up to date/)).toBeTruthy()
  })
})
