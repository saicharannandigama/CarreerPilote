import { FormEvent, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import axios from 'axios'

import { api } from '../lib/api'
import type { AuthPayload, AuthResponse, LoginPayload } from '../types'

type AuthPageProps = {
  mode: 'login' | 'signup'
}

export function AuthPage({ mode }: AuthPageProps) {
  const navigate = useNavigate()
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const isSignup = mode === 'signup'

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setLoading(true)

    try {
      console.info(`[auth] ${isSignup ? 'signup' : 'login'} started`, { email })
      const payload: AuthPayload | LoginPayload = isSignup
        ? { full_name: fullName, email, password }
        : { email, password }

      const endpoint = isSignup ? '/api/auth/signup' : '/api/auth/login'
      const response = await api.post<AuthResponse>(endpoint, payload)

      localStorage.setItem('carreerpilote_token', response.data.access_token)
      localStorage.setItem('carreerpilote_user', JSON.stringify(response.data.user))
      console.info(`[auth] ${isSignup ? 'signup' : 'login'} succeeded`, { email })
      navigate('/dashboard')
    } catch (submissionError) {
      let message = 'Authentication failed. Please try again.'

      if (axios.isAxiosError(submissionError)) {
        message =
          (submissionError.response?.data as { detail?: string } | undefined)?.detail ??
          submissionError.message ??
          message
      } else if (submissionError instanceof Error) {
        message = submissionError.message
      }

      console.error(`[auth] ${isSignup ? 'signup' : 'login'} failed`, submissionError)
      setError(message)
    } finally {
      setLoading(false)
      console.info(`[auth] ${isSignup ? 'signup' : 'login'} finished`, { email })
    }
  }

    return (
    <div className="page-shell auth-shell">
      <div className="auth-card">
        <div className="auth-brand">
          <p className="eyebrow accent">CarreerPilote AI</p>
          <h2>{isSignup ? 'Create your account' : 'Welcome back'}</h2>
          <p>
            {isSignup
              ? 'Set up your secure account and prepare the job hunt automation workspace.'
              : 'Sign in to continue to your dashboard.'}
          </p>
        </div>

        <form className="auth-form" onSubmit={handleSubmit}>
          {isSignup && (
            <label>
              Full name
              <input
                type="text"
                value={fullName}
                onChange={(event) => setFullName(event.target.value)}
                placeholder="Your name"
                required
              />
            </label>
          )}

          <label>
            Email
            <input
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="you@example.com"
              required
            />
          </label>

          <label>
            Password
            <input
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="Minimum 8 characters"
              required
            />
          </label>

          {error ? <div className="error-banner">{error}</div> : null}

          <button className="primary-button form-button" type="submit" disabled={loading}>
            {loading ? 'Processing...' : isSignup ? 'Create account' : 'Sign in'}
          </button>
        </form>

        <p className="auth-switch">
          {isSignup ? 'Already have an account?' : 'Need an account?'}{' '}
          <Link to={isSignup ? '/login' : '/signup'}>{isSignup ? 'Login' : 'Sign up'}</Link>
        </p>
      </div>
    </div>
  )
}
