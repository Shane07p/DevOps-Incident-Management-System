import { useQueryClient } from '@tanstack/react-query'
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import {
  exchangeOAuthCode,
  fetchMe,
  finishOAuthSignup as finishOAuthSignupRequest,
  login as loginRequest,
  logout as logoutRequest,
  signup as signupRequest,
  type SignupValues,
} from '@/api/auth'
import { setUnauthorizedHandler } from '@/api/client'
import { changePassword as changePasswordRequest } from '@/api/profile'
import type { LoginResponse, Org, User } from '@/api/schemas'
import { clearToken, readToken, writeToken } from '@/api/token'

type Status = 'loading' | 'authenticated' | 'anonymous'

interface AuthState {
  status: Status
  user: User | null
  org: Org | null
  login: (email: string, password: string) => Promise<User>
  signup: (values: SignupValues) => Promise<User>
  /** Redeems the one-time code a Google or GitHub sign-in ends with (D50). */
  exchangeOAuth: (code: string) => Promise<User>
  finishOAuthSignup: (code: string, values: { orgName: string; displayName: string }) => Promise<User>
  logout: () => Promise<void>
  /** Shows the name the person just saved on their profile. */
  updateDisplayName: (displayName: string) => void
  /** Changes the password and carries on with the token it hands back; every other session ends (D51). */
  changePassword: (currentPassword: string, newPassword: string) => Promise<void>
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [org, setOrg] = useState<Org | null>(null)
  const [status, setStatus] = useState<Status>(() => (readToken() ? 'loading' : 'anonymous'))
  const queryClient = useQueryClient()

  // Everything cached belongs to the session that loaded it: another person's incidents or
  // notifications must not show, even for a moment, after a sign-out or a sign-in (FR-01.5). Clearing
  // also drops queries still in flight, so a late answer for the old session lands nowhere.
  const forgetSession = useCallback(() => {
    void queryClient.cancelQueries()
    queryClient.clear()
  }, [queryClient])

  const signOutLocally = useCallback(() => {
    clearToken()
    forgetSession()
    setUser(null)
    setOrg(null)
    setStatus('anonymous')
  }, [forgetSession])

  // A saved token may have expired or been revoked; /me tells us before the app trusts it. The login
  // form shows meanwhile, so if someone signs in before /me answers, that answer is about a token
  // that is no longer ours, and is ignored.
  useEffect(() => {
    const token = readToken()
    if (!token) return
    fetchMe()
      .then((me) => {
        if (readToken() !== token) return
        setUser(me.user)
        setOrg(me.org)
        setStatus('authenticated')
      })
      .catch(() => {
        if (readToken() === token) signOutLocally()
      })
  }, [signOutLocally])

  // While a password change is in flight the server has already ended the old token, so a request answered with
  // 401 in that gap says nothing about this tab: the new token is on its way.
  const changingPassword = useRef(false)

  useEffect(() => {
    setUnauthorizedHandler(() => {
      if (!changingPassword.current) signOutLocally()
    })
    return () => setUnauthorizedHandler(null)
  }, [signOutLocally])

  const signIn = useCallback((response: LoginResponse) => {
    writeToken(response.token)
    forgetSession()
    setUser(response.user)
    setOrg(response.org)
    setStatus('authenticated')
    return response.user
  }, [forgetSession])

  const login = useCallback(async (email: string, password: string) => signIn(await loginRequest(email, password)), [signIn])

  const signup = useCallback(async (values: SignupValues) => signIn(await signupRequest(values)), [signIn])
  const exchangeOAuth = useCallback(async (code: string) => signIn(await exchangeOAuthCode(code)), [signIn])
  const finishOAuthSignup = useCallback(
    async (code: string, values: { orgName: string; displayName: string }) => signIn(await finishOAuthSignupRequest(code, values)),
    [signIn],
  )

  const logout = useCallback(async () => {
    // The server bumps the token version so the token stops working everywhere; sign out
    // locally even if that call fails.
    await logoutRequest().catch(() => undefined)
    signOutLocally()
  }, [signOutLocally])

  const updateDisplayName = useCallback((displayName: string) => {
    setUser((current) => (current ? { ...current, displayName } : current))
  }, [])

  // Same person, same org: the cache stays. An answer that arrives after this tab signed out, or after someone
  // else signed in, belongs to a session that is gone and is dropped.
  const changePassword = useCallback(async (currentPassword: string, newPassword: string) => {
    const startedWith = readToken()
    changingPassword.current = true
    try {
      const response = await changePasswordRequest(currentPassword, newPassword)
      if (readToken() !== startedWith) return
      writeToken(response.token)
      setUser(response.user)
      setOrg(response.org)
      setStatus('authenticated')
    } finally {
      changingPassword.current = false
    }
  }, [])

  const value = useMemo(
    () => ({ status, user, org, login, signup, exchangeOAuth, finishOAuthSignup, logout, updateDisplayName, changePassword }),
    [status, user, org, login, signup, exchangeOAuth, finishOAuthSignup, logout, updateDisplayName, changePassword],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider')
  return context
}
