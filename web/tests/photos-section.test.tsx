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
