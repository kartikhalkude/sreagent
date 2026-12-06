import { useEffect, useMemo, useState } from 'react'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import './dashboard.css'

const API = `${import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8080'}/api`

type Health = { available?: boolean; status_code?: number; body?: { status?: string; deployment_version?: string } }
type Metrics = { available?: boolean; error_rate?: number; request_count?: number; average_latency_seconds?: number; http_2xx?: number; http_4xx?: number; http_5xx?: number; history?: Array<{ timestamp: string; error_rate: number; request_count: number; latency: number }> }
type Deployment = { current_version?: string; previous_version?: string; deployed_at?: string; status?: string }
type DeploymentHistory = { available?: boolean; deployments?: Array<Deployment & { action?: string; timestamp?: string }> }
type Activity = { timestamp: string; action: string; result: string }
type LLMConfig = { provider: string; model: string; api_key_configured: boolean; api_key_masked?: string | null; connection: string; error?: string; status?: string; technical_rca?: string; business_update?: string; recommendations?: string[]; preventive_actions?: string[] }
type Investigation = { status: string; activity: Activity[]; report?: string; approval?: string; confidence?: string; conclusion?: string; llm?: LLMConfig; before?: Record<string, number | string>; validation?: { available: boolean; before: Record<string, number | string>; after: Record<string, number | string>; fix_validated: boolean }; remediation?: { action_executed: boolean; result: string } }

async function getJson(path: string) {
  const response = await fetch(`${API}${path}`)
  if (!response.ok) throw new Error(`${response.status} ${response.statusText}`)
  return response.json()
}

async function postJson(path: string) {
  const response = await fetch(`${API}${path}`, { method: 'POST' })
  if (!response.ok) throw new Error(await response.text())
  return response.json()
}

function App() {
  const [health, setHealth] = useState<Health>({})
  const [metrics, setMetrics] = useState<Metrics>({})
  const [incident, setIncident] = useState<{ active: boolean; http_status?: number; deployment?: string; started_at?: string }>()
  const [deployments, setDeployments] = useState<DeploymentHistory>({})
  const [investigation, setInvestigation] = useState<Investigation>({ status: 'idle', activity: [] })
  const [error, setError] = useState('')
  const [dialog, setDialog] = useState<'incident' | 'reset' | null>(null)
  const [llmConfig, setLLMConfig] = useState<LLMConfig>({ provider: 'openrouter', model: 'nvidia/nemotron-3-ultra:free', api_key_configured: false, connection: 'Not checked' })
  const [llmProvider, setLLMProvider] = useState('openrouter')
  const [llmModel, setLLMModel] = useState('nvidia/nemotron-3-ultra:free')
  const [llmToken, setLLMToken] = useState('')

  const refresh = async () => {
    const results = await Promise.allSettled([getJson('/health'), getJson('/metrics'), getJson('/incident'), getJson('/deployments'), getJson('/investigation')])
    const labels = ['health', 'metrics', 'incident', 'deployments', 'investigation']
    const failed = results.map((result, index) => result.status === 'rejected' ? labels[index] : null).filter(Boolean)
    setError(failed.length ? `Unavailable: ${failed.join(', ')}` : '')
    if (results[0].status === 'fulfilled') setHealth(results[0].value)
    if (results[1].status === 'fulfilled') setMetrics(results[1].value)
    if (results[2].status === 'fulfilled') setIncident(results[2].value)
    if (results[3].status === 'fulfilled') setDeployments(results[3].value)
    if (results[4].status === 'fulfilled') setInvestigation(results[4].value)
  }

  useEffect(() => { void refresh(); void refreshLLM(); const timer = window.setInterval(refresh, 4000); return () => window.clearInterval(timer) }, [])

  const active = incident?.active ?? false
  const currentVersion = health.body?.deployment_version ?? incident?.deployment ?? 'unknown'
  const deploymentHealth = active ? 'INCIDENT' : health.available ? 'HEALTHY' : 'UNKNOWN'
  const chartData = useMemo(() => (metrics.history ?? []).map((point) => ({ ...point, rate: +(point.error_rate * 100).toFixed(2), time: new Date(point.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) })), [metrics.history])

  const investigate = async () => { setError(''); try { setInvestigation({ status: 'investigating', activity: [] }); setInvestigation(await postJson('/investigate')) } catch (e) { setError(e instanceof Error ? e.message : 'Investigation failed') } }
  const approve = async () => { setError(''); try { setInvestigation(await postJson('/remediation/approve')) } catch (e) { setError(e instanceof Error ? e.message : 'Remediation approval failed') } }
  const reject = async () => { setError(''); try { setInvestigation(await postJson('/remediation/reject')) } catch (e) { setError(e instanceof Error ? e.message : 'Remediation rejection failed') } }
  const trigger = async () => { setDialog(null); try { await postJson('/incident/trigger'); await refresh() } catch (e) { setError(e instanceof Error ? e.message : 'Incident trigger failed') } }
  const reset = async () => { setDialog(null); try { await postJson('/reset'); await refresh() } catch (e) { setError(e instanceof Error ? e.message : 'Reset failed') } }

  const refreshLLM = async () => {
    try {
      const config = await getJson('/llm/config') as LLMConfig
      setLLMConfig(config)
      setLLMProvider(config.provider)
      setLLMModel(config.model)
    } catch {
      setLLMConfig((current) => ({ ...current, connection: 'Unavailable' }))
    }
  }

  const saveLLM = async () => {
    setError('')
    try {
      const response = await fetch(`${API}/llm/config`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ provider: llmProvider, model: llmModel, api_key: llmToken }),
      })
      if (!response.ok) throw new Error(await response.text())
      const config = await response.json() as LLMConfig
      setLLMConfig(config)
      setLLMToken('')
    } catch (e) {
      setError(e instanceof Error ? e.message : 'LLM configuration failed')
    }
  }

  const downloadReport = () => {
    if (!investigation.report) return
    const blob = new Blob([investigation.report], { type: 'text/plain' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a'); link.href = url; link.download = 'checkout-service-incident-report.txt'; link.click(); URL.revokeObjectURL(url)
  }

  return (
    <main className="shell">
      <header className="topbar">
        <div><div className="brand">SRE AGENT</div><div className="operational"><span>●</span> Operational</div></div>
        <div className="top-meta"><div><small>SERVICE</small><strong>checkout-service</strong></div><div><small>CURRENT DEPLOYMENT</small><strong>{currentVersion}</strong></div><div><small>OVERALL HEALTH</small><strong className={active ? 'danger' : 'healthy'}>{deploymentHealth}</strong></div></div>
        <button className="primary" onClick={investigate} disabled={investigation.status === 'investigating'}>Investigate Incident</button>
      </header>

      {error && <div className="banner error-banner">{error}</div>}

      <section className="lifecycle">
        {[['HEALTHY', 'healthy'], ['INCIDENT', active ? 'active' : ''], ['INVESTIGATION', investigation.status === 'investigating' ? 'active' : ''], ['ROOT CAUSE', investigation.status === 'proposed' ? 'active' : ''], ['APPROVAL', investigation.approval === 'WAITING' ? 'active' : ''], ['REMEDIATION', investigation.status === 'remediating' ? 'active' : ''], ['VALIDATION', investigation.status === 'validating' ? 'active' : ''], ['RESOLVED', investigation.status === 'resolved' ? 'resolved' : '']].map(([label, state], i) => <div className={`life-step ${state}`} key={label}><span>{i + 1}</span>{label}</div>)}
      </section>

      <section className="grid health-grid">
        <article className={`card health-card ${active ? 'incident' : ''}`}>
          <div className="card-title">SERVICE HEALTH</div>
          <div className={`health-main ${active ? 'danger' : 'healthy'}`}>{active ? '⚠ INCIDENT' : health.available ? '✓ HEALTHY' : '— UNAVAILABLE'}</div>
          <div className="health-values"><div><span>HTTP</span><strong>{health.status_code ?? '—'}</strong></div><div><span>HEALTH</span><strong>{health.body?.status?.toUpperCase() ?? 'UNKNOWN'}</strong></div><div><span>DEPLOYMENT</span><strong>{currentVersion}</strong></div></div>
          <div className="last-checked">Last checked: {new Date().toLocaleTimeString()}</div>
        </article>

        <article className="card metrics-card">
          <div className="card-title">LIVE METRICS</div>
          <div className="metric-row"><div><span>Request count</span><strong>{metrics.request_count ?? '—'}</strong></div><div><span>Error rate</span><strong>{metrics.available ? `${((metrics.error_rate ?? 0) * 100).toFixed(2)}%` : '—'}</strong></div><div><span>Latency avg</span><strong>{metrics.available ? `${((metrics.average_latency_seconds ?? 0) * 1000).toFixed(0)} ms` : '—'}</strong></div></div>
          <div className="status-counts"><span>2xx <b>{metrics.http_2xx ?? 0}</b></span><span>4xx <b>{metrics.http_4xx ?? 0}</b></span><span>5xx <b>{metrics.http_5xx ?? 0}</b></span></div>
          <div className="chart"><ResponsiveContainer width="100%" height="100%"><AreaChart data={chartData}><defs><linearGradient id="error" x1="0" y1="0" x2="0" y2="1"><stop offset="5%" stopColor="#ef4444" stopOpacity={0.35}/><stop offset="95%" stopColor="#ef4444" stopOpacity={0}/></linearGradient></defs><CartesianGrid stroke="#243044" strokeDasharray="3 3"/><XAxis dataKey="time" tick={{ fill:'#8290a5', fontSize:10 }} /><YAxis tick={{ fill:'#8290a5', fontSize:10 }} /><Tooltip/><Area type="monotone" dataKey="rate" name="Error rate %" stroke="#ef4444" fill="url(#error)" /></AreaChart></ResponsiveContainer></div>
        </article>
      </section>

      {active && <section className="incident-banner"><div><small>INCIDENT DETECTED</small><strong>checkout-service · HTTP 503 · Deployment {incident?.deployment}</strong></div><button onClick={investigate}>Investigate</button></section>}

      <section className="grid lower-grid">
        <article className="card timeline-card"><div className="card-title">DEPLOYMENT TIMELINE</div><div className="timeline">{(deployments.deployments ?? []).slice(0,5).map((item, index) => <div className="timeline-row" key={`${item.timestamp}-${index}`}><div className={`version-dot ${item.status === 'degraded' ? 'bad' : ''}`}>{item.current_version}</div><div><strong>{item.action ?? 'deployment'}</strong><span>{item.timestamp ? new Date(item.timestamp).toLocaleString() : 'Timestamp unavailable'}</span></div><b className={item.status === 'degraded' ? 'danger' : 'healthy'}>{item.status}</b></div>)}</div></article>

        <article className="card activity-card"><div className="card-title">AGENT ACTIVITY</div><div className="activity-list">{investigation.activity?.length ? investigation.activity.map((item, index) => <div className="activity-row" key={index}><time>{new Date(item.timestamp).toLocaleTimeString()}</time><span>{item.result === 'In progress' ? '→' : '✓'}</span><div><strong>{item.action}</strong><small>{item.result}</small></div></div>) : <div className="empty">Waiting for investigation</div>}</div></article>
      </section>

      <section className="grid report-grid">
        <article className="card investigation-card"><div className="card-heading"><div className="card-title">AI INVESTIGATION</div>{investigation.status && <span className="badge">{investigation.status.toUpperCase()}</span>}</div>{investigation.report ? <><div className="root"><small>ROOT CAUSE</small><strong>{investigation.conclusion}</strong></div>{investigation.llm && <div className="confidence"><span>LLM {investigation.llm.provider}</span><b>{investigation.llm.model}</b></div>}{investigation.llm?.business_update && <div className="approval-box"><small>BUSINESS UPDATE</small><p>{investigation.llm.business_update}</p></div>}<div className="confidence"><span>CONFIDENCE</span><b>{investigation.confidence}</b></div><button className="secondary" onClick={downloadReport}>Download Report</button><button className="secondary copy" onClick={() => void navigator.clipboard.writeText(investigation.report ?? '')}>Copy Report</button></> : <div className="empty">Run an investigation to collect MCP evidence.</div>}</article>

        {investigation.approval === 'WAITING' && investigation.status === 'proposed' && <article className="card approval-card"><div className="card-title">REMEDIATION APPROVAL</div><div className="approval-box"><small>PROPOSED</small><strong>Rollback v2 → v1</strong><p>Low risk · restore previously healthy database configuration</p></div><div className="approval-actions"><button className="approve" onClick={approve}>APPROVE ROLLBACK</button><button className="reject" onClick={reject}>REJECT</button></div></article>}

        {investigation.validation && <article className="card validation-card"><div className="card-title">FIX VALIDATION</div><table><thead><tr><th></th><th>BEFORE</th><th>AFTER</th></tr></thead><tbody>{['deployment','health','http_status','error_rate','http_failures','latency','database_errors'].map((key) => <tr key={key}><td>{key.replaceAll('_',' ')}</td><td>{String(investigation.validation!.before[key] ?? '—')}</td><td>{String(investigation.validation!.after[key] ?? '—')}</td></tr>)}</tbody></table><div className={investigation.validation.fix_validated ? 'validation-pass' : 'validation-fail'}>{investigation.validation.fix_validated ? '✓ FIX VALIDATED' : 'FIX NOT VALIDATED'}</div></article>}
      </section>

      <section className="grid llm-grid">
        <article className="card llm-card">
          <div className="card-title">LLM CONFIGURATION</div>
          <div className="llm-status">
            <div><span>Provider</span><strong>{llmConfig.provider}</strong></div>
            <div><span>Model</span><strong>{llmConfig.model}</strong></div>
            <div><span>API Key</span><strong>{llmConfig.api_key_configured ? `Configured ✓ ${llmConfig.api_key_masked ?? ''}` : 'Not configured ⚠'}</strong></div>
            <div><span>Connection</span><strong className={llmConfig.connection === 'Available' ? 'healthy' : llmConfig.connection === 'Unavailable' ? 'danger' : ''}>{llmConfig.connection}</strong></div>
          </div>
          <div className="llm-form">
            <label>LLM Provider<select value={llmProvider} onChange={(event) => setLLMProvider(event.target.value)}><option value="openrouter">OpenRouter</option><option value="gemini">Gemini</option></select></label>
            <label>Model<input value={llmModel} onChange={(event) => setLLMModel(event.target.value)} placeholder="nvidia/nemotron-3-ultra:free" /></label>
            <label>API Token<input type="password" value={llmToken} onChange={(event) => setLLMToken(event.target.value)} placeholder={llmConfig.api_key_configured ? 'Leave blank to keep existing token' : 'Enter provider API token'} /></label>
            <button className="primary" onClick={saveLLM}>Save Configuration</button>
          </div>
        </article>
      </section>

      <footer><button onClick={() => setDialog('incident')}>Trigger Demo Incident</button><button className="reset" onClick={() => setDialog('reset')}>Reset Environment</button></footer>

      {dialog && <div className="modal-backdrop"><div className="modal" role="dialog"><h2>{dialog === 'incident' ? 'Trigger the real demo incident?' : 'Reset the demo environment?'}</h2><p>{dialog === 'incident' ? 'This will move checkout-service to faulty v2 and generate real HTTP 503 responses.' : 'This will restore healthy v1 and verify the service state.'}</p><div><button onClick={() => setDialog(null)}>Cancel</button><button className="primary" onClick={dialog === 'incident' ? trigger : reset}>{dialog === 'incident' ? 'Trigger Incident' : 'Reset'}</button></div></div></div>}
    </main>
  )
}

export default App
