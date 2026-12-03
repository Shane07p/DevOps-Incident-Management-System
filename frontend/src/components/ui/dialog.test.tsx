import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { Button } from './button'
import { Dialog, DialogClose, DialogContent, DialogDescription, DialogFooter, DialogTitle, DialogTrigger } from './dialog'

function renderDialog(footer: React.ReactNode) {
  render(
    <Dialog>
      <DialogTrigger asChild>
        <Button>Open details</Button>
      </DialogTrigger>
      <DialogContent showCloseButton={false}>
        <DialogTitle>Incident details</DialogTitle>
        <DialogDescription>Everything about INC-7.</DialogDescription>
        {footer}
      </DialogContent>
    </Dialog>,
  )
}

describe('Dialog', () => {
  it('opens from its trigger and closes from a close control', async () => {
    const user = userEvent.setup()
    renderDialog(
      <DialogFooter>
        <DialogClose asChild>
          <Button>Done</Button>
        </DialogClose>
      </DialogFooter>,
    )

    await user.click(screen.getByRole('button', { name: 'Open details' }))
    expect(await screen.findByRole('dialog', { name: 'Incident details' })).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Done' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('can put a Close button in the footer', async () => {
    const user = userEvent.setup()
    renderDialog(<DialogFooter showCloseButton />)

    await user.click(screen.getByRole('button', { name: 'Open details' }))
    await user.click(await screen.findByRole('button', { name: 'Close' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })
})
