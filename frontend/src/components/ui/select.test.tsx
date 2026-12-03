import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { Select, SelectContent, SelectGroup, SelectItem, SelectLabel, SelectSeparator, SelectTrigger, SelectValue } from './select'

function SeverityPicker({ position, onValueChange }: { position?: 'popper' | 'item-aligned'; onValueChange: (value: string) => void }) {
  return (
    <Select onValueChange={onValueChange}>
      <SelectTrigger aria-label="Severity" size="sm">
        <SelectValue placeholder="Pick a severity" />
      </SelectTrigger>
      <SelectContent position={position}>
        <SelectGroup>
          <SelectLabel>Pages someone</SelectLabel>
          <SelectItem value="SEV1">SEV1</SelectItem>
        </SelectGroup>
        <SelectSeparator />
        <SelectGroup>
          <SelectLabel>Waits for office hours</SelectLabel>
          <SelectItem value="SEV4">SEV4</SelectItem>
        </SelectGroup>
      </SelectContent>
    </Select>
  )
}

describe('Select', () => {
  it.each(['popper', 'item-aligned'] as const)('groups options under labels (%s)', async (position) => {
    const user = userEvent.setup()
    const onValueChange = vi.fn()
    render(<SeverityPicker position={position} onValueChange={onValueChange} />)

    const trigger = screen.getByRole('combobox', { name: 'Severity' })
    expect(trigger).toHaveTextContent('Pick a severity')
    await user.click(trigger)

    expect(await screen.findByRole('group', { name: 'Pages someone' })).toContainElement(screen.getByRole('option', { name: 'SEV1' }))
    expect(screen.getByRole('group', { name: 'Waits for office hours' })).toContainElement(screen.getByRole('option', { name: 'SEV4' }))

    await user.click(screen.getByRole('option', { name: 'SEV4' }))
    expect(onValueChange).toHaveBeenCalledWith('SEV4')
    expect(trigger).toHaveTextContent('SEV4')
  })
})
