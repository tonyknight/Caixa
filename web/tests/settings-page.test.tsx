// @vitest-environment jsdom
import { cleanup, fireEvent, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SettingsPage } from '../src/client/pages/SettingsPage.tsx'
import { SETTINGS, fail, ok } from './fake-api.ts'
import { renderWith } from './render.tsx'

afterEach(cleanup)

const page = (onChangeBox = vi.fn(), setup?: Parameters<typeof renderWith>[1]) => renderWith(<SettingsPage onChangeBox={onChangeBox} />, setup)
const change = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } })

describe('the settings form', () => {
  it('shows the box, a plain statement that nothing leaves the computer, and each group', async () => {
    await page()
    expect(screen.getByRole('heading', { name: 'Settings' })).toBeTruthy()
    expect(screen.getByText('Location: /boxes/Our box')).toBeTruthy()
    expect(screen.getByText(/Nothing here sends your archive anywhere/)).toBeTruthy()
    for (const legend of ['Privacy', 'Contacts', 'Translation', 'Summaries', 'Speech-to-text (local model)']) {
      expect(screen.getByRole('group', { name: legend })).toBeTruthy()
    }
  })

  it('shows Workers, a setting of no group, under Performance, and saves it', async () => {
    const view = await page()
    const group = screen.getByRole('group', { name: 'Performance' })
    const workers = within(group).getByLabelText('Workers') as HTMLInputElement
    expect(workers.value).toBe(String(SETTINGS.values.workers ?? 4))
    fireEvent.change(workers, { target: { value: '6' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save settings' }))
    await view.flush()
    expect(view.api.calls.some(c => c[0] === 'saveSettings' && JSON.stringify(c[1]).includes('"workers":6'))).toBe(true)
  })

  it('draws every field from the schema with its saved value', async () => {
    await page(vi.fn(), (api) => {
      api.settingsReply = ok({ ...SETTINGS, values: { ...SETTINGS.values, 'privacy.default': 'family', 'translation.enabled': true, 'translation.endpoint': 'http://localhost:11434/v1' } })
    })
    expect((screen.getByLabelText('Who can see new items') as HTMLSelectElement).value).toBe('family')
    expect(Array.from((screen.getByLabelText('Who can see new items') as HTMLSelectElement).options).map(o => o.value)).toEqual(['private', 'family', 'public'])
    expect((screen.getByLabelText('Translate with a local model') as HTMLInputElement).checked).toBe(true)
    expect((screen.getByLabelText('Translation endpoint') as HTMLInputElement).value).toBe('http://localhost:11434/v1')
    expect(screen.getByText('Off by default.')).toBeTruthy()
  })

  it('can do nothing until something changes, then saves only the changes', async () => {
    const view = await page()
    const save = screen.getByRole('button', { name: 'Save settings' }) as HTMLButtonElement
    expect(save.disabled).toBe(true)
    change('Who can see new items', 'family')
    change('Translation endpoint', ' http://localhost:1/v1 ')
    expect(save.disabled).toBe(false)
    expect(screen.getByText('You have changes that are not saved yet.')).toBeTruthy()
    fireEvent.click(save)
    await view.flush()
    expect(view.api.savedSettings).toEqual([{ 'privacy.default': 'family', 'translation.endpoint': 'http://localhost:1/v1' }])
    expect(screen.getByRole('status').textContent).toBe('Settings saved.')
    expect(save.disabled).toBe(true)
  })

  it('sends a setting that is put back to its default', async () => {
    const view = await page(vi.fn(), (api) => { api.settingsReply = ok({ ...SETTINGS, values: { ...SETTINGS.values, 'privacy.default': 'family' } }) })
    change('Who can see new items', 'private')
    fireEvent.click(screen.getByRole('button', { name: 'Save settings' }))
    await view.flush()
    expect(view.api.savedSettings).toEqual([{ 'privacy.default': 'private' }])
  })

  it('saves a checkbox', async () => {
    const view = await page()
    fireEvent.click(screen.getByLabelText('Translate with a local model'))
    fireEvent.click(screen.getByRole('button', { name: 'Save settings' }))
    await view.flush()
    expect(view.api.savedSettings).toEqual([{ 'translation.enabled': true }])
  })

  it('browses for the speech model file and saves the path it picked', async () => {
    const view = await page()
    fireEvent.click(within(screen.getByRole('group', { name: 'Speech-to-text (local model)' })).getByRole('button', { name: 'Browse this computer' }))
    await view.flush()
    fireEvent.click(within(screen.getByText('chat.zip').parentElement!).getByRole('button', { name: 'Choose' }))
    expect((screen.getByLabelText('Speech-to-text model') as HTMLInputElement).value).toBe('/home/me/chat.zip')
    fireEvent.click(screen.getByRole('button', { name: 'Save settings' }))
    await view.flush()
    expect(view.api.savedSettings).toEqual([{ 'speech.model': '/home/me/chat.zip' }])
  })

  it('has a place to create a report for when something does not work', async () => {
    const view = await page()
    expect(screen.getByRole('heading', { name: 'Something not working?' })).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Create a report' }))
    await view.flush()
    expect(view.api.calls).toContainEqual(['diagnostics', undefined, undefined])
    expect((screen.getByLabelText('Report') as HTMLTextAreaElement).value).toContain('== Caixa ==')
  })

  it('undoes unsaved changes', async () => {
    await page()
    change('Speech language', 'pt')
    fireEvent.click(screen.getByRole('button', { name: 'Undo changes' }))
    expect((screen.getByLabelText('Speech language') as HTMLInputElement).value).toBe('')
    expect((screen.getByRole('button', { name: 'Save settings' }) as HTMLButtonElement).disabled).toBe(true)
  })

  it('lists every problem the worker found, and keeps what was typed', async () => {
    const view = await page(vi.fn(), (api) => {
      api.saveReply = () => ({ ok: false, error: { code: -32602, message: 'two problems', kind: 'invalid_params', data: { errors: ["'privacy.default' must be one of private, family, public.", "'colour' is not an option of the settings."] } } })
    })
    change('Speech language', 'pt')
    fireEvent.click(screen.getByRole('button', { name: 'Save settings' }))
    await view.flush()
    const alert = screen.getByRole('alert')
    expect(within(alert).getByText('The settings were not saved:')).toBeTruthy()
    expect(within(alert).getAllByRole('listitem').map(li => li.textContent)).toEqual(["'privacy.default' must be one of private, family, public.", "'colour' is not an option of the settings."])
    expect((screen.getByLabelText('Speech language') as HTMLInputElement).value).toBe('pt')
  })

  it('shows any other failure in plain words', async () => {
    const view = await page(vi.fn(), (api) => { api.saveReply = () => fail('read_only', "This box is open read-only, so 'settings.set' is not allowed.") })
    change('Speech language', 'pt')
    fireEvent.click(screen.getByRole('button', { name: 'Save settings' }))
    await view.flush()
    expect(screen.getByRole('alert').textContent).toContain('open read-only')
  })

  it('leads to choosing another box', async () => {
    const onChangeBox = vi.fn()
    await page(onChangeBox)
    fireEvent.click(screen.getByRole('button', { name: 'Open another box' }))
    expect(onChangeBox).toHaveBeenCalledOnce()
  })

  it('shows the values of a read-only box but changes nothing', async () => {
    await page(vi.fn(), (api) => { api.readOnly = true })
    expect(screen.getByText('This box is open read-only, so settings cannot be changed.')).toBeTruthy()
    expect(screen.getByRole('group', { name: 'Privacy' }).hasAttribute('disabled')).toBe(true)
    expect((screen.getByRole('button', { name: 'Save settings' }) as HTMLButtonElement).disabled).toBe(true)
  })

  it('needs a box, and reports settings it cannot read', async () => {
    await page(vi.fn(), (api) => { api.box = fail('no_box', 'x') })
    expect(screen.getByText('Open or create a box first (see the Box section).')).toBeTruthy()
    cleanup()
    await page(vi.fn(), (api) => { api.settingsReply = fail('not_found', 'no settings') })
    expect(screen.getByRole('alert').textContent).toBe('Something went wrong: no settings')
  })
})

describe('translation: the key and the test', () => {
  it('saves a typed key apart from the settings, and never shows a saved one', async () => {
    const view = await page()
    expect(screen.getByText(/No key is saved for this endpoint/)).toBeTruthy()
    change('Translation endpoint', 'https://openrouter.ai/api/v1')
    const field = screen.getByLabelText('API key') as HTMLInputElement
    expect(field.type).toBe('password')
    fireEvent.change(field, { target: { value: ' sk-secret-123 ' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save settings' }))
    await screen.findByText('Settings saved.')
    expect(view.api.keySaves).toEqual([['https://openrouter.ai/api/v1', 'sk-secret-123']])
    expect(view.api.savedSettings.every(values => !JSON.stringify(values).includes('sk-secret'))).toBe(true)
    expect((screen.getByLabelText('API key') as HTMLInputElement).value).toBe('')
    expect(screen.getByText(/A key is saved for this endpoint/)).toBeTruthy()
  })

  it('forgets a saved key when asked', async () => {
    const view = await page(vi.fn(), (api) => {
      api.settingsReply = ok({ ...SETTINGS, values: { ...SETTINGS.values, 'translation.endpoint': 'https://api.deepseek.com/v1' }, translation: { key_saved: true } })
    })
    fireEvent.click(screen.getByRole('button', { name: 'Forget the saved key' }))
    await screen.findByText(/No key is saved for this endpoint/)
    expect(view.api.keySaves).toEqual([['https://api.deepseek.com/v1', '']])
  })

  it('tests what is typed, saved or not, and shows the sample and what came back', async () => {
    const view = await page()
    change('Translation endpoint', 'http://localhost:11434/v1')
    change('Translation model', 'llama3.1')
    fireEvent.change(screen.getByLabelText('API key'), { target: { value: 'sk-typed' } })
    fireEvent.click(screen.getByRole('button', { name: 'Test' }))
    const result = await screen.findByTestId('translation-test-result')
    expect(result.textContent).toContain('It works')
    expect(result.textContent).toContain('Bom dia!')
    expect(result.textContent).toContain('Good morning!')
    expect(view.api.tests).toEqual([[{ 'translation.provider': 'auto', 'translation.endpoint': 'http://localhost:11434/v1', 'translation.model': 'llama3.1', workers: 4 }, 'sk-typed']])
    expect(view.api.savedSettings).toEqual([])  // testing saves nothing
  })

  it('says why a test failed', async () => {
    await page(vi.fn(), (api) => { api.testReply = ok({ ok: false, message: 'The server refused the key (HTTP 401): No auth credentials found' }) })
    fireEvent.click(screen.getByRole('button', { name: 'Test' }))
    const result = await screen.findByTestId('translation-test-result')
    expect(result.getAttribute('role')).toBe('alert')
    expect(result.textContent).toContain('The test failed. The server refused the key (HTTP 401)')
  })
})

describe('summaries', () => {
  const summary = 'Ana Costa writes to Maria about the wedding in Sintra on 14 June and asks her to bring the dessert; Maria offers her grandmother\u2019s orange cake and help with the tables, and Ana agrees to meet at nine.'

  it('tests what is typed on a made-up conversation and shows the summary', async () => {
    const view = await page(vi.fn(), (api) => {
      api.generic['summaries.test'] = () => ok({ ok: true, summary, words: 36, seconds: 2.1, local: true, used_key: false })
    })
    const group = screen.getByRole('group', { name: 'Summaries' })
    change('Summaries model', 'qwen2.5')
    fireEvent.click(within(group).getByRole('button', { name: 'Test summaries' }))
    const result = await screen.findByTestId('summaries-test-result')
    expect(result.textContent).toContain('It works')
    expect(result.textContent).toContain(summary)
    expect(result.textContent).toContain('36 words')
    expect(view.api.calls).toContainEqual(['call', 'summaries.test', { values: { 'summaries.provider': 'endpoint', 'summaries.endpoint': '', 'summaries.model': 'qwen2.5', 'translation.endpoint': '', 'translation.model': '', workers: 4 }, key: '' }])
  })

  it('offers Apple Intelligence in words, and Test sends the choice', async () => {
    const view = await page(vi.fn(), (api) => {
      api.generic['summaries.test'] = () => ok({ ok: true, summary: 'A short one.', words: 3, seconds: 1, local: true, used_key: false })
    })
    const choice = screen.getByLabelText('Summaries are written by') as HTMLSelectElement
    expect(Array.from(choice.options).map(o => o.textContent)).toEqual(['An endpoint', 'Apple Intelligence (on this Mac)'])
    fireEvent.change(choice, { target: { value: 'apple' } })
    fireEvent.click(screen.getByRole('button', { name: 'Test summaries' }))
    await screen.findByTestId('summaries-test-result')
    const sent = view.api.calls.find(c => c[1] === 'summaries.test')![2] as { values: Record<string, unknown> }
    expect(sent.values['summaries.provider']).toBe('apple')
  })

  it('cannot choose Apple Intelligence on a Mac that cannot run it, and says why', async () => {
    await page(vi.fn(), (api) => {
      const schema = structuredClone(SETTINGS.schema) as typeof SETTINGS.schema
      ;(schema.properties['summaries.provider'] as Record<string, unknown>)['x-unavailable'] = { apple: 'Apple Intelligence is turned off.' }
      api.settingsReply = ok({ ...SETTINGS, schema })
    })
    const apple = Array.from((screen.getByLabelText('Summaries are written by') as HTMLSelectElement).options).find(o => o.value === 'apple')!
    expect(apple.disabled).toBe(true)
    expect(screen.getByText('Apple Intelligence is turned off.')).toBeTruthy()
  })

  it('says why a test of summaries failed', async () => {
    await page(vi.fn(), (api) => { api.generic['summaries.test'] = () => ok({ ok: false, message: 'Could not reach the summary server: refused' }) })
    fireEvent.click(screen.getByRole('button', { name: 'Test summaries' }))
    const result = await screen.findByTestId('summaries-test-result')
    expect(result.getAttribute('role')).toBe('alert')
    expect(result.textContent).toContain('Could not reach the summary server')
  })

  it('summarizes the conversations now, once summaries are on and saved', async () => {
    const off = await page()
    expect((screen.getByRole('button', { name: 'Summarize mail now' }) as HTMLButtonElement).disabled).toBe(true)
    off.unmount()
    const view = await page(vi.fn(), (api) => {
      api.settingsReply = ok({ ...SETTINGS, values: { ...SETTINGS.values, 'summaries.enabled': true, 'summaries.endpoint': 'http://localhost:11434/v1', 'summaries.model': 'qwen2.5' } })
      api.generic['mail.summarize'] = () => ok({ id: 12, kind: 'mail-summarize', status: 'queued' })
    })
    fireEvent.click(screen.getByRole('button', { name: 'Summarize mail now' }))
    await view.flush()
    expect(view.api.calls).toContainEqual(['call', 'mail.summarize', {}])
    expect(screen.getByTestId('summaries-started').textContent).toContain('Jobs')
  })
})

describe('contacts', () => {
  it('says how many people this Mac\u2019s Contacts can name', async () => {
    await page()
    const status = await screen.findByTestId('contacts-check')
    expect(status.textContent).toContain('This Mac\u2019s Contacts can be read: 412 people')
  })

  it('says what to do when macOS will not let them be read, and counts a contacts file', async () => {
    await page(vi.fn(), (api) => {
      api.contactsReply = ok({ mac: { on: true, people: 0, problem: 'no_access' }, file: { on: true, people: 87, problem: '' } })
    })
    const status = await screen.findByTestId('contacts-check')
    expect(status.textContent).toContain('Full Disk Access')
    expect(status.textContent).toContain('Kept in the box from the contacts file: 87 people')
    expect(status.textContent).toContain('the file itself is not needed again')
  })

  it('offers to browse for the contacts file and checks again after saving', async () => {
    const view = await page()
    await screen.findByTestId('contacts-check')
    change('Contacts file (.vcf)', '/home/maria/contacts.vcf')
    fireEvent.click(screen.getByRole('button', { name: 'Save settings' }))
    await screen.findByText('Settings saved.')
    expect(view.api.savedSettings).toEqual([{ 'contacts.file': '/home/maria/contacts.vcf' }])
    expect(view.api.calls.filter(call => call[0] === 'checkContacts').length).toBe(2)
  })
})

describe('which Caixa is running', () => {
  it('shows the version, the commit and when it started', async () => {
    await page(vi.fn(), (api) => {
      api.info = async () => ok({ version: '0.1.0', protocol: 1, read_only: false, methods: [], commit: 'a855910', started: '2026-11-14T08:00:00+00:00', restart_needed: false })
    })
    const line = await screen.findByTestId('caixa-version')
    expect(line.textContent).toContain('Caixa 0.1.0, commit a855910')
    expect(screen.queryByTestId('caixa-restart')).toBeNull()
  })

  it('says to restart when the code on disk is newer than what is running', async () => {
    await page(vi.fn(), (api) => {
      api.info = async () => ok({ version: '0.1.0', protocol: 1, read_only: false, methods: [], commit: 'a855910', started: '2026-11-14T08:00:00+00:00', restart_needed: true })
    })
    const warning = await screen.findByTestId('caixa-restart')
    expect(warning.textContent).toContain('still running the older code')
  })
})

describe('starting the box again', () => {
  it('asks first, then clears, keeping the names unless asked', async () => {
    const view = await page()
    const card = screen.getByRole('region', { name: 'Start this box again' })
    fireEvent.click(within(card).getByRole('button', { name: 'Start again\u2026' }))
    const asking = within(card).getByRole('alertdialog')
    expect(asking.textContent).toContain('the names you gave people stay')
    expect(view.api.resets).toEqual([])  // nothing happens before it is confirmed
    fireEvent.click(within(asking).getByRole('button', { name: 'Start again' }))
    const result = await screen.findByTestId('reset-result')
    expect(result.textContent).toContain('42 files removed')
    expect(result.textContent).toContain('2 names you gave people')
    expect(view.api.resets).toEqual([false])
    expect(view.api.calls.some(call => call[0] === 'boxStatus')).toBe(true)
  })

  it('can forget the names too, can be called off, and lists files it left', async () => {
    const view = await page(vi.fn(), (api) => { api.resetReply = ok({ removed: 3, left: ['People/Ana/my notes.txt'], names_kept: 0 }) })
    const card = screen.getByRole('region', { name: 'Start this box again' })
    fireEvent.click(within(card).getByRole('button', { name: 'Start again\u2026' }))
    fireEvent.click(within(card).getByRole('button', { name: 'Cancel' }))
    expect(within(card).queryByRole('alertdialog')).toBeNull()
    fireEvent.click(within(card).getByLabelText('Also forget the names I gave people'))
    fireEvent.click(within(card).getByRole('button', { name: 'Start again\u2026' }))
    expect(within(card).getByRole('alertdialog').textContent).toContain('forget the names')
    fireEvent.click(within(card).getByRole('button', { name: 'Start again' }))
    const result = await screen.findByTestId('reset-result')
    expect(result.textContent).toContain('People/Ana/my notes.txt')
    expect(view.api.resets).toEqual([true])
  })
})
