// @vitest-environment jsdom
import { cleanup, fireEvent, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SettingsPage } from '../src/client/pages/SettingsPage.tsx'
import { BOX, fail, job, ok } from './fake-api.ts'
import { renderWith } from './render.tsx'

afterEach(cleanup)

type Setup = NonNullable<Parameters<typeof renderWith>[1]>
const page = (setup: Setup) => renderWith(<SettingsPage onChangeBox={vi.fn()} />, setup)
const photos = (count: number | null) => ok({ ...BOX, photos: { count } })
const card = () => screen.getByRole('region', { name: 'Photos' })

describe('looking after the photos', () => {
  it('is there only when the box has photos and can be changed', async () => {
    await page(() => {})
    expect(screen.queryByRole('region', { name: 'Photos' })).toBeNull()
    cleanup()
    await page((api) => { api.box = photos(51); api.readOnly = true })
    expect(screen.queryByRole('region', { name: 'Photos' })).toBeNull()
    cleanup()
    await page((api) => { api.box = photos(51) })
    expect(card().textContent).toContain('51 photos and videos')
    expect(screen.getByRole('region', { name: 'Start this box again' }).textContent).toContain('Photos stays as it is')
  })

  it('starts each of the three as a job', async () => {
    const view = await page((api) => {
      api.box = photos(51)
      for (const task of ['scan', 'rebuild', 'maps']) api.generic[`photos.${task}`] = () => ok(job({ id: 9, kind: `photos-${task}`, status: 'queued', result: null }))
    })
    for (const name of ['Scan the photos', 'Rebuild the photo database', 'Update the maps']) {
      fireEvent.click(within(card()).getByRole('button', { name }))
      await view.flush()
      expect(within(card()).getByRole('status').textContent).toContain('Started')
    }
    expect(view.api.calls.filter(call => call[0] === 'call').map(call => call[1]).filter(name => String(name).startsWith('photos.')))
      .toEqual(['photos.scan', 'photos.rebuild', 'photos.maps'])
  })

  const look = (over = {}) => ok({
    videos: 1204, size: '88 GB', clips: 310, albums: [{ name: 'Summer', videos: 12, photos: 40 }, { name: 'Films', videos: 2, photos: 0 }],
    vaults: [], vault: 'Home Videos', new: true, begun: false, moved: 0, ...over,
  })
  const move = () => within(card()).queryByRole('group', { name: 'Move the videos to Video' })!
  const button = (name: string) => within(move()).getByRole('button', { name }) as HTMLButtonElement
  const asked = (view: Awaited<ReturnType<typeof page>>) => view.api.calls.filter(call => String(call[1]) === 'photos.videos.move').map(call => call[2])

  it('offers to move the videos only while there are any, and counts only photos afterwards', async () => {
    await page((api) => { api.box = ok({ ...BOX, photos: { count: 51, videos: 0, moving: false } }) })
    expect(move()).toBeNull()
    expect(card().textContent).toContain('51 photos')
    expect(card().textContent).not.toContain('photos and videos')
  })

  it('says what would happen first, and moves nothing until told so', async () => {
    const view = await page((api) => {
      api.box = ok({ ...BOX, photos: { count: 9000, videos: 1204, moving: false } })
      api.generic['photos.videos'] = () => look()
      api.generic['photos.videos.move'] = () => ok(job({ id: 9, kind: 'photos-videos', status: 'queued', result: null }))
    })
    fireEvent.click(button('See what would move'))
    await view.flush()
    const said = move().textContent
    expect(said).toContain('1,204 videos (88 GB) move to Home Videos, which is made for them in the folder Video.')
    expect(said).toContain('become a playlist of its name: Summer (12), Films (2).')
    expect(said).toContain('The short clips of Live Photos stay with their photos: 310.')
    expect(said).toContain('This cannot be undone.')
    expect(within(move()).queryByRole('combobox')).toBeNull()
    fireEvent.click(button('Leave them where they are'))
    expect(move().textContent).not.toContain('88 GB')
    expect(asked(view)).toEqual([])
    fireEvent.click(button('See what would move'))
    await view.flush()
    fireEvent.click(button('Move them'))
    await view.flush()
    expect(asked(view)).toEqual([{ vault: '' }])
    expect(within(move()).getByRole('status').textContent).toContain('Started')
  })

  it('asks which home videos, when there are several', async () => {
    const view = await page((api) => {
      api.box = ok({ ...BOX, photos: { count: 9000, videos: 1204, moving: false } })
      api.generic['photos.videos'] = () => look({ new: false, vault: 'Trips', vaults: [{ name: 'Older', there: 0 }, { name: 'Trips', there: 7 }] })
      api.generic['photos.videos.move'] = () => fail('conflict', 'Something else is running.')
    })
    fireEvent.click(button('See what would move'))
    await view.flush()
    expect(move().textContent).toContain('7 of them are there already')
    fireEvent.change(within(move()).getByRole('combobox', { name: 'Which home videos they go to' }), { target: { value: 'Older' } })
    expect(move().textContent).toContain('move to Older, in the folder Video.')
    expect(move().textContent).not.toContain('there already')
    fireEvent.click(button('Move them'))
    await view.flush()
    expect(asked(view)).toEqual([{ vault: 'Older' }])
    expect(within(move()).getByRole('alert').textContent).toContain('Something else is running.')
  })

  it('says that it was stopped half-way, and goes on', async () => {
    const view = await page((api) => {
      api.box = ok({ ...BOX, photos: { count: 9000, videos: 4, moving: true } })
      api.generic['photos.videos'] = () => look({ new: false, videos: 4, begun: true, moved: 1200, vaults: [{ name: 'Older', there: 0 }, { name: 'Home Videos', there: 0 }] })
    })
    expect(move().textContent).toContain('was stopped half-way')
    fireEvent.click(button('See what would move'))
    await view.flush()
    expect(move().textContent).toContain('1,200 have moved already.')
    expect(within(move()).queryByRole('combobox')).toBeNull()
    expect(button('Go on moving them')).toBeTruthy()
  })

  it('waits while it is running', async () => {
    await page((api) => {
      api.box = ok({ ...BOX, photos: { count: 9000, videos: 0, moving: true } })
      api.jobList = [job({ id: 4, kind: 'photos-videos', collector: null, source: null, status: 'running', stage: 'importing', result: null })]
    })
    expect(button('See what would move').disabled).toBe(true)
    expect(move().textContent).toContain('This is running now.')
  })

  it('does not start again what is running, and says why something did not start', async () => {
    const view = await page((api) => {
      api.box = photos(null)
      api.jobList = [job({ id: 4, kind: 'photos-rebuild', collector: null, source: null, status: 'running', stage: 'scanning', result: null })]
      api.generic['photos.scan'] = () => fail('needs', 'qfoto is not installed.')
    })
    expect(card().textContent).toContain('Rebuild it to put that right')
    expect((within(card()).getByRole('button', { name: 'Rebuild the photo database' }) as HTMLButtonElement).disabled).toBe(true)
    fireEvent.click(within(card()).getByRole('button', { name: 'Scan the photos' }))
    await view.flush()
    expect(within(card()).getByRole('alert').textContent).toContain('qfoto is not installed.')
  })
})
