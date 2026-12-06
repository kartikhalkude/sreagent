import { useEffect, useMemo, useState } from 'react'
import './index.css'

interface Deployment {
  current_version: string
  previous_version: string | null
  deployed_at: string
  status: string
  active_scenario: string
  database_config: { valid: boolean; host: string }
  application_config: { valid: boolean; source: string }
  dependency: { name: string; status: string; latency_ms: number }
}

interface DemoStatus {
  service: string
  health: string
  http_status: number
  deployment: Deployment
  scenario: string
  request_count: number
  error_count: number
  error_rate: number
  average_latency_seconds: number
  logs: Array<{ timestamp: string | number; level: string; message: string; error_type: string | null; deployment_version: string }>
  incident_active: boolean
}

interface Scenario { name: string; description: string }

const DEMO_API_URL = (
  import.meta.env.VITE_API_URL?.trim()
  || (import.meta.env.PROD
    ? 'https://demo-app-ayke.onrender.com'
    : 'http://127.0.0.1:8080')
).replace(/\/$/, '')

async function apiFetch(path: string, options?: RequestInit) {
  const response = await fetch(`${DEMO_API_URL}${path}`, options)
  if (!response.ok) throw new Error(`${response.status} ${response.statusText}`)
  return response
}

async function getJson(path: string) {
  const response = await apiFetch(path)
  return response.json()
}

const scenarioLabels: Record<string, string> = {
  healthy: 'Healthy',
  bad_deployment: 'Bad Deployment',
  high_latency: 'High Latency',
  dependency_failure: 'Dependency Failure',
  invalid_configuration: 'Invalid Configuration',
  error_spike: 'Error Spike',
  traffic_spike: 'Traffic Spike',
}

export default function App() {
  const [status, setStatus] = useState<DemoStatus | null>(null)
  const [scenarios, setScenarios] = useState<Scenario[]>([])
  const [deployments, setDeployments] = useState<Array<{ current_version: string; deployed_at: string; status: string; action: string }>>([])
  const [error, setError] = useState('')
  const [generating, setGenerating] = useState(false)

  const refresh = async () => {
    try {
      const [nextStatus, history, scenarioList] = await Promise.all([
        getJson('/demo/status?limit=50'),
        getJson('/demo/deployments?limit=20'),
        getJson('/demo/scenarios'),
      ])
      setStatus(nextStatus)
      setDeployments(history.deployments ?? [])
      setScenarios(scenarioList.scenarios ?? [])
      setError('')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to retrieve live telemetry')
    }
  }

  useEffect(() => {
    void refresh()
    const timer = window.setInterval(refresh, 3000)
    return () => window.clearInterval(timer)
  }, [])

  const activateScenario = async (name: string) => {
    try {
      await apiFetch(`/demo/scenario/${name}`, { method: 'POST' })
      await refresh()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Scenario activation failed')
    }
  }

  const reset = async () => activateScenario('healthy')

  const generateTraffic = async (count = 20) => {
    setGenerating(true)
    try {
      await Promise.all(Array.from({ length: count }, () => apiFetch('/checkout')))
      await refresh()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Traffic generation failed')
    } finally {
      setGenerating(false)
    }
  }

  const activeScenario = useMemo(() => status?.scenario ?? 'healthy', [status])

  return (
    <main className="demo-shell">
      <header className="demo-header">
        <div>
          <p className="eyebrow">PRODUCTION APPLICATION</p>
          <h1>Checkout Service</h1>
        </div>
        <div className={`status-pill ${status?.incident_active ? 'incident' : ''}`}>
          <span className="status-dot" />
          {status?.incident_active ? 'DEGRADED' : 'HEALTHY'}
        </div>
      </header>

      {error && <div className="error-banner">{error}</div>}

      <section className="hero-grid">
        <article className="health-card">
          <p className="card-label">CURRENT SERVICE</p>
          <h2 className={status?.health === 'pass' ? 'pass' : 'fail'}>{status?.health === 'pass' ? 'HEALTHY' : 'DEGRADED'}</h2>
          <div className="health-facts">
            <div><span>Deployment</span><strong>{status?.deployment.current_version ?? '—'}</strong></div>
            <div><span>HTTP</span><strong>{status?.http_status ?? '—'}</strong></div>
            <div><span>Active scenario</span><strong>{scenarioLabels[activeScenario] ?? activeScenario}</strong></div>
          </div>
        </article>

        <article className="metrics-card">
          <p className="card-label">LIVE TELEMETRY</p>
          <div className="metric-grid">
            <div><span>Requests</span><strong>{status?.request_count ?? 0}</strong></div>
            <div><span>Error rate</span><strong>{((status?.error_rate ?? 0) * 100).toFixed(2)}%</strong></div>
            <div><span>HTTP 5xx</span><strong>{status?.error_count ?? 0}</strong></div>
            <div><span>Latency</span><strong>{((status?.average_latency_seconds ?? 0) * 1000).toFixed(1)} ms</strong></div>
          </div>
        </article>
      </section>

      <section className="control-grid">
        <article className="panel">
          <p className="card-label">INCIDENT SCENARIOS</p>
          <p>Activate deterministic Demo App behavior. The SRE Agent discovers the incident from live telemetry.</p>
          <div className="scenario-grid">
            {scenarios.map((scenario) => (
              <button key={scenario.name} className={activeScenario === scenario.name || (activeScenario === 'bad-deployment-v2' && scenario.name === 'bad_deployment') ? 'scenario-active' : ''} onClick={() => void activateScenario(scenario.name)}>
                <strong>{scenarioLabels[scenario.name] ?? scenario.name}</strong>
                <small>{scenario.description}</small>
              </button>
            ))}
          </div>
          <div className="controls">
            <button className="checkout" onClick={() => void generateTraffic(20)} disabled={generating}>{generating ? 'Generating...' : 'Generate Traffic'}</button>
            <button onClick={() => void reset}>Reset to Healthy</button>
          </div>
        </article>

        <article className="panel">
          <p className="card-label">DEPENDENCIES & CONFIGURATION</p>
          <dl>
            <dt>Database</dt><dd>{status?.deployment.database_config.valid ? 'Connected' : 'Failed'}</dd>
            <dt>Application Config</dt><dd>{status?.deployment.application_config.valid ? 'Valid' : 'Invalid'}</dd>
            <dt>Dependency</dt><dd>{status?.deployment.dependency.status ?? '—'}</dd>
            <dt>Dependency Latency</dt><dd>{status?.deployment.dependency.latency_ms ?? 0} ms</dd>
          </dl>
        </article>
      </section>

      <section className="timeline-panel panel">
        <p className="card-label">DEPLOYMENT HISTORY</p>
        <div className="timeline">
          {deployments.length ? deployments.slice(0, 8).map((item, index) => (
            <div className="timeline-row" key={`${item.deployed_at}-${index}`}>
              <span className={item.status === 'degraded' ? 'bad-dot' : 'good-dot'}>{item.current_version}</span>
              <div><strong>{item.action || 'deployment'}</strong><small>{item.deployed_at}</small></div>
              <b>{item.status}</b>
            </div>
          )) : <p className="empty">No deployment history available.</p>}
        </div>
      </section>

      <section className="logs-panel panel">
        <p className="card-label">RECENT SERVICE EVENTS</p>
        <div className="log-list">
          {status?.logs.length ? status.logs.map((entry, index) => (
            <div className="log-row" key={`${entry.timestamp}-${index}`}>
              <span className={entry.level === 'ERROR' ? 'log-error' : ''}>{entry.level}</span>
              <code>{entry.message}</code>
              <small>{entry.error_type || '—'} · {entry.deployment_version}</small>
            </div>
          )) : <p className="empty">No recent service events.</p>}
        </div>
      </section>
    </main>
  )
}
