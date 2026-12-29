// @vitest-environment jsdom
import { cleanup, fireEvent, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SettingsPage } from '../src/client/pages/SettingsPage.tsx'
import { BOX, fail, job, ok } from './fake-api.ts'
import { renderWith } from './render.tsx'

afterEach(cleanup)

type Setup = NonNullable<Parameters<typeof renderWith>[1]>
const page = (setup: Setup) => renderWith(<SettingsPage onChangeBox={vi.fn()} />, setup)
const SONGS = { name: 'Songs', type: 'music', count: 28, holds: '6 artists, 8 albums and 28 songs', size: '212.4 MB', missing: 0, looks_up: true }
const RADIO = { name: 'Old Time Radio', type: 'spoken word', count: 12, holds: '3 shows and 12 episodes', missing: 1, looks_up: false }
const BROKEN = { name: 'Jazz', type: null, count: null, holds: null, looks_up: false }
const audio = (...vaults: object[]) => ok({ ...BOX, audio: { vaults } })
const card = () => screen.getByRole('region', { name: 'Audio' })
const vault = (name: string) => within(within(card()).getByRole('group', { name }))
const asked = (view: Awaited<ReturnType<typeof page>>) => view.api.calls.filter(call => call[0] === 'call' && String(call[1]).startsWith('audio.')).map(call => call.slice(1))

describe('looking after the audio', () => {
  it('is there only when the box has audio and can be changed', async () => {
    await page(() => {})
    expect(screen.queryByRole('region', { name: 'Audio' })).toBeNull()
    cleanup()
    await page((api) => { api.box = audio(SONGS); api.readOnly = true })
    expect(screen.queryByRole('region', { name: 'Audio' })).toBeNull()
  })

  it('names each vault, its type and what is in it, and the reset says that they stay', async () => {
    await page((api) => { api.box = audio(RADIO, SONGS, BROKEN) })
    expect(within(card()).getAllByRole('group').map(one => one.getAttribute('aria-label'))).toEqual(['Old Time Radio', 'Songs', 'Jazz'])
    expect(vault('Songs').getByText('Music: 6 artists, 8 albums and 28 songs. 212.4 MB')).toBeTruthy()
    expect(vault('Songs').queryByText(/^Not there/)).toBeNull()
    expect(vault('Old Time Radio').getByText('Not there at the last scan: 1.')).toBeTruthy()
    expect(vault('Jazz').getByText(/cannot be read. Rebuild it/)).toBeTruthy()
    expect(screen.getByRole('region', { name: 'Start this box again' }).textContent).toContain('Audio stays as it is')
  })

  it('starts each of them as a job of that vault', async () => {
    const view = await page((api) => {
      api.box = audio(RADIO, SONGS)
      for (const task of ['scan', 'rebuild', 'lookup']) api.generic[`audio.${task}`] = () => ok(job({ id: 9, kind: `audio-${task}`, status: 'queued', result: null, options: { vault: 'Songs' } }))
    })
    for (const name of ['Scan Songs', 'Rebuild the database Songs', 'Look up artists and albums Songs']) {
      fireEvent.click(vault('Songs').getByRole('button', { name }))
      await view.flush()
      expect(within(card()).getByRole('status').textContent).toContain('Started')
    }
    expect(asked(view)).toEqual([['audio.scan', { vault: 'Songs' }], ['audio.rebuild', { vault: 'Songs' }], ['audio.lookup', { vault: 'Songs' }]])
  })

  it('says when looking up is turned off, or going on', async () => {
    await page((api) => {
      api.box = audio(RADIO, SONGS)
      api.jobList = [job({ id: 4, kind: 'audio-lookup', collector: null, source: null, status: 'running', stage: 'looking-up', result: null, options: { vault: 'Songs' } })]
    })
    const button = (name: string) => vault(name).getByRole('button', { name: `Look up artists and albums ${name}` }) as HTMLButtonElement
    expect([button('Songs').disabled, button('Old Time Radio').disabled]).toEqual([true, true])
    expect(vault('Songs').getByText(/^Its artists and albums are being looked up/)).toBeTruthy()
    expect(vault('Old Time Radio').getByText(/^Looking up is turned off/)).toBeTruthy()
  })

  it('does not start again what is running in this vault, and says why something did not start', async () => {
    const view = await page((api) => {
      api.box = audio(RADIO, SONGS)
      api.jobList = [job({ id: 4, kind: 'audio-scan', collector: null, source: null, status: 'running', stage: 'reading', result: null, options: { vault: 'Songs' } })]
      api.generic['audio.scan'] = () => fail('needs', 'qaudio is not installed.')
    })
    expect((vault('Songs').getByRole('button', { name: 'Scan Songs' }) as HTMLButtonElement).disabled).toBe(true)
    expect(vault('Songs').getByText(/^This vault is being worked on/)).toBeTruthy()
    fireEvent.click(vault('Old Time Radio').getByRole('button', { name: 'Scan Old Time Radio' }))
    await view.flush()
    expect(within(card()).getByRole('alert').textContent).toContain('qaudio is not installed.')
  })
})
