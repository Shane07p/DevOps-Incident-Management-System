import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { Service } from '@/api/services'
import { payments } from '@/test/fetchMock'
import { ServicePicker } from './ServicePicker'

const checkout = { ...payments, id: 2, name: 'Checkout' } as Service
const services = [payments as Service, checkout]

describe('ServicePicker', () => {
  it('shows no service until one is chosen, then reports the choice by id', async () => {
    const onChoose = vi.fn()
    render(<ServicePicker services={services} chosen={undefined} onChoose={onChoose} />)

    const picker = screen.getByRole('combobox', { name: 'Service' })
    expect(picker).not.toHaveTextContent('Payments')
    expect(picker).not.toHaveTextContent('Checkout')

    await userEvent.click(picker)
    await userEvent.click(await screen.findByRole('option', { name: 'Checkout' }))
    expect(onChoose).toHaveBeenCalledWith('2')
  })

  it('shows the chosen service', () => {
    render(<ServicePicker services={services} chosen={checkout} onChoose={vi.fn()} />)
    expect(screen.getByRole('combobox', { name: 'Service' })).toHaveTextContent('Checkout')
  })
})
