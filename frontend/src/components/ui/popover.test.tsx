import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { Button } from './button'
import { Popover, PopoverAnchor, PopoverContent, PopoverDescription, PopoverHeader, PopoverTitle, PopoverTrigger } from './popover'

describe('Popover', () => {
  it('shows its header, title and description when opened', async () => {
    const user = userEvent.setup()
    render(
      <Popover>
        <PopoverAnchor asChild>
          <span>Response clock</span>
        </PopoverAnchor>
        <PopoverTrigger asChild>
          <Button>About this clock</Button>
        </PopoverTrigger>
        <PopoverContent>
          <PopoverHeader>
            <PopoverTitle>Response target</PopoverTitle>
            <PopoverDescription>Stops at the first acknowledgement.</PopoverDescription>
          </PopoverHeader>
        </PopoverContent>
      </Popover>,
    )

    expect(screen.queryByText('Response target')).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'About this clock' }))

    const popover = await screen.findByRole('dialog')
    expect(popover).toHaveTextContent('Response target')
    expect(popover).toHaveTextContent('Stops at the first acknowledgement.')
    expect(screen.getByText('Response clock')).toBeInTheDocument()
  })
})
