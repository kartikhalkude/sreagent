import { useEffect, useState } from 'react'
import ReactMarkdown from 'react-markdown'
import './dashboard.css'
import './assistant.css'

const API = `${import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8080'}/api`

type Investigation = {
  status: string
  activity?: Array<{ timestamp: string; action: string; result: string }>
  report?: string
  approval?: string
  confidence?: string
  conclusion?: string
  recommended_action?: string
  before?: Record<string, string | number>
  observed?: string[]
  validation?: { before: Record<string, string | number>; after: Record<string, string | number>; fix_validated: boolean }
  llm?: {
    provider?: string
    model?: string
    status?: string
    technical_rca?: string
    business_update?: string
    recommendations?: string[]
    preventive_actions?: string[]
  }
}
type ChatMessage = { role: 'user' | 'assistant'; text: string; timestamp: string; markdown?: boolean }

async function getJson(path: string) { const response = await fetch(`${API}${path}`); if (!response.ok) throw new Error(await response.text()); return response.json() }
async function postJson(path: string, body?: unknown) { const response = await fetch(`${API}${path}`, { method:'POST', headers: body ? {'Content-Type':'application/json'} : undefined, body: body ? JSON.stringify(body) : undefined }); if (!response.ok) throw new Error(await response.text()); return response.json() }

function formatInvestigation(investigation: Investigation): string {
  const before = investigation.before ?? {}
  const llm = investigation.llm ?? {}
  const health = before.health ?? 'UNKNOWN'
  const deployment = before.deployment ?? 'unknown'
  const errorRate = typeof before.error_rate === 'number' ? `${(before.error_rate * 100).toFixed(2)}%` : (before.error_rate ?? 'unknown')
  const httpFailures = before.http_failures ?? 'unknown'
  const databaseErrors = before.database_errors ?? 'unknown'
  const latency = typeof before.latency === 'number' ? `${(before.latency * 1000).toFixed(0)} ms` : 'unknown'

  const sections = [
    `## Incident Status: ${investigation.status?.toUpperCase() === 'PROPOSED' ? 'Proposed incident' : (investigation.status || 'Unknown')}`,
    `**Service:** checkout-service`,
    `**Current deployment:** ${deployment}`,
    `## Root Cause`,
    investigation.conclusion || 'No evidence-backed root cause is available yet.',
    `## Evidence`,
    `- Health: ${String(health).toLowerCase()}`,
    `- Error rate: ${errorRate}`,
    `- HTTP 5xx: ${httpFailures}`,
    `- Database errors: ${databaseErrors}`,
    `- Latency: ${latency}`,
    ...(investigation.observed?.length ? ['**Observed telemetry**', ...investigation.observed.map((item) => `- ${item}`)] : []),
  ]

  if (llm.technical_rca) sections.push('## Technical RCA', llm.technical_rca)
  if (llm.business_update) sections.push('## Business Update', llm.business_update)
  if (llm.recommendations?.length) sections.push('## Recommendations', ...llm.recommendations.map((item) => `- ${item}`))
  if (llm.preventive_actions?.length) sections.push('## Preventive Actions', ...llm.preventive_actions.map((item) => `- ${item}`))

  sections.push(`## Confidence`, `${investigation.confidence || 'UNKNOWN'}`)
  sections.push(`## Recommended Action`, investigation.recommended_action || 'Continue investigation')
  if (investigation.status === 'proposed') sections.push('**Human approval is required before remediation.**')

  return sections.join('\n\n')
}

export default function App() {
  const [investigation, setInvestigation] = useState<Investigation>({ status:'idle', activity: [] })
  const [health, setHealth] = useState<any>({})
  const [metrics, setMetrics] = useState<any>({})
  const [incident, setIncident] = useState<any>({ active:false })
  const [deployments, setDeployments] = useState<any>({ deployments:[] })
  const [messages, setMessages] = useState<ChatMessage[]>([{ role:'assistant', text:'SRE workspace ready. Ask me to investigate checkout or show the current evidence.', timestamp:new Date().toISOString(), markdown:true }])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const refresh = async () => {
    const results = await Promise.allSettled([getJson('/health'), getJson('/metrics'), getJson('/incident'), getJson('/deployments'), getJson('/investigation')])
    if (results[0].status === 'fulfilled') setHealth(results[0].value)
    if (results[1].status === 'fulfilled') setMetrics(results[1].value)
    if (results[2].status === 'fulfilled') setIncident(results[2].value)
    if (results[3].status === 'fulfilled') setDeployments(results[3].value)
    if (results[4].status === 'fulfilled') setInvestigation(results[4].value)
  }

  useEffect(() => { void refresh(); const timer=window.setInterval(refresh,4000); return () => window.clearInterval(timer) }, [])

  const send = async () => {
    const text=input.trim(); if (!text) return
    setMessages((current)=>[...current,{role:'user',text,timestamp:new Date().toISOString()}]); setInput(''); setLoading(true); setError('')
    try {
      const result = await postJson('/chat',{message:text})
      const next = result.investigation as Investigation
      if (next) setInvestigation(next)
      const responseText = next?.status === 'proposed' || next?.conclusion
        ? formatInvestigation(next)
        : (result.message || next?.conclusion || 'The request is complete.')
      setMessages((current)=>[...current,{role:'assistant',text:responseText,timestamp:new Date().toISOString(),markdown:true}])
      await refresh()
    } catch(reason) { setError(reason instanceof Error ? reason.message : 'Chat request failed') } finally { setLoading(false) }
  }

  const approve = async () => {
    setLoading(true)
    try { const next=await postJson('/remediation/approve'); setInvestigation(next); setMessages((current)=>[...current,{role:'assistant',text:next.status==='resolved'?'## Rollback and Validation\n\nRollback approved and completed.\n\n**FIX VALIDATED**':'## Rollback Approved\n\nThe remediation or validation result is shown in evidence.',timestamp:new Date().toISOString(),markdown:true}]); await refresh() } catch(reason){setError(reason instanceof Error?reason.message:'Approval failed')} finally{setLoading(false)}
  }

  const reject = async () => { try { const next=await postJson('/remediation/reject'); setInvestigation(next); setMessages((current)=>[...current,{role:'assistant',text:'## Remediation Rejected\n\nNo rollback was executed. The deployment remains unchanged.',timestamp:new Date().toISOString(),markdown:true}]) } catch(reason){setError(reason instanceof Error?reason.message:'Rejection failed')} }

  return (
    <main className="assistant-shell">
      <aside className="assistant-sidebar">
        <div className="assistant-brand"><span>◎</span><strong>SRE Agent</strong></div>
        <button className="new-chat" onClick={() => setMessages([{role:'assistant',text:'New chat ready. What should I investigate?',timestamp:new Date().toISOString(),markdown:true}])}>＋ New investigation</button>
        <div className="sidebar-section"><small>CONNECTION</small><b>{health.available ? 'MCP telemetry connected' : 'Connecting telemetry'}</b></div>
        <div className="sidebar-section"><small>CURRENT INCIDENT</small><b className={incident.active?'danger':'healthy'}>{incident.active?'Incident active':'No active incident'}</b></div>
        <div className="sidebar-section"><small>SERVICE</small><b>checkout-service</b><span>{incident.deployment ?? health.body?.deployment_version ?? 'unknown'}</span></div>
        <div className="sidebar-section"><small>DEPLOYMENT HISTORY</small>{(deployments.deployments??[]).slice(0,4).map((item:any,index:number)=><div className="history-mini" key={index}><b>{item.current_version}</b><span>{item.status}</span></div>)}</div>
      </aside>

      <section className="chat-workspace">
        <header className="chat-header"><div><small>OPERATIONS ASSISTANT</small><strong>Checkout Service Investigation</strong></div></header>
        <div className="chat-stream">
          {messages.map((message,index)=><article className={`chat-message ${message.role}`} key={index}><div className="avatar">{message.role==='assistant'? 'AI':'YOU'}</div><div><small>{new Date(message.timestamp).toLocaleTimeString()}</small>{message.markdown ? <ReactMarkdown>{message.text}</ReactMarkdown> : <p>{message.text}</p>}{message.role==='assistant' && index===messages.length-1 && investigation.status==='proposed' && <div className="approval-row"><button className="approve" onClick={approve}>Approve Rollback</button><button className="reject" onClick={reject}>Reject</button></div>}</div></article>)}
          {loading && <article className="chat-message assistant"><div className="avatar">AI</div><div className="thinking"><span/><span/><span/> Correlating MCP evidence</div></article>}
          {error && <div className="chat-error">{error}</div>}
        </div>
        <div className="chat-composer"><input value={input} onChange={(event)=>setInput(event.target.value)} onKeyDown={(event)=>{if(event.key==='Enter') void send()}} placeholder="Ask about checkout incidents, evidence, or remediation..."/><button onClick={()=>void send()} disabled={loading}>Send</button></div>
      </section>

      <aside className="evidence-panel">
        <div className="evidence-title"><strong>Live Evidence</strong><span>REAL MCP</span></div>
        <div className="evidence-grid"><div><small>Deployment</small><b>{incident.deployment ?? 'unknown'}</b></div><div><small>Error rate</small><b>{((metrics.error_rate??0)*100).toFixed(2)}%</b></div><div><small>HTTP 5xx</small><b>{metrics.http_5xx ?? 0}</b></div><div><small>Latency</small><b>{((metrics.average_latency_seconds??0)*1000).toFixed(0)} ms</b></div></div>
        <div className="tool-status"><small>MCP TOOLS</small>{['get_service_health','get_recent_logs','get_metrics','get_error_rate','get_latency','get_current_deployment','get_incident_summary'].map((tool)=><div key={tool}><span>✓</span><b>{tool}</b></div>)}</div>
        <div className="activity-status"><small>AGENT ACTIVITY</small>{investigation.activity?.length ? investigation.activity.map((item,index)=><div key={index}><span>{item.result==='In progress'?'●':'✓'}</span><b>{item.action}</b><small>{item.result}</small></div>) : <p>No investigation activity yet.</p>}</div>
        {investigation.validation && <div className="validation-result"><small>FRESH VALIDATION</small><b className={investigation.validation.fix_validated?'healthy':'danger'}>{investigation.validation.fix_validated?'FIX VALIDATED':'FIX NOT VALIDATED'}</b><table><tbody>{['deployment','error_rate','http_failures','database_errors'].map((key)=><tr key={key}><td>{key}</td><td>{String(investigation.validation!.before[key]??'—')}</td><td>→ {String(investigation.validation!.after[key]??'—')}</td></tr>)}</tbody></table></div>}
      </aside>
    </main>
  )
}

