import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { Command, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList, CommandSeparator } from './command'

describe('Command', () => {
  it('separates groups until a search narrows the list', async () => {
    const user = userEvent.setup()
    render(
      <Command label="Commands">
        <CommandInput placeholder="Search" />
        <CommandList>
          <CommandEmpty>No results.</CommandEmpty>
          <CommandGroup heading="Go to">
            <CommandItem>Incidents</CommandItem>
          </CommandGroup>
          <CommandSeparator />
          <CommandGroup heading="Actions">
            <CommandItem>Declare incident</CommandItem>
          </CommandGroup>
        </CommandList>
      </Command>,
    )

    expect(screen.getByRole('separator')).toBeInTheDocument()
    await user.type(screen.getByPlaceholderText('Search'), 'declare')
    expect(screen.queryByRole('separator')).not.toBeInTheDocument()
    expect(screen.getByRole('option', { name: 'Declare incident' })).toBeInTheDocument()
  })
})
