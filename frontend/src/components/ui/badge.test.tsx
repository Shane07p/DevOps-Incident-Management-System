import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { Badge } from './badge'

describe('Badge', () => {
  it('is a plain label by default', () => {
    render(<Badge>Overdue</Badge>)
    expect(screen.getByText('Overdue').tagName).toBe('SPAN')
  })

  it('styles its child instead of wrapping it when asChild is set', () => {
    render(
      <Badge asChild variant="outline">
        <a href="/incidents/7">INC-7</a>
      </Badge>,
    )
    const link = screen.getByRole('link', { name: 'INC-7' })
    expect(link).toHaveAttribute('href', '/incidents/7')
    expect(link).toHaveAttribute('data-slot', 'badge')
    expect(link.parentElement?.tagName).not.toBe('SPAN')
  })
})
