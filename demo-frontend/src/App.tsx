import { useEffect, useMemo, useState } from 'react'
import './index.css'

interface Deployment {
  current_version: string
  previous_version: string | null
  deployed_at: string
  status: string
  database_config: { valid: boolean; host: string }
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

async function getJson(path: string) {
  const response = await fetch(path)
  if (!response.ok) throw new Error(`${response.status} ${response.statusText}`)
  return response.json()
}

export default function App() {
  const [status, setStatus] = useState<DemoStatus | null>(null)
  const [deployments, setDeployments] = useState<Array<{ current_version: string; deployed_at: string; status: string; action: string }>>([])
  const [error, setError] = useState('')

  const refresh = async () => {
    try {
      const [nextStatus, history] = await Promise.all([
        getJson('/demo/status?limit=50'),
        getJson('/demo/deployments?limit=20'),
      ])
      setStatus(nextStatus)
      setDeployments(history.deployments ?? [])
      setError('')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to retrieve Demo App telemetry')
    }
  }

  useEffect(() => {
    void refresh()
    const timer = window.setInterval(refresh, 3000)
    return () => window.clearInterval(timer)
  }, [])

  const activateHealthy = async () => {
    try {
      await fetch('/demo/reset', { method: 'POST' })
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Reset failed')
    }
    await refresh()
  }

  const activateV2 = async () => {
    try {
      await fetch('/demo/deploy/v2', { method: 'POST' })
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Scenario activation failed')
    }
    await refresh()
  }

  const reset = async () => {
    try {
      await fetch('/demo/reset', { method: 'POST' })
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Reset failed')
    }
    await refresh()
  }

  const generatedDeploymentLabel = useMemo(() => status?.deployment.current_version ?? 'unknown', [status])

  const runCheckout = async () => {
    try {
      await fetch('/checkout')
      await refresh()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Checkout request failed')
    }
  }

  return (
    <main className="demo-shell">
      <header className="demo-header">
        <div>
          <p className="eyebrow">PRODUCTION-LIKE APPLICATION</p>
          <h1>checkout-service</h1>
        </div>
        <div className={`status-pill ${status?.incident_active ? 'incident' : ''}`}>
          <span className="status-dot" />
          {status?.incident_active ? 'INCIDENT ACTIVE' : 'HEALTHY'}
        </div>
      </header>

      {error && <div className="error-banner">Unable to retrieve live telemetry: {error}</div>}

      <section className="hero-grid">
        <article className="health-card">
          <p className="card-label">CURRENT HEALTH</p>
          <h2 className={status?.health === 'pass' ? 'pass' : 'fail'}>{status?.health === 'pass' ? 'HEALTHY' : 'FAIL'}</h2>
          <div className="health-facts">
            <div><span>HTTP</span><strong>{status?.http_status ?? '—'}</strong></div>
            <div><span>Deployment</span><strong>{generatedDeploymentLabel}</strong></div>
            <div><span>Scenario</span><strong>{status?.scenario ?? '—'}</strong></div>
          </div>
        </article>

        <article className="metrics-card">
          <p className="card-label">LIVE TELEMETRY</p>
          <div className="metric-grid">
            <div><span>Requests</span><strong>{status?.request_count ?? 0}</strong></div>
            <div><span>Errors</span><strong>{status?.error_count ?? 0}</strong></div>
            <div><span>Error rate</span><strong>{((status?.error_rate ?? 0) * 100).toFixed(2)}%</strong></div>
            <div><span>Avg latency</span><strong>{((status?.average_latency_seconds ?? 0) * 1000).toFixed(1)} ms</strong></div>
          </div>
        </article>
      </section>

      <section className="control-grid">
        <article className="panel">
          <p className="card-label">DEMO SCENARIOS</p>
          <p>These controls call the real Demo App APIs. The resulting state and telemetry are collected from the running FastAPI service.</p>
          <div className="controls">
            <button onClick={activateHealthy}>Healthy</button>
            <button className="danger" onClick={activateV2}>Bad Deployment / v2</button>
            <button onClick={reset}>Reset / Recover</button>
            <button className="checkout" onClick={runCheckout}>Send Checkout Request</button>
          </div>
        </article>

        <article className="panel">
          <p className="card-label">DEPLOYMENT</p>
          <dl>
            <dt>Current version</dt><dd>{status?.deployment.current_version ?? '—'}</dd>
            <dt>Previous version</dt><dd>{status?.deployment.previous_version ?? '—'}</dd>
            <dt>Deployed</dt><dd>{status?.deployment.deployed_at ?? '—'}</dd>
            <dt>Status</dt><dd>{status?.deployment.status ?? '—'}</dd>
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
        <p className="card-label">RECENT APPLICATION LOGS</p>
        <div className="log-list">
          {status?.logs.length ? status.logs.map((entry, index) => (
            <div className="log-row" key={`${entry.timestamp}-${index}`}>
              <span className={entry.level === 'ERROR' ? 'log-error' : ''}>{entry.level}</span>
              <code>{entry.message}</code>
              <small>{entry.error_type || '—'} · {entry.deployment_version}</small>
            </div>
          )) : <p className="empty">No recent application logs.</p>}
        </div>
      </section>
    </main>
  )
}
