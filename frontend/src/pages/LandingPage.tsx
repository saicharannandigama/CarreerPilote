import { Link } from 'react-router-dom'

const agentCards = [
  {
    title: 'Orchestrator',
    description: 'Reads your profile and turns the job hunt into a clean multi-step workflow.',
  },
  {
    title: 'Job Search Agent',
    description: 'Finds relevant roles and filters opportunities by fit, company, and location.',
  },
  {
    title: 'Resume Tailor Agent',
    description: 'Refines your resume so the most relevant experience shows up first.',
  },
  {
    title: 'Cover Letter Agent',
    description: 'Writes targeted letters aligned to the role and company context.',
  },
  {
    title: 'Interview Prep Agent',
    description: 'Generates likely questions and talking points before every interview.',
  },
]

const metrics = [
  { value: '5', label: 'specialized agents' },
  { value: '1', label: 'unified workspace' },
  { value: '10x', label: 'less manual switching' },
]

const steps = ['Upload resume', 'Set target role and city', 'Agents search and tailor', 'Prepare and review']

export function LandingPage() {
  return (
    <div className="page-shell landing-shell">
      <header className="topbar">
        <div>
          <p className="eyebrow">CareerPilot AI</p>
          <h1 className="brand-title">AI Multi-Agent Job Hunt Automation System</h1>
        </div>
        <nav className="topbar-actions">
          <Link className="ghost-button" to="/login">
            Login
          </Link>
          <Link className="primary-button" to="/signup">
            Sign up
          </Link>
        </nav>
      </header>

      <main className="landing-grid">
        <section className="hero-card hero-card--premium">
          <div className="hero-copy">
            <div className="hero-badge-row">
              <span className="hero-badge">Resume + role input</span>
              <span className="hero-badge">AI orchestration</span>
            </div>
            <p className="eyebrow accent">Built for serious job seekers and real outcomes</p>
            <h2>Upload your resume. Tell CareerPilot your target role. Let the agents do the heavy lifting.</h2>
            <p className="hero-text">
              CareerPilot coordinates job search, resume tailoring, cover letters, company analysis, and interview
              preparation from a single elegant command center.
            </p>
            <div className="cta-row">
              <Link className="primary-button" to="/signup">
                Get started
              </Link>
              <Link className="ghost-button" to="/login">
                Sign in
              </Link>
            </div>
            <div className="hero-note">
              Designed for fast-moving candidates who want a professional system, not a scattered checklist.
            </div>
          </div>

          <div className="hero-panel">
            <div className="status-badge">Orchestrator ready</div>
            <div className="hero-stack-title">What the system does</div>
            <div className="panel-stack">
              <div className="flow-card">
                <span className="flow-label">Input</span>
                <strong>Resume + target role + city</strong>
              </div>
              <div className="flow-card flow-card--accent">
                <span className="flow-label">Processing</span>
                <strong>Agents search, tailor, write, and prep</strong>
              </div>
              <div className="flow-card">
                <span className="flow-label">Output</span>
                <strong>Matches, tailored assets, and interview prep</strong>
              </div>
              <div className="stat-grid">
                {metrics.map((metric) => (
                  <div key={metric.label} className="stat-card">
                    <span className="stat-value">{metric.value}</span>
                    <span className="stat-label">{metric.label}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        <section className="section-block">
          <div className="section-heading">
            <p className="eyebrow">Agent team</p>
            <h3>Five specialists, one unified job hunt workflow.</h3>
          </div>
          <div className="feature-grid feature-grid--agents">
            {agentCards.map((feature) => (
              <article key={feature.title} className="feature-card feature-card--agent">
                <div className="agent-pill">AI Agent</div>
                <h3>{feature.title}</h3>
                <p>{feature.description}</p>
              </article>
            ))}
          </div>
        </section>

        <section className="workflow-card workflow-card--stacked">
          <div>
            <p className="eyebrow">How it works</p>
            <h3>A simple flow designed for speed, clarity, and less manual work.</h3>
          </div>
          <div className="workflow-steps workflow-steps--careerpilot">
            {steps.map((step, index) => (
              <span key={step}>
                <strong>{index + 1}.</strong> {step}
              </span>
            ))}
          </div>
        </section>

        <section className="outcomes-card">
          <div>
            <p className="eyebrow">Why it matters</p>
            <h3>CareerPilot turns a chaotic job search into a guided system.</h3>
          </div>
          <div className="outcomes-list">
            <div>
              <span className="outcome-title">Focus</span>
              <p>Stop juggling tabs and use one interface for the full application journey.</p>
            </div>
            <div>
              <span className="outcome-title">Speed</span>
              <p>Move from job discovery to tailored applications in a fraction of the usual time.</p>
            </div>
            <div>
              <span className="outcome-title">Confidence</span>
              <p>Get company insights and interview prep before every important step.</p>
            </div>
          </div>
        </section>
      </main>
    </div>
  )
}
