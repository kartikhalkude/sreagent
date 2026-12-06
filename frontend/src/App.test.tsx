import { render, screen, waitFor } from '@testing-library/react'
import '@testing-library/jest-dom/vitest'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'

beforeEach(() => {
  vi.restoreAllMocks()
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input)
    if (url.endsWith('/api/health')) return new Response(JSON.stringify({ available: true, status_code: 200, body: { status: 'pass', deployment_version: 'v1' } }), { status: 200 })
    if (url.endsWith('/api/metrics')) return new Response(JSON.stringify({ available: true, error_rate: 0, request_count: 10, average_latency_seconds: 0.02, http_2xx: 10, http_4xx: 0, http_5xx: 0, history: [] }), { status: 200 })
    if (url.endsWith('/api/incident')) return new Response(JSON.stringify({ active: false, deployment: 'v1', http_status: 200 }), { status: 200 })
    if (url.endsWith('/api/deployments')) return new Response(JSON.stringify({ available: true, deployments: [] }), { status: 200 })
    if (url.endsWith('/api/investigation')) return new Response(JSON.stringify({ status: 'idle', activity: [] }), { status: 200 })
    return new Response('{}', { status: 200 })
  }))
})

describe('SRE dashboard', () => {
  it('loads the dashboard and healthy service state', async () => {
    render(<App />)
    expect(screen.getByText('SRE AGENT')).toBeInTheDocument()
    await waitFor(() => expect(screen.getByText('✓ HEALTHY')).toBeInTheDocument())
    expect(screen.getByText('LIVE METRICS')).toBeInTheDocument()
  })

  it('provides investigation and demo controls', () => {
    render(<App />)
    expect(screen.getByText('Investigate Incident')).toBeInTheDocument()
    expect(screen.getByText('Trigger Demo Incident')).toBeInTheDocument()
    expect(screen.getByText('Reset Environment')).toBeInTheDocument()
  })
})
