// @vitest-environment jsdom
import { cleanup, fireEvent, screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { MailList, type Category } from '../src/client/mail/MailList.tsx'
import type { SenderRow } from '../src/client/mail/types.ts'
import { renderWith } from './render.tsx'

afterEach(cleanup)

const CATEGORIES: readonly Category[] = [
  { key: 'lists', label: 'Lists', dot: 'dotLists', line: '250 senders' },
]

function makeRows(count: number): SenderRow[] {
  return Array.from({ length: count }, (_, i) => ({
    name: `Sender ${i}`,
    address: `sender-${i}@example.com`,
    mails: 2,
    size: 100,
  }))
}

describe('MailList windowing above 200 rows', () => {
  it('windows tbody DOM rows above 200 while preserving counts, select all, and Shift-click', async () => {
    const rows = makeRows(250)
    await renderWith(
      <MailList
        brand="Clean mail"
        categories={CATEGORIES}
        view="lists"
        onView={vi.fn()}
        title="Lists"
        hint="Pick senders"
        rows={rows}
        tools={[]}
        selectable={true}
      />,
    )

    const tbody = document.querySelector('tbody')!
    const dataRows = tbody.querySelectorAll('tr[data-address]')
    expect(dataRows.length).toBeGreaterThan(0)
    expect(dataRows.length).toBeLessThan(200)
    expect(tbody.querySelector('tr[data-spacer="bottom"]')).toBeTruthy()

    // Status bar still counts all 250 senders
    expect(screen.getByRole('contentinfo').textContent).toContain('250 senders · 500 mails')

    // Select all selects every row including off-screen rows
    fireEvent.click(screen.getByRole('checkbox', { name: 'Select all' }))
    expect(screen.getByRole('contentinfo').textContent).toContain('250 selected · 500 mails')

    // Clear via Escape and Shift-click a range of rows
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.getByRole('contentinfo').textContent).not.toContain('selected')
    const rendered = Array.from(tbody.querySelectorAll('tr[data-address]'))
    fireEvent.click(rendered[0]!)
    fireEvent.click(rendered[4]!, { shiftKey: true })
    expect(screen.getByRole('contentinfo').textContent).toContain('5 selected · 10 mails')
  })

  it('renders small lists (<= 200 rows) directly without spacers', async () => {
    const rows = makeRows(12)
    await renderWith(
      <MailList
        brand="Clean mail"
        categories={CATEGORIES}
        view="lists"
        onView={vi.fn()}
        title="Lists"
        hint="Pick senders"
        rows={rows}
        tools={[]}
        selectable={true}
      />,
    )
    const tbody = document.querySelector('tbody')!
    expect(within(tbody).getAllByRole('row')).toHaveLength(12)
    expect(tbody.querySelector('tr[data-spacer]')).toBeNull()
  })
})
