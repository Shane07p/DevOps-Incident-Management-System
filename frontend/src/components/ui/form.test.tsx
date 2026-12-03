import { act, render, screen } from '@testing-library/react'
import { useForm, type UseFormReturn } from 'react-hook-form'
import { describe, expect, it } from 'vitest'
import { Form, FormControl, FormDescription, FormField, FormItem, FormLabel, FormMessage } from './form'
import { Input } from './input'

type Values = { title: string }

function TitleForm({ onForm }: { onForm: (form: UseFormReturn<Values>) => void }) {
  const form = useForm<Values>({ defaultValues: { title: '' } })
  onForm(form)
  return (
    <Form {...form}>
      <form>
        <FormField
          control={form.control}
          name="title"
          render={({ field }) => (
            <FormItem>
              <FormLabel>Title</FormLabel>
              <FormControl>
                <Input {...field} />
              </FormControl>
              <FormDescription>What is broken, in a few words.</FormDescription>
              <FormMessage>Keep it short.</FormMessage>
            </FormItem>
          )}
        />
      </form>
    </Form>
  )
}

describe('Form fields', () => {
  it('gives the input its field name as id and shows the hint until there is an error', () => {
    let form!: UseFormReturn<Values>
    render(<TitleForm onForm={(f) => (form = f)} />)

    const input = screen.getByLabelText('Title')
    expect(input).toHaveAttribute('id', 'title')
    expect(input).toHaveAttribute('aria-invalid', 'false')
    expect(screen.getByText('Keep it short.')).toBeInTheDocument()

    act(() => form.setError('title', { type: 'server', message: 'Enter a title' }))
    expect(screen.getByText('Enter a title')).toHaveAttribute('id', 'title-message')
    expect(input).toHaveAttribute('aria-invalid', 'true')
    expect(input).toHaveAccessibleDescription('What is broken, in a few words. Enter a title')
  })

  it('marks the field invalid without an empty message when an error has no text', () => {
    let form!: UseFormReturn<Values>
    render(<TitleForm onForm={(f) => (form = f)} />)

    act(() => form.setError('title', { type: 'server' }))
    expect(screen.getByLabelText('Title')).toHaveAttribute('aria-invalid', 'true')
    expect(screen.queryByText('Keep it short.')).not.toBeInTheDocument()
    expect(document.querySelector('[data-slot="form-message"]')).toBeNull()
  })
})
