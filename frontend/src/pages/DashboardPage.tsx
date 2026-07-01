import { FormEvent, useEffect, useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { api } from '../lib/api'
import type { JobHuntSessionDetail, JobHuntSessionSummary, User } from '../types'

type DashboardSection = 'new-posting' | 'history' | 'profile' | 'settings'

const sectionButtons: Array<{ id: DashboardSection; label: string; description: string }> = [
  { id: 'new-posting', label: 'New Posting', description: 'Upload resume and generate matches' },
  { id: 'history', label: 'History', description: 'Review saved hunts and PDFs' },
  { id: 'profile', label: 'Profile', description: 'View user details and status' },
  { id: 'settings', label: 'Settings', description: 'Future preferences and controls' },
]

export function DashboardPage() {
  const navigate = useNavigate()
  const [user, setUser] = useState<User | null>(null)
  const [sessions, setSessions] = useState<JobHuntSessionSummary[]>([])
  const [selectedSession, setSelectedSession] = useState<JobHuntSessionDetail | null>(null)
  const [selectedSessionId, setSelectedSessionId] = useState<number | null>(null)
  const [activeSection, setActiveSection] = useState<DashboardSection>('new-posting')
  const [loading, setLoading] = useState(true)
  const [loadingSession, setLoadingSession] = useState(false)
  const [generating, setGenerating] = useState(false)
  const [error, setError] = useState('')
  const [jobTitle, setJobTitle] = useState('Software Engineer')
  const [city, setCity] = useState('Hyderabad')
  const [resumeFile, setResumeFile] = useState<File | null>(null)

  useEffect(() => {
    const token = localStorage.getItem('carreerpilote_token')
    if (!token) {
      navigate('/login')
      return
    }

    async function loadSessionDetail(sessionId: number) {
      setLoadingSession(true)
      try {
        const response = await api.get<JobHuntSessionDetail>(`/api/job-hunts/${sessionId}`)
        setSelectedSession(response.data)
      } finally {
        setLoadingSession(false)
      }
    }

    async function loadDashboard() {
      try {
        const [userResponse, sessionsResponse] = await Promise.all([
          api.get<User>('/api/auth/me'),
          api.get<JobHuntSessionSummary[]>('/api/job-hunts'),
        ])

        setUser(userResponse.data)
        setSessions(sessionsResponse.data)

        if (sessionsResponse.data.length > 0) {
          const latestSession = sessionsResponse.data[0]
          setSelectedSessionId(latestSession.id)
          await loadSessionDetail(latestSession.id)
        }
      } catch {
        localStorage.removeItem('carreerpilote_token')
        localStorage.removeItem('carreerpilote_user')
        navigate('/login')
      } finally {
        setLoading(false)
      }
    }

    void loadDashboard()
  }, [navigate])

  const selectedSessionLabel = useMemo(() => {
    if (!selectedSession) {
      return 'Start a new hunt to generate your first AI job set.'
    }

    return `${selectedSession.result_count} ranked jobs for ${selectedSession.title} in ${selectedSession.city}`
  }, [selectedSession])

  const refreshSessions = async (preferredSessionId?: number) => {
    const response = await api.get<JobHuntSessionSummary[]>('/api/job-hunts')
    setSessions(response.data)
    if (preferredSessionId) {
      setSelectedSessionId(preferredSessionId)
    }
  }

  const openSession = async (sessionId: number) => {
    setSelectedSessionId(sessionId)
    setLoadingSession(true)
    setError('')
    setActiveSection('history')
    try {
      const response = await api.get<JobHuntSessionDetail>(`/api/job-hunts/${sessionId}`)
      setSelectedSession(response.data)
    } catch {
      setError('Unable to load that hunt. Please try again.')
    } finally {
      setLoadingSession(false)
    }
  }

  const handleNewHunt = () => {
    setActiveSection('new-posting')
    setSelectedSession(null)
    setSelectedSessionId(null)
    setResumeFile(null)
    setError('')
    setJobTitle('Software Engineer')
    setCity('Hyderabad')
  }

  const handleGenerate = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setError('')

    if (!resumeFile) {
      setError('Please upload a resume PDF, DOCX, or TXT file.')
      return
    }

    setGenerating(true)
    try {
      const formData = new FormData()
      formData.append('job_title', jobTitle)
      formData.append('city', city)
      formData.append('resume_file', resumeFile)

      const response = await api.post<JobHuntSessionDetail>('/api/job-hunts', formData, {
        timeout: 300000,
      })
      setSelectedSession(response.data)
      setSelectedSessionId(response.data.id)
      setActiveSection('history')
      await refreshSessions(response.data.id)
      setSessions((currentSessions) => [response.data, ...currentSessions.filter((item) => item.id !== response.data.id)])
    } catch (submissionError) {
      const message = submissionError instanceof Error ? submissionError.message : 'Unable to generate job hunt results.'
      setError(message)
    } finally {
      setGenerating(false)
    }
  }

  const downloadPdf = async (sessionId: number, jobOrder: number, fileName: string) => {
    try {
      const response = await api.get(`/api/job-hunts/${sessionId}/jobs/${jobOrder}/pdf`, {
        responseType: 'blob',
      })
      const blobUrl = URL.createObjectURL(new Blob([response.data], { type: 'application/pdf' }))
      const anchor = document.createElement('a')
      anchor.href = blobUrl
      anchor.download = fileName
      anchor.click()
      URL.revokeObjectURL(blobUrl)
    } catch {
      setError('Unable to download the PDF for that job.')
    }
  }

  const handleLogout = () => {
    localStorage.removeItem('carreerpilote_token')
    localStorage.removeItem('carreerpilote_user')
    navigate('/')
  }

  const renderNewPosting = () => (
    <div className="dashboard-section-grid">
      <form className="hunt-form-card" onSubmit={handleGenerate}>
        <div className="section-title">
          <p className="eyebrow">New posting</p>
          <h3>Upload your resume and target a role.</h3>
        </div>

        <label className="file-input-card">
          <span>Resume file</span>
          <input
            type="file"
            accept=".pdf,.docx,.txt"
            onChange={(event) => setResumeFile(event.target.files?.[0] ?? null)}
          />
          <small>{resumeFile?.name ?? 'PDF, DOCX, or TXT resumes supported'}</small>
        </label>

        <div className="field-grid">
          <label>
            Job title
            <input
              type="text"
              value={jobTitle}
              onChange={(event) => setJobTitle(event.target.value)}
              placeholder="Software Engineer"
              required
            />
          </label>

          <label>
            City / state
            <input
              type="text"
              value={city}
              onChange={(event) => setCity(event.target.value)}
              placeholder="Hyderabad"
              required
            />
          </label>
        </div>

        {error ? <div className="error-banner">{error}</div> : null}

        <button className="primary-button generate-button" type="submit" disabled={generating}>
          {generating ? 'Generating your AI hunt...' : 'Generate top 5 jobs'}
        </button>
      </form>

      <section className="results-shell">
        <div className="section-title section-title--row">
          <div>
            <p className="eyebrow">AI results</p>
            <h3>{loadingSession ? 'Loading selected hunt...' : 'Your matched jobs and assets'}</h3>
          </div>
          <span className="results-chip">{selectedSession?.result_count ?? 0} jobs ready</span>
        </div>

        {!selectedSession ? (
          <div className="results-empty">
            <h4>No hunt selected yet</h4>
            <p>
              Create a new hunt or select one from history to see ranked jobs, tailored resume content, cover
              letters, company summaries, and interview questions.
            </p>
          </div>
        ) : (
          <div className="job-results-grid">
            {selectedSession.jobs.map((job) => (
              <article key={`${selectedSession.id}-${job.order}`} className="job-card">
                <div className="job-card-top">
                  <div>
                    <span className="job-company">{job.company}</span>
                    <h4>{job.title}</h4>
                    <p>{job.location}</p>
                  </div>
                  <div className="score-pill">{job.match_score}% match</div>
                </div>

                <p className="job-reason">{job.match_reason}</p>

                <div className="job-section">
                  <span className="job-section-label">About the company</span>
                  <p>{job.company_overview}</p>
                </div>

                <div className="job-section">
                  <span className="job-section-label">Tailored resume</span>
                  <p>{job.resume_snapshot}</p>
                  <ul>
                    {job.resume_bullets.map((bullet) => (
                      <li key={bullet}>{bullet}</li>
                    ))}
                  </ul>
                </div>

                <div className="job-section">
                  <span className="job-section-label">Cover letter preview</span>
                  <p className="prewrap">{job.cover_letter}</p>
                </div>

                <div className="job-section">
                  <span className="job-section-label">Popular interview questions</span>
                  <ol>
                    {job.interview_questions.map((question) => (
                      <li key={question}>{question}</li>
                    ))}
                  </ol>
                </div>

                <div className="job-card-actions">
                  {job.url ? (
                    <a href={job.url} target="_blank" rel="noreferrer" className="ghost-button">
                      Open posting
                    </a>
                  ) : null}
                  <button
                    type="button"
                    className="primary-button"
                    onClick={() => downloadPdf(selectedSession.id, job.order, `${job.company}-${job.title}.pdf`)}
                  >
                    Download PDF
                  </button>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  )

  const renderHistory = () => (
    <div className="dashboard-section-grid history-layout">
      <section className="results-shell history-panel">
        <div className="section-title section-title--row">
          <div>
            <p className="eyebrow">History</p>
            <h3>Saved hunts</h3>
          </div>
          <span className="results-chip">{sessions.length} total</span>
        </div>

        <div className="history-list history-list--wide">
          {sessions.length === 0 ? (
            <div className="history-empty">Your saved hunts will appear here after the first generation.</div>
          ) : (
            sessions.map((session) => (
              <button
                key={session.id}
                type="button"
                className={`history-item ${selectedSessionId === session.id ? 'history-item--active' : ''}`}
                onClick={() => openSession(session.id)}
              >
                <strong>{session.title}</strong>
                <span>
                  {session.city} • {session.result_count} jobs
                </span>
                <small>{new Date(session.created_at).toLocaleDateString()}</small>
              </button>
            ))
          )}
        </div>
      </section>

      <section className="results-shell">
        <div className="section-title section-title--row">
          <div>
            <p className="eyebrow">Selected hunt</p>
            <h3>{loadingSession ? 'Loading selected hunt...' : selectedSession?.title ?? 'Pick a hunt on the left'}</h3>
          </div>
          <span className="results-chip">{selectedSession?.city ?? 'No city selected'}</span>
        </div>

        {!selectedSession ? (
          <div className="results-empty">
            <h4>No hunt selected</h4>
            <p>Choose a saved hunt to review the top jobs, company notes, and downloadable PDFs.</p>
          </div>
        ) : (
          <div className="history-summary-card">
            <p>{selectedSessionLabel}</p>
            <p>
              This session contains {selectedSession.jobs.length} ranked jobs, each with a tailored resume,
              company overview, cover letter, and interview prep.
            </p>
          </div>
        )}
      </section>
    </div>
  )

  const renderProfile = () => (
    <div className="profile-grid">
      <section className="results-shell profile-card">
        <p className="eyebrow">Profile</p>
        <h3>{user?.full_name ?? 'Loading profile...'}</h3>
        <p>{user?.email ?? ''}</p>
        <div className="profile-stat-grid">
          <div>
            <span className="metric-value">{sessions.length}</span>
            <span className="metric-label">saved hunts</span>
          </div>
          <div>
            <span className="metric-value">{selectedSession?.result_count ?? 0}</span>
            <span className="metric-label">current matches</span>
          </div>
          <div>
            <span className="metric-value">AI</span>
            <span className="metric-label">job assistant</span>
          </div>
        </div>
      </section>

      <section className="results-shell profile-card">
        <p className="eyebrow">Current focus</p>
        <h3>{selectedSession?.title ?? 'No active hunt'}</h3>
        <p>{selectedSessionLabel}</p>
      </section>
    </div>
  )

  const renderSettings = () => (
    <div className="settings-grid">
      <section className="results-shell">
        <p className="eyebrow">Settings</p>
        <h3>Workspace preferences</h3>
        <p>These are placeholder controls for future notifications, export settings, and automation preferences.</p>
      </section>
    </div>
  )

  const renderSection = () => {
    switch (activeSection) {
      case 'history':
        return renderHistory()
      case 'profile':
        return renderProfile()
      case 'settings':
        return renderSettings()
      case 'new-posting':
      default:
        return renderNewPosting()
    }
  }

  return (
    <div className="page-shell dashboard-shell dashboard-layout dashboard-layout--sidebar">
      <aside className="sidebar-panel">
        <div className="sidebar-brand">
          <p className="eyebrow">CareerPilot AI</p>
          <h1>Job Hunt Command Center</h1>
          <p>Upload, match, review, and export from a single side navigation.</p>
        </div>

        <nav className="sidebar-nav">
          {sectionButtons.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`sidebar-nav-item ${activeSection === item.id ? 'sidebar-nav-item--active' : ''}`}
              onClick={() => setActiveSection(item.id)}
            >
              <span>{item.label}</span>
              <small>{item.description}</small>
            </button>
          ))}
        </nav>

        <div className="sidebar-actions">
          <button className="primary-button sidebar-primary" type="button" onClick={handleNewHunt}>
            New Hunt
          </button>
          <Link className="ghost-button sidebar-secondary" to="/">
            Landing Page
          </Link>
          <button className="ghost-button sidebar-secondary" type="button" onClick={handleLogout}>
            Logout
          </button>
        </div>

        <div className="sidebar-user-card">
          <span className="sidebar-label">Signed in as</span>
          <strong>{loading ? 'Loading...' : user?.full_name ?? 'Founder'}</strong>
          <span>{user?.email ?? ''}</span>
        </div>

        <div className="sidebar-footer-note">{sessions.length} saved hunts in SQLite</div>
      </aside>

      <main className="dashboard-main dashboard-main--sidebar">
        <header className="dashboard-hero">
          <div>
            <p className="eyebrow accent">Welcome back</p>
            <h2>{loading ? 'Loading your workspace...' : `Hello, ${user?.full_name ?? 'Founder'}`}</h2>
            <p className="dashboard-copy">{selectedSessionLabel}</p>
          </div>
          <div className="hero-metrics">
            <div>
              <span className="metric-value">5</span>
              <span className="metric-label">top matches</span>
            </div>
            <div>
              <span className="metric-value">PDF</span>
              <span className="metric-label">export per job</span>
            </div>
            <div>
              <span className="metric-value">Tabs</span>
              <span className="metric-label">left sidebar</span>
            </div>
          </div>
        </header>

        {renderSection()}
      </main>
    </div>
  )
}