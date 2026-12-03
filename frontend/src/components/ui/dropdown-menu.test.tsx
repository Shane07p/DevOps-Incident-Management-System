import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it, vi } from 'vitest'
import { Button } from './button'
import {
  DropdownMenu,
  DropdownMenuCheckboxItem,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuPortal,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuShortcut,
  DropdownMenuSub,
  DropdownMenuSubContent,
  DropdownMenuSubTrigger,
  DropdownMenuTrigger,
} from './dropdown-menu'

function ViewMenu({ onExport }: { onExport: (format: string) => void }) {
  const [resolved, setResolved] = useState(false)
  const [sort, setSort] = useState('newest')
  return (
    <>
      <p>
        Showing resolved: {resolved ? 'yes' : 'no'}. Sort: {sort}.
      </p>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button>View</Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent>
          <DropdownMenuLabel inset>Filters</DropdownMenuLabel>
          <DropdownMenuGroup>
            <DropdownMenuCheckboxItem checked={resolved} onCheckedChange={setResolved}>
              Show resolved
            </DropdownMenuCheckboxItem>
          </DropdownMenuGroup>
          <DropdownMenuSeparator />
          <DropdownMenuRadioGroup value={sort} onValueChange={setSort}>
            <DropdownMenuRadioItem value="newest">Newest first</DropdownMenuRadioItem>
            <DropdownMenuRadioItem value="severity">Severity first</DropdownMenuRadioItem>
          </DropdownMenuRadioGroup>
          <DropdownMenuItem>
            Refresh
            <DropdownMenuShortcut>⌘R</DropdownMenuShortcut>
          </DropdownMenuItem>
          <DropdownMenuSub>
            <DropdownMenuSubTrigger inset>Export</DropdownMenuSubTrigger>
            <DropdownMenuPortal>
              <DropdownMenuSubContent>
                <DropdownMenuItem onSelect={() => onExport('csv')}>As CSV</DropdownMenuItem>
              </DropdownMenuSubContent>
            </DropdownMenuPortal>
          </DropdownMenuSub>
        </DropdownMenuContent>
      </DropdownMenu>
    </>
  )
}

async function openMenu(user: ReturnType<typeof userEvent.setup>) {
  await user.click(screen.getByRole('button', { name: 'View' }))
  return screen.findByRole('menu')
}

describe('DropdownMenu', () => {
  it('toggles a checkbox item and picks a radio item', async () => {
    const user = userEvent.setup()
    render(<ViewMenu onExport={vi.fn()} />)

    await openMenu(user)
    expect(screen.getByText('Filters')).toBeInTheDocument()
    expect(screen.getByRole('menuitemradio', { name: 'Newest first' })).toBeChecked()
    expect(screen.getByRole('menuitem', { name: /^Refresh/ })).toHaveTextContent('⌘R')
    await user.click(screen.getByRole('menuitemcheckbox', { name: 'Show resolved' }))
    expect(screen.getByText(/Showing resolved: yes/)).toBeInTheDocument()

    await openMenu(user)
    expect(screen.getByRole('menuitemcheckbox', { name: 'Show resolved' })).toBeChecked()
    await user.click(screen.getByRole('menuitemradio', { name: 'Severity first' }))
    expect(screen.getByText(/Sort: severity/)).toBeInTheDocument()
  })

  it('opens a submenu from the keyboard', async () => {
    const user = userEvent.setup()
    const onExport = vi.fn()
    render(<ViewMenu onExport={onExport} />)

    await openMenu(user)
    const exportItem = screen.getByRole('menuitem', { name: 'Export' })
    exportItem.focus()
    await user.keyboard('{ArrowRight}')
    await user.click(await screen.findByRole('menuitem', { name: 'As CSV' }))

    expect(onExport).toHaveBeenCalledWith('csv')
    await waitFor(() => expect(screen.queryByRole('menu')).not.toBeInTheDocument())
  })
})
