// @vitest-environment jsdom
import { cleanup, fireEvent, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SettingsPage } from '../src/client/pages/SettingsPage.tsx'
import { BOX, fail, job, ok } from './fake-api.ts'
import { renderWith } from './render.tsx'

afterEach(cleanup)

type Setup = NonNullable<Parameters<typeof renderWith>[1]>
const page = (setup: Setup) => renderWith(<SettingsPage onChangeBox={vi.fn()} />, setup)
const CLIPS = { name: 'Music Videos', type: 'entertainment', count: 14, holds: '6 artists and 14 videos', size: '2.1 GB', missing: 0, looks_up: true }
const HOME = { name: 'Home Videos', type: 'home videos', count: 19, holds: '19 videos, 4 people and 2 subjects', size: '80.4 GB', missing: 1, looks_up: null }
const BROKEN = { name: 'Films', type: null, count: null, holds: null, looks_up: false }
const video = (...vaults: object[]) => ok({ ...BOX, video: { vaults } })
const card = () => screen.getByRole('region', { name: 'Video' })
const vault = (name: string) => within(within(card()).getByRole('group', { name }))
const asked = (view: Awaited<ReturnType<typeof page>>) => view.api.calls.filter(call => call[0] === 'call' && String(call[1]).startsWith('video.')).map(call => call.slice(1))

describe('looking after the videos', () => {
  it('is there only when the box has videos and can be changed', async () => {
    await page(() => {})
    expect(screen.queryByRole('region', { name: 'Video' })).toBeNull()
    cleanup()
    await page((api) => { api.box = video(CLIPS); api.readOnly = true })
    expect(screen.queryByRole('region', { name: 'Video' })).toBeNull()
  })

  it('names each vault, its type and what is in it, and the reset says that they stay, with who is in them', async () => {
    await page((api) => { api.box = video(HOME, CLIPS, BROKEN) })
    expect(within(card()).getAllByRole('group').map(one => one.getAttribute('aria-label'))).toEqual(['Home Videos', 'Music Videos', 'Films'])
    expect(vault('Music Videos').getByText('Entertainment: 6 artists and 14 videos. 2.1 GB')).toBeTruthy()
    expect(vault('Music Videos').queryByText(/^Not there/)).toBeNull()
    expect(vault('Home Videos').getByText('Not there at the last scan: 1.')).toBeTruthy()
    expect(vault('Films').getByText(/cannot be read. Rebuild it/)).toBeTruthy()
    expect(screen.getByRole('region', { name: 'Start this box again' }).textContent).toContain('Video stays as it is')
  })

  it('starts each of them as a job of that vault', async () => {
    const view = await page((api) => {
      api.box = video(HOME, CLIPS)
      for (const task of ['scan', 'rebuild', 'lookup']) api.generic[`video.${task}`] = () => ok(job({ id: 9, kind: `video-${task}`, status: 'queued', result: null, options: { vault: 'Music Videos' } }))
    })
    for (const name of ['Scan Music Videos', 'Rebuild the database Music Videos', 'Look up artists Music Videos']) {
      fireEvent.click(vault('Music Videos').getByRole('button', { name }))
      await view.flush()
      expect(within(card()).getByRole('status').textContent).toContain('Started')
    }
    expect(asked(view)).toEqual([['video.scan', { vault: 'Music Videos' }], ['video.rebuild', { vault: 'Music Videos' }], ['video.lookup', { vault: 'Music Videos' }]])
  })

  it('says when looking up is turned off, or going on, and offers it for no home videos', async () => {
    await page((api) => {
      api.box = video(HOME, CLIPS, { ...CLIPS, name: 'Concerts', looks_up: false })
      api.jobList = [job({ id: 4, kind: 'video-lookup', collector: null, source: null, status: 'running', stage: 'asking', result: null, options: { vault: 'Music Videos' } })]
    })
    const button = (name: string) => vault(name).queryByRole('button', { name: `Look up artists ${name}` }) as HTMLButtonElement | null
    expect([button('Music Videos')?.disabled, button('Concerts')?.disabled, button('Home Videos')]).toEqual([true, true, null])
    expect(vault('Music Videos').getByText(/^Its artists are being looked up/)).toBeTruthy()
    expect(vault('Concerts').getByText(/^Looking up is turned off/)).toBeTruthy()
    expect(vault('Home Videos').queryByText(/turned off/)).toBeNull()
  })

  it('does not start again what is running in this vault, and says why something did not start', async () => {
    const view = await page((api) => {
      api.box = video(HOME, CLIPS)
      api.jobList = [job({ id: 4, kind: 'video-scan', collector: null, source: null, status: 'running', stage: 'reading', result: null, options: { vault: 'Music Videos' } })]
      api.generic['video.scan'] = () => fail('needs', 'qvideo is not installed.')
    })
    expect((vault('Music Videos').getByRole('button', { name: 'Scan Music Videos' }) as HTMLButtonElement).disabled).toBe(true)
    expect(vault('Music Videos').getByText(/^This vault is being worked on/)).toBeTruthy()
    fireEvent.click(vault('Home Videos').getByRole('button', { name: 'Scan Home Videos' }))
    await view.flush()
    expect(within(card()).getByRole('alert').textContent).toContain('qvideo is not installed.')
  })
})
