import { zodResolver } from '@hookform/resolvers/zod'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router-dom'
import { toast } from 'sonner'
import { z } from 'zod'
import { ApiRequestError } from '@/api/client'
import { changePassword, fetchProfile, renameProfile, type Profile } from '@/api/profile'
import { useAuth } from '@/auth/AuthProvider'
import { ErrorState } from '@/components/app/ErrorState'
import { LoadingState } from '@/components/app/LoadingState'
import { PageHeader } from '@/components/app/PageHeader'
import { Panel } from '@/components/app/Panel'
import { Button } from '@/components/ui/button'
import { Form, FormControl, FormDescription, FormField, FormItem, FormLabel, FormMessage } from '@/components/ui/form'
import { Input } from '@/components/ui/input'
import { showRequestErrors } from '@/lib/forms'

const PROVIDER_LABEL: Record<string, string> = { google: 'Google', github: 'GitHub' }

// The server checks the same rules (UpdateProfileRequest, ChangePasswordRequest); these only save a round trip.
const nameSchema = z.object({
  displayName: z.string().trim().min(1, { error: 'Write your name as your team knows it.' }).max(100, { error: 'Use at most 100 characters.' }),
})
type NameValues = z.infer<typeof nameSchema>

const passwordSchema = z.object({
  currentPassword: z.string().min(1, { error: 'Enter your current password.' }),
  newPassword: z.string().min(8, { error: 'Use 8 or more characters.' }).max(72, { error: 'Use at most 72 characters.' }),
})
type PasswordValues = z.infer<typeof passwordSchema>

const UNREACHABLE = 'Settle could not be reached. Try again in a moment.'

/** Each person's own name and password, for every role (FR-01.7, D51). The email is how they sign in and stays fixed. */
export function ProfilePage() {
  const profile = useQuery({ queryKey: ['profile'], queryFn: fetchProfile })

  return (
    <div className="mx-auto flex max-w-[1180px] flex-col">
      <PageHeader title="Profile" description="Your name and how you sign in." />
      {profile.isPending ? (
        <LoadingState message="Loading your profile" />
      ) : profile.isError ? (
        <ErrorState message={profile.error.message} onRetry={() => profile.refetch()} />
      ) : (
        <div className="flex flex-col gap-6">
          <DetailsCard profile={profile.data} />
          <SignInCard profile={profile.data} />
        </div>
      )}
    </div>
  )
}

function DetailsCard({ profile }: { profile: Profile }) {
  const queryClient = useQueryClient()
  const { updateDisplayName } = useAuth()
  const form = useForm<NameValues>({
    resolver: zodResolver(nameSchema),
    defaultValues: { displayName: profile.displayName },
    mode: 'onBlur',
    reValidateMode: 'onBlur',
  })

  const onSubmit = form.handleSubmit(async ({ displayName }) => {
    try {
      const saved = await renameProfile(displayName)
      queryClient.setQueryData(['profile'], saved)
      updateDisplayName(saved.displayName)
      form.reset({ displayName: saved.displayName })
      toast.success('Your name is saved.')
    } catch (error) {
      if (error instanceof ApiRequestError && error.status < 500) showRequestErrors(form, error, ['displayName'])
      else form.setError('root', { message: UNREACHABLE })
    }
  })

  return (
    <Panel title="Your details">
      <div className="px-[19px] pb-[19px]">
        <Form {...form}>
          <form onSubmit={onSubmit} noValidate className="flex max-w-md flex-col gap-5">
            <FormField
              control={form.control}
              name="displayName"
              render={({ field }) => (
                <FormItem>
                  <FormLabel>Name</FormLabel>
                  <FormControl>
                    <Input autoComplete="name" {...field} />
                  </FormControl>
                  <FormDescription>Your team sees it on incidents, timelines and the audit log.</FormDescription>
                  <FormMessage />
                </FormItem>
              )}
            />
            <div className="flex flex-col gap-1.5">
              <span className="text-sm font-medium">Email</span>
              <span className="text-sm">{profile.email}</span>
              <span className="text-[13px] text-muted-foreground">You sign in with it, so it can't be changed here.</span>
            </div>
            {form.formState.errors.root && (
              <p role="alert" className="text-sm text-destructive">
                {form.formState.errors.root.message}
              </p>
            )}
            <div>
              <Button type="submit" disabled={form.formState.isSubmitting}>
                Save name
              </Button>
            </div>
          </form>
        </Form>
      </div>
    </Panel>
  )
}

function SignInCard({ profile }: { profile: Profile }) {
  const providers = profile.providers.map((provider) => PROVIDER_LABEL[provider] ?? provider)
  const withProviders = providers.join(' or ')

  return (
    <Panel title="Signing in">
      <div className="flex flex-col gap-5 px-[19px] pb-[19px]">
        <p className="text-[13px] text-muted-foreground">
          {profile.hasPassword
            ? `You sign in with your email and password${providers.length > 0 ? `, or with ${withProviders}` : ''}.`
            : `You sign in with ${withProviders || 'Google or GitHub'}, which looks after your password, so there is none to change here.`}
        </p>
        {profile.hasPassword && <PasswordForm />}
      </div>
    </Panel>
  )
}

function PasswordForm() {
  const { replaceToken } = useAuth()
  const form = useForm<PasswordValues>({
    resolver: zodResolver(passwordSchema),
    defaultValues: { currentPassword: '', newPassword: '' },
    mode: 'onBlur',
    reValidateMode: 'onBlur',
  })

  const onSubmit = form.handleSubmit(async ({ currentPassword, newPassword }) => {
    try {
      replaceToken(await changePassword(currentPassword, newPassword))
      form.reset()
      toast.success('Your password is changed. Every other session is signed out.')
    } catch (error) {
      // 429: too many wrong guesses; the message says when to try again.
      if (error instanceof ApiRequestError && error.status < 500) {
        if (error.status === 429) form.setError('root', { message: error.message })
        else showRequestErrors(form, error, ['currentPassword', 'newPassword'])
      } else {
        form.setError('root', { message: UNREACHABLE })
      }
    }
  })

  return (
    <Form {...form}>
      <form onSubmit={onSubmit} noValidate aria-label="Change password" className="flex max-w-md flex-col gap-5">
        <FormField
          control={form.control}
          name="currentPassword"
          render={({ field }) => (
            <FormItem>
              <FormLabel>Current password</FormLabel>
              <FormControl>
                <Input type="password" autoComplete="current-password" {...field} />
              </FormControl>
              <FormMessage />
            </FormItem>
          )}
        />
        <FormField
          control={form.control}
          name="newPassword"
          render={({ field }) => (
            <FormItem>
              <FormLabel>New password</FormLabel>
              <FormControl>
                <Input type="password" autoComplete="new-password" {...field} />
              </FormControl>
              <FormDescription>8 to 72 characters.</FormDescription>
              <FormMessage />
            </FormItem>
          )}
        />
        {form.formState.errors.root && (
          <p role="alert" className="text-sm text-destructive">
            {form.formState.errors.root.message}
          </p>
        )}
        <p className="text-[13px] text-muted-foreground">
          Changing it signs you out everywhere else. <Link to="/tokens" className="underline underline-offset-2">Access tokens</Link>{' '}
          keep working; revoke any you don't recognise.
        </p>
        <div>
          <Button type="submit" disabled={form.formState.isSubmitting}>
            Change password
          </Button>
        </div>
      </form>
    </Form>
  )
}
