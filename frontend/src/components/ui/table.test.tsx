import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { Table, TableBody, TableCaption, TableCell, TableFooter, TableHead, TableHeader, TableRow } from './table'

describe('Table', () => {
  it('names the table by its caption and keeps totals in the footer', () => {
    render(
      <Table>
        <TableCaption>Breaches this week</TableCaption>
        <TableHeader>
          <TableRow>
            <TableHead>Service</TableHead>
            <TableHead>Breaches</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          <TableRow>
            <TableCell>Payments</TableCell>
            <TableCell>2</TableCell>
          </TableRow>
        </TableBody>
        <TableFooter>
          <TableRow>
            <TableCell>Total</TableCell>
            <TableCell>2</TableCell>
          </TableRow>
        </TableFooter>
      </Table>,
    )

    const table = screen.getByRole('table', { name: 'Breaches this week' })
    const [, footer] = within(table).getAllByRole('rowgroup').filter((group) => group.tagName !== 'THEAD')
    expect(footer.tagName).toBe('TFOOT')
    expect(within(footer).getByRole('cell', { name: 'Total' })).toBeInTheDocument()
  })
})
