import { useMemo, useState, useEffect } from 'react'
import { initialNodes, links, networks, mockEvidence, mockHypotheses, mockInvestigatorChats, mockChallengerObjections, mockRemediationFixes, mockDomainPerformance, mockTopCases, mockRecentRuns } from './data.js'

const tabs = ['Home', 'Console', 'Current Run', 'Benchmark', 'Fault Injection Console']
const faultSequence = ['sw-02', 'api-01', 'edge-04']
const logLines = [
  '12:44:03  Signal received · packet loss threshold breached at Switch 02',
  '12:44:06  Correlation engine · upstream latency pattern confirmed',
  '12:44:10  Impact path · API Service inheriting connection retries',
  '12:44:14  Root-cause hypothesis · switch port saturation (92% confidence)',
  '12:44:18  Recommendation · shift traffic and inspect interface counters',
]

function Icon({ name, size = 18 }) {
  const common = { width: size, height: size, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.8, strokeLinecap: 'round', strokeLinejoin: 'round' }
  const paths = { activity: <><path d="M3 12h4l3-8 4 16 3-8h4" /></>, nodes: <><circle cx="5" cy="12" r="2" /><circle cx="19" cy="5" r="2" /><circle cx="19" cy="19" r="2" /><path d="m7 11 10-5M7 13l10 5" /></>, bolt: <path d="m13 2-9 12h7l-1 8 10-13h-7z" />, report: <><path d="M6 2h9l3 3v17H6z" /><path d="M14 2v4h4M9 12h6M9 16h6" /></>, download: <><path d="M12 3v12M7 10l5 5 5-5M5 21h14" /></>, send: <><path d="m22 2-7 20-4-9-9-4zM22 2 11 13" /></>, chevron: <path d="m9 18 6-6-6-6" />, check: <path d="m5 12 4 4L19 6" /> }
  return <svg {...common}>{paths[name]}</svg>
}

function Topology({ nodes, selectedId, onSelect, faultActive }) {
  const byId = Object.fromEntries(nodes.map(n => [n.id, n]))
  return <section className="topology-panel" aria-label="Live network topology">
    <div className="panel-top"><div><span className="eyebrow live-dot">Live topology</span><h2>Network pulse</h2></div><span className="node-count"><span /> {nodes.length} nodes online</span></div>
    <div className="map-shell">
      <div className="map-glow" />
      <svg className="topology" viewBox="0 0 100 100" preserveAspectRatio="none" aria-label="Interactive network topology">
        <defs><linearGradient id="linkStroke" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stopColor="#433b39" /><stop offset="50%" stopColor="#b9afaa" /><stop offset="100%" stopColor="#433b39" /></linearGradient><filter id="redGlow"><feGaussianBlur stdDeviation="1.1" result="blur" /><feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge></filter></defs>
        {links.map(([start, end]) => <line key={`${start}-${end}`} className={byId[start].status === 'fault' && byId[end].status === 'fault' ? 'link danger-link' : 'link'} x1={byId[start].x} y1={byId[start].y} x2={byId[end].x} y2={byId[end].y} />)}
        {nodes.map(node => <g className={`topology-node ${node.status} ${selectedId === node.id ? 'selected' : ''}`} key={node.id} transform={`translate(${node.x} ${node.y})`} onClick={() => onSelect(node.id)} role="button" tabIndex="0" onKeyDown={(e) => e.key === 'Enter' && onSelect(node.id)}>
          <circle className="node-halo" r="6.2" /><circle className="node-orbit" r="4.8" /><circle className="node-body" r="3.5" filter={node.status === 'fault' ? 'url(#redGlow)' : undefined} /><circle className="node-core" r="1" />
          <text y="9" textAnchor="middle">{node.id.toUpperCase()}</text>
        </g>)}
      </svg>
      <div className="topology-key"><span><i className="key-normal" /> Normal</span><span><i className="key-alert" /> Anomaly</span></div>
      {faultActive && <div className="fault-banner"><Icon name="bolt" size={14} /> Anomaly propagation detected</div>}
    </div>
    <p className="map-hint">Select a node to inspect its live telemetry.</p>
  </section>
}

function Home() {
  const [progress, setProgress] = useState(0)

  useEffect(() => {
    const timer = setInterval(() => {
      setProgress(p => {
        if (p >= 100) {
          clearInterval(timer)
          return 100
        }
        return p + 2
      })
    }, 40)
    return () => clearInterval(timer)
  }, [])

  return (
    <div className="verdict-home-container">
      <div className="verdict-home-content">
        <div className="scales-logo-container">
          <svg className="scales-logo-svg" viewBox="0 0 32 32" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
            <circle cx="16" cy="16" r="13" stroke="currentColor" strokeWidth="1" fill="none" />
            <path d="M5 17h5l3-7 4 13 3-6h7" stroke="currentColor" strokeWidth="1.8" fill="none" />
            <circle cx="13" cy="10" r="1.6" fill="currentColor" stroke="none" />
            <circle cx="20" cy="23" r="1.6" fill="currentColor" stroke="none" />
          </svg>
        </div>
        
        <h1 className="verdict-title">PULSE POINT</h1>
        <p className="verdict-subtitle">AI-powered root cause investigation</p>

        <div className="verdict-badges">
          <span className="verdict-badge">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>
            Evidence-driven
          </span>
          <span className="verdict-badge">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M22 12h-4l-3 9L9 3l-3 9H2"/></svg>
            Causality-first
          </span>
          <span className="verdict-badge">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="10"/><path d="M12 8v4l3 3"/></svg>
            Uncertainty-aware
          </span>
          <span className="verdict-badge">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="m5 12 4 4L19 6"/></svg>
            Actionable outcomes
          </span>
        </div>

        <div className="verdict-progress-box">
          <div className="progress-status-row">
            <span>{progress < 100 ? 'Initializing pipeline orchestration...' : 'Pipeline orchestration ready'}</span>
          </div>
          
          <div className="progress-bar-track">
            <div className="progress-bar-fill" style={{ width: `${progress}%` }} />
          </div>

          <div className="progress-meta-row">
            <span>Connecting to backend • localhost:8080</span>
            <span className="healthy-badge">Healthy</span>
          </div>
        </div>

        <div className="verdict-home-footer">
          pulse point v1.2 • All systems operational
        </div>
      </div>
    </div>
  )
}


function Metrics({ node }) { if (!node) return <div className="left-content metrics-empty"><span className="eyebrow">Node telemetry</span><div className="node-title"><div className="node-symbol"><Icon name="nodes" /></div><div><h1>Click on a node</h1><p>Select a node in the live topology to see its metrics.</p></div></div></div>; const jitter = node.status === 'fault' ? 32 : 2; return <div className="left-content"><span className="eyebrow">Node telemetry</span><div className="node-title"><div className={`node-symbol ${node.status}`}><Icon name="nodes" /></div><div><h1>{node.label}</h1><p>{node.id.toUpperCase()} · <span className={node.status === 'fault' ? 'red-text' : 'good-text'}>{node.status === 'fault' ? 'Degraded' : 'Operational'}</span></p></div></div><div className="metric-grid"><Metric label="Throughput" value={`${node.load * 18} Mbps`} trend="+4.2%" /><Metric label="Latency" value={`${node.latency + jitter} ms`} trend={node.status === 'fault' ? '+186%' : '-0.8%'} alert={node.status === 'fault'} /><Metric label="Packet loss" value={node.status === 'fault' ? '8.4%' : '0.02%'} trend={node.status === 'fault' ? 'Elevated' : 'Stable'} alert={node.status === 'fault'} /><Metric label="CPU utilization" value={`${node.load}%`} trend="Live" /></div><div className="chart-card"><div className="chart-heading"><span>Latency · last 60 seconds</span><b>{node.latency + jitter}ms</b></div><svg viewBox="0 0 420 100" preserveAspectRatio="none"><path className="chart-fill" d={node.status === 'fault' ? 'M0 75 C30 70 48 78 80 68 S125 73 150 62 S190 75 220 57 S270 63 300 42 S350 15 420 24 L420 100 L0 100Z' : 'M0 67 C35 60 55 74 90 63 S130 70 160 55 S205 68 240 51 S280 62 315 45 S360 56 420 39 L420 100 L0 100Z'} /><path className="chart-line" d={node.status === 'fault' ? 'M0 75 C30 70 48 78 80 68 S125 73 150 62 S190 75 220 57 S270 63 300 42 S350 15 420 24' : 'M0 67 C35 60 55 74 90 63 S130 70 160 55 S205 68 240 51 S280 62 315 45 S360 56 420 39'} /></svg><div className="chart-axis"><span>60s ago</span><span>Now</span></div></div></div> }
function Metric({ label, value, trend, alert }) { return <div className="metric"><span>{label}</span><b>{value}</b><small className={alert ? 'red-text' : ''}>{trend}</small></div> }

function Console({ faultActive, onInject, logs, messages, setMessages }) { const [message, setMessage] = useState(''); const send = () => { if (!message.trim()) return; setMessages([...messages, { role: 'user', text: message }, { role: 'ai', text: 'I’ll trace the affected dependency path and update the incident timeline.' }]); setMessage('') }; return <div className="left-content console"><span className="eyebrow">Controlled testing environment</span><h1>Fault injection<br /><em>console.</em></h1><button className={`fault-button ${faultActive ? 'active' : ''}`} onClick={onInject} disabled={faultActive}><span><Icon name="bolt" /></span>{faultActive ? 'Fault scenario running' : 'Induce test fault'}</button><div className="event-feed"><div className="section-label">Live incident feed <span>{faultActive ? 'streaming' : 'standby'}</span></div>{logs.length ? logs.map((line, i) => <p key={line} className="event-line" style={{ '--i': i }}><i><Icon name="chevron" size={12} /></i>{line}</p>) : <p className="empty-feed">No active incidents. Trigger a controlled test to observe the causal flow.</p>}</div><div className="assistant-box"><div className="assistant-head"><span className="ai-orb">A</span><span>Pulsepoint AI <small>Connected</small></span></div><div className="messages">{messages.slice(-2).map((m, i) => <p key={i} className={m.role}>{m.text}</p>)}</div><div className="chat-input"><input value={message} onChange={e => setMessage(e.target.value)} onKeyDown={e => e.key === 'Enter' && send()} placeholder="Ask the assistant…" /><button onClick={send} aria-label="Send message"><Icon name="send" size={16} /></button></div></div></div> }

function Report({ faultActive }) { const download = () => { const text = 'PULSEPOINT ANOMALY REPORT\n\nIncident: Switch port saturation\nConfidence: 92%\nAffected path: Switch 02 → API Service → Edge Relay\n\nRecommendation: Shift traffic and inspect interface counters.'; const url = URL.createObjectURL(new Blob([text], { type: 'text/plain' })); const a = document.createElement('a'); a.href = url; a.download = 'pulsepoint-anomaly-report.txt'; a.click(); URL.revokeObjectURL(url) }; return <div className="left-content report"><span className="eyebrow">Incident documentation</span><h1>Anomaly<br /><em>report.</em></h1><p className="lede">A generated, evidence-backed report is ready whenever an incident is detected.</p><div className="report-sheet"><div className="report-icon"><Icon name="report" size={25} /></div><div><b>{faultActive ? 'Switch port saturation' : 'No incident captured'}</b><span>{faultActive ? 'Generated just now · 92% confidence' : 'Run a fault simulation to generate a report'}</span></div><Icon name="chevron" /></div><button className="download-button" onClick={download} disabled={!faultActive}><Icon name="download" /> Download report {faultActive ? 'PDF' : ''}</button><p className="integration-note">Report endpoint ready for Java integration</p></div> }

// Mock backend API endpoint simulations
const mockApi = {
  getDemos: () => {
    return new Promise((resolve) => {
      setTimeout(() => {
        resolve([
          { id: 'demo-1', label: 'DEMO 1', title: 'Cascade', type: 'uSVC', icon: 'activity' },
          { id: 'demo-2', label: 'DEMO 2', title: 'Red herring', type: 'uSVC', icon: 'bolt' },
          { id: 'demo-3', label: 'DEMO 3', title: 'Alert storm', type: 'uSVC', icon: 'bolt' },
          { id: 'demo-4', label: 'DEMO 4', title: 'Confounded', type: 'uSVC', icon: 'bolt' },
          { id: 'demo-5', label: 'DEMO 5', title: 'Blind spot', type: 'uSVC', icon: 'bolt' },
          { id: 'demo-6', label: 'DEMO 6', title: 'Topo drift', type: 'uSVC', icon: 'bolt' },
          { id: 'demo-7', label: 'DEMO 7', title: 'Ambiguous', type: 'uSVC', icon: 'bolt' },
          { id: 'demo-n1', label: 'DEMO N1', title: 'Link failure', type: 'NET', icon: 'activity', isNet: true },
          { id: 'demo-n4', label: 'DEMO N4', title: 'ACL herring', type: 'NET', icon: 'activity', isNet: true }
        ])
      }, 300)
    })
  },
  
  getCases: () => {
    return new Promise((resolve) => {
      setTimeout(() => {
        resolve([
          { id: 'ss_carts_cpu_1', name: 'ss_carts_cpu_1', type: 'uSVC', subtype: 'REAL', app: 'sock-shop', events: '48.2k events', duration: '30 min' },
          { id: 'ss_payment_db_pool_1', name: 'ss_payment_db_pool_1', type: 'uSVC', subtype: 'REAL', app: 'sock-shop', events: '52.1k events', duration: '30 min' },
          { id: 'ss_frontend_5xx_1', name: 'ss_frontend_5xx_1', type: 'uSVC', subtype: 'REAL', app: 'sock-shop', events: '37.4k events', duration: '30 min' },
          { id: 'ss_recommendation_slow_1', name: 'ss_recommendation_slow_1', type: 'uSVC', subtype: 'REAL', app: 'sock-shop', events: '41.7k events', duration: '30 min' },
          { id: 'synth_scenario_1', name: 'synth_scenario_1', type: 'uSVC', subtype: 'SYNTH', app: 'sock-shop', events: '42.8k events', duration: '30 min', extra: 'Scenario 1 · v02' },
          { id: 'synth_scenario_2', name: 'synth_scenario_2', type: 'uSVC', subtype: 'SYNTH', app: 'sock-shop', events: '43.3k events', duration: '30 min', extra: 'Scenario 2 · v03' },
          { id: 'synth_scenario_3', name: 'synth_scenario_3', type: 'uSVC', subtype: 'SYNTH', app: 'sock-shop', events: '44.1k events', duration: '30 min', extra: 'Scenario 3 · v01' },
          { id: 'net_link_failure_1', name: 'net_link_failure_1', type: 'NET', subtype: 'REAL', app: 'enterprise-net', events: '31.2k events', duration: '20 min' }
        ])
      }, 400)
    })
  }
}

function CurrentRunView({ elapsedSeconds, pipelineStep, formatTime }) {
  const [subTab, setSubTab] = useState('Incident')
  const [evidenceFilter, setEvidenceFilter] = useState('All')
  const [evidenceSearch, setEvidenceSearch] = useState('')
  const [agentSubTab, setAgentSubTab] = useState('Investigator')
  const [appliedFix, setAppliedFix] = useState(false)

  // Filter evidence based on selected filter tab and search
  const filteredEvidence = useMemo(() => {
    return mockEvidence.filter(e => {
      const matchesSearch = e.title.toLowerCase().includes(evidenceSearch.toLowerCase()) || 
                            e.desc.toLowerCase().includes(evidenceSearch.toLowerCase())
      const matchesFilter = evidenceFilter === 'All' || 
                            (evidenceFilter === 'Metrics' && e.type === 'METRIC') ||
                            (evidenceFilter === 'Logs' && e.type === 'LOG') ||
                            (evidenceFilter === 'Configs' && e.type === 'CONFIG CHANGE')
      return matchesSearch && matchesFilter
    })
  }, [evidenceFilter, evidenceSearch])

  return (
    <div className="current-run-layout-wrapper">
      {/* Page-level pipeline tracker */}
      <div className="content-pipeline-tracker">
        <div className="pipeline-steps">
          {['DETECT', 'LOCALIZE', 'RANK', 'INVESTIGATE', 'VERIFY', 'NARRATE'].map((step, idx) => {
            const isDone = idx < pipelineStep;
            const isActive = idx === pipelineStep;
            return (
              <span key={step} className={`pipeline-step-node ${isDone ? 'done' : ''} ${isActive ? 'active' : ''}`}>
                <span className="step-node-dot">{isDone ? '✓' : ''}</span>
                <span className="step-node-label">{step}</span>
              </span>
            );
          })}
        </div>
        <div className="pipeline-metadata">
          <span>Run ID: <strong>a7c9f2e1</strong></span>
          <span>Elapsed: <strong>{formatTime(elapsedSeconds)}</strong></span>
        </div>
      </div>

      <div className="current-run-layout">
      {/* Nested Sidebar */}
      <aside className="current-run-sidebar">
        <div className="sidebar-header">
          <span className="run-tag">CURRENT RUN</span>
          <span className="run-id-sub">INC-2026-07-14-01</span>
        </div>
        <nav className="sidebar-nav">
          {['Incident', 'Evidence', 'Timeline', 'Verdict', 'Agents', 'Report'].map(tab => (
            <button 
              key={tab} 
              className={`sidebar-nav-item ${subTab === tab ? 'active' : ''}`}
              onClick={() => setSubTab(tab)}
            >
              <span className="nav-icon">
                {tab === 'Incident' && '🔍'}
                {tab === 'Evidence' && '📦'}
                {tab === 'Timeline' && '📅'}
                {tab === 'Verdict' && '⚖️'}
                {tab === 'Agents' && '👥'}
                {tab === 'Report' && '📝'}
              </span>
              {tab}
            </button>
          ))}
        </nav>
      </aside>

      {/* Main Sub-tab Content Panel */}
      <div className="current-run-content">
        {subTab === 'Incident' && (
          <div className="run-subview incident-view">
            <div className="subview-header">
              <h1>Incident #INC-2026-07-14-01 <span className="status-badge investigating">INVESTIGATING</span></h1>
              <p className="incident-summary">
                Order failures spiked between 10:14 and 10:17. Payment latency rose sharply, checkout retries increased, and a packet-loss alert fired. A configuration change to the payment database and a traffic increase both occurred in the same window.
              </p>
            </div>

            <div className="incident-grid">
              <div className="incident-left">
                {/* Mini Topology Map */}
                <div className="incident-card topology-card">
                  <div className="card-header">
                    <h3>Topology Map</h3>
                    <span className="legend">
                      <i className="dot healthy" /> Healthy
                      <i className="dot warning" /> Warning
                      <i className="dot critical" /> Critical
                    </span>
                  </div>
                  <div className="mini-topology-canvas">
                    <svg viewBox="0 0 500 240" className="mini-topo-svg">
                      {/* Lines */}
                      <path d="M 50 120 L 150 120 M 150 120 L 250 60 M 150 120 L 250 180 M 250 60 L 350 60 M 250 180 L 350 180 M 350 60 L 450 120 M 350 180 L 450 120" stroke="#ddd6d2" strokeWidth="2" fill="none" />
                      
                      {/* Users Node */}
                      <circle cx="50" cy="120" r="20" fill="#fff" stroke="#d9202b" strokeWidth="2.5" />
                      <text x="50" y="154" textAnchor="middle" className="topo-node-label">Users</text>
                      
                      {/* API Gateway */}
                      <circle cx="150" cy="120" r="20" fill="#fff" stroke="#158451" strokeWidth="2.5" />
                      <text x="150" y="154" textAnchor="middle" className="topo-node-label">API Gateway</text>

                      {/* Checkout Service */}
                      <circle cx="250" cy="60" r="20" fill="#fff" stroke="#f2994a" strokeWidth="2.5" />
                      <text x="250" y="94" textAnchor="middle" className="topo-node-label">Checkout</text>

                      {/* Payment Service */}
                      <circle cx="250" cy="180" r="20" fill="#fff" stroke="#d9202b" strokeWidth="2.5" />
                      <text x="250" y="214" textAnchor="middle" className="topo-node-label">Payment</text>

                      {/* Cart Service */}
                      <circle cx="350" cy="60" r="20" fill="#fff" stroke="#158451" strokeWidth="2.5" />
                      <text x="350" y="94" textAnchor="middle" className="topo-node-label">Cart Service</text>

                      {/* Payment DB */}
                      <circle cx="350" cy="180" r="20" fill="#fff" stroke="#d9202b" strokeWidth="2.5" />
                      <text x="350" y="214" textAnchor="middle" className="topo-node-label">Payment DB</text>

                      {/* Notification Service */}
                      <circle cx="450" cy="120" r="20" fill="#fff" stroke="#158451" strokeWidth="2.5" />
                      <text x="450" y="154" textAnchor="middle" className="topo-node-label">Notification</text>
                    </svg>
                  </div>
                </div>

                {/* Metrics charts row */}
                <div className="incident-card metrics-card">
                  <h3>Anomaly Metrics</h3>
                  <div className="mini-charts-row">
                    <div className="mini-chart">
                      <span className="chart-label">Request Rate</span>
                      <span className="chart-value elevated">1.24k rps</span>
                    </div>
                    <div className="mini-chart">
                      <span className="chart-label">DB Pool Util</span>
                      <span className="chart-value critical">100%</span>
                    </div>
                    <div className="mini-chart">
                      <span className="chart-label">Order Failure</span>
                      <span className="chart-value critical">37%</span>
                    </div>
                  </div>
                </div>
              </div>

              {/* Live incidents stream right column */}
              <div className="incident-right">
                <div className="incident-card feed-card">
                  <h3>Incident Live Feed</h3>
                  <div className="mini-feed-timeline">
                    <div className="feed-item critical">
                      <span className="feed-time">10:16:03</span>
                      <p><strong>Order Failure Spike</strong>: Order failure rate climbed to 37% starting 10:16:03</p>
                    </div>
                    <div className="feed-item critical">
                      <span className="feed-time">10:15:18</span>
                      <p><strong>Retry Surge</strong>: Checkout service retries spiked to 863/min</p>
                    </div>
                    <div className="feed-item critical">
                      <span className="feed-time">10:14:30</span>
                      <p><strong>DB Pool Timeout</strong>: Connection pool timeouts logged in payment service</p>
                    </div>
                    <div className="feed-item warning">
                      <span className="feed-time">10:13:42</span>
                      <p><strong>Config pool size</strong>: Payment-db connection pool reduced to 20</p>
                    </div>
                    <div className="feed-item normal">
                      <span className="feed-time">10:11:00</span>
                      <p>System operational baseline established at 1100 rps</p>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {subTab === 'Evidence' && (
          <div className="run-subview evidence-view">
            <div className="subview-header">
              <h1>Evidence Inventory</h1>
              <p>All evidence collected for this incident. Click search or filter by metric source types.</p>
            </div>

            <div className="evidence-controls">
              <div className="evidence-filter-pills">
                {['All', 'Metrics', 'Logs', 'Configs'].map(filter => (
                  <button 
                    key={filter} 
                    className={`evidence-pill ${evidenceFilter === filter ? 'active' : ''}`}
                    onClick={() => setEvidenceFilter(filter)}
                  >
                    {filter}
                  </button>
                ))}
              </div>
              <input 
                className="evidence-search" 
                placeholder="Search evidence..." 
                value={evidenceSearch}
                onChange={e => setEvidenceSearch(e.target.value)}
              />
            </div>

            <div className="evidence-grid">
              {filteredEvidence.map(e => (
                <div key={e.id} className={`evidence-item-card ${e.status}`}>
                  <div className="evidence-card-header">
                    <span className="evidence-id">{e.id}</span>
                    <span className={`evidence-type-badge ${e.type.toLowerCase().replace(' ', '-')}`}>{e.type}</span>
                  </div>
                  <h3 className="evidence-title">{e.title}</h3>
                  <p className="evidence-desc">{e.desc}</p>
                  <div className="evidence-card-footer">
                    <span>📍 {e.source}</span>
                    <span>🕒 {e.time}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {subTab === 'Timeline' && (
          <div className="run-subview timeline-view">
            <div className="subview-header">
              <h1>Timeline (10:10:00 - 10:20:00)</h1>
              <p>All events in chronological order. Config changes and alert timelines.</p>
            </div>

            <div className="timeline-swimlanes">
              <div className="timeline-labels">
                <div className="lane-header">Services</div>
                <div className="lane-label">Users</div>
                <div className="lane-label">API Gateway</div>
                <div className="lane-label">Checkout Service</div>
                <div className="lane-label">Payment Service</div>
                <div className="lane-label">Payment DB</div>
                <div className="lane-label">Inventory Service</div>
                <div className="lane-label">Notification Service</div>
              </div>
              
              <div className="timeline-lanes">
                {/* Timeline scale */}
                <div className="timeline-scale">
                  <span>10:10</span>
                  <span>10:12</span>
                  <span>10:14</span>
                  <span>10:16</span>
                  <span>10:18</span>
                  <span>10:20</span>
                </div>

                {/* Lanes with simulated event blocks */}
                <div className="lane-track">
                  <div className="event-marker normal" style={{ left: '10%' }}>✔ Baseline</div>
                </div>
                <div className="lane-track">
                  <div className="event-marker warning" style={{ left: '30%' }}>⚡ Rate Increase</div>
                </div>
                <div className="lane-track">
                  <div className="event-marker critical" style={{ left: '55%' }}>🚨 Retries</div>
                </div>
                <div className="lane-track">
                  <div className="event-marker critical" style={{ left: '50%' }}>🔥 Timeout</div>
                </div>
                <div className="lane-track">
                  <div className="event-marker config" style={{ left: '42%' }}>⚙ Pool Reduced</div>
                  <div className="event-marker critical" style={{ left: '48%' }}>🔥 100% Util</div>
                </div>
                <div className="lane-track"></div>
                <div className="lane-track"></div>
              </div>
            </div>
          </div>
        )}

        {subTab === 'Verdict' && (
          <div className="run-subview verdict-view">
            <div className="subview-header">
              <h1>Verdict Overview</h1>
              <p>Pipeline has ranked the hypotheses using multi-agent analysis and digital twin verification.</p>
            </div>

            <div className="verdict-summary-cards">
              <div className="verdict-summary-card root-cause">
                <span className="card-label">Most likely root cause</span>
                <h2>Database Connection Pool Exhaustion</h2>
                <span className="status-badge confirmed">CONFIRMED</span>
                <div className="confidence-meter-container">
                  <div className="confidence-meter" style={{ '--val': '78%' }}>
                    <span>78% Confidence</span>
                  </div>
                </div>
              </div>

              <div className="verdict-summary-card blast-radius">
                <span className="card-label">Blast radius</span>
                <h2>5 Services</h2>
                <p>12 Components affected</p>
                <div className="radial-dots">
                  <span className="pulse-dot" />
                  <span className="pulse-dot" />
                  <span className="pulse-dot" />
                </div>
              </div>

              <div className="verdict-summary-card evidence-coverage">
                <span className="card-label">Evidence coverage</span>
                <h2>87%</h2>
                <p>47 / 54 expected items matched</p>
                <div className="progress-bar-track">
                  <div className="progress-bar-fill" style={{ width: '87%' }} />
                </div>
              </div>
            </div>

            {/* Ranked Hypotheses Table */}
            <div className="hypotheses-section">
              <h3>Top Hypotheses (Ranked)</h3>
              <table className="hypotheses-table">
                <thead>
                  <tr>
                    <th>Rank</th>
                    <th>Hypothesis</th>
                    <th>Confidence</th>
                    <th>Evidence</th>
                    <th>Twin Result</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {mockHypotheses.map(h => (
                    <tr key={h.rank}>
                      <td><span className={`rank-circle rank-${h.rank}`}>{h.rank}</span></td>
                      <td>
                        <strong>{h.hypothesis}</strong>
                        <div className="service-subtext">{h.service}</div>
                      </td>
                      <td>
                        <div className="confidence-cell">
                          <span>{h.confidence}%</span>
                          <div className="progress-bar-track mini">
                            <div className="progress-bar-fill" style={{ width: `${h.confidence}%` }} />
                          </div>
                        </div>
                      </td>
                      <td>{h.evidence}</td>
                      <td>{h.similarity}</td>
                      <td><span className={`status-badge-inline ${h.status.toLowerCase().replace(' ', '-')}`}>{h.status}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {subTab === 'Agents' && (
          <div className="run-subview agents-view">
            <div className="subview-header">
              <h1>AI Agent Collaboration</h1>
              <p>Observe the multi-agent reasoning, objections stream, and digital twin remediation.</p>
            </div>

            {/* Agent subnavigation */}
            <div className="agent-subtabs">
              {['Investigator', 'Challenger', 'Remediation'].map(agent => (
                <button 
                  key={agent} 
                  className={`agent-tab-btn ${agentSubTab === agent ? 'active' : ''}`}
                  onClick={() => setAgentSubTab(agent)}
                >
                  {agent} Agent
                </button>
              ))}
            </div>

            {/* Investigator Agent view */}
            {agentSubTab === 'Investigator' && (
              <div className="agent-tab-content investigator-agent">
                <div className="agent-header-row">
                  <div>
                    <h2>Investigator Agent <span className="status-badge-inline active">ACTIVE</span></h2>
                    <p>Exploring the incident, collecting evidence and building hypotheses.</p>
                  </div>
                  <div className="budget-widget">
                    <span>Budget: <strong>$1.42 / $2.00</strong></span>
                    <span>Cost: <strong>$0.18</strong></span>
                  </div>
                </div>

                <div className="agent-panels-grid">
                  <div className="agent-left-panel">
                    <div className="chat-container">
                      {mockInvestigatorChats.map((c, i) => (
                        <div key={i} className="chat-bubble investigator">
                          <div className="chat-bubble-header">
                            <span className="sender">Investigator</span>
                            <span className="time">{c.time}</span>
                          </div>
                          <p>{c.text}</p>
                          {c.tool && <span className="tool-call-badge">Tool call: {c.tool} ✔</span>}
                          {c.alert && <span className="hypothesis-update-badge">💡 {c.alert} ✔</span>}
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="agent-right-panel">
                    <div className="panel-box">
                      <h3>Tools Used</h3>
                      <ul className="tools-list">
                        <li><code>get_metric</code> <span>Used 2x</span></li>
                        <li><code>get_config_change</code> <span>Used 1x</span></li>
                        <li><code>search_logs</code> <span>Used 1x</span></li>
                      </ul>
                    </div>

                    <div className="panel-box">
                      <h3>Evidence Collected</h3>
                      <ul className="mini-evidence-list">
                        <li><span className="dot critical" /> E-003: Connection Pool Utilization 100%</li>
                        <li><span className="dot warning" /> E-002: Connection Pool Size Change</li>
                        <li><span className="dot critical" /> E-008: Connection Timeout Errors</li>
                        <li><span className="dot critical" /> E-005: Retry Count Surge</li>
                      </ul>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {/* Challenger Agent view */}
            {agentSubTab === 'Challenger' && (
              <div className="agent-tab-content challenger-agent">
                <div className="agent-header-row">
                  <div>
                    <h2>Challenger Agent <span className="status-badge-inline active">ACTIVE</span></h2>
                    <p>Questioning assumptions and stress-testing the leading hypothesis.</p>
                  </div>
                  <div className="challenger-metrics">
                    <span>Attacks Launched: <strong>7</strong></span>
                    <span>Accepted: <strong className="green-text">2</strong></span>
                    <span>Rejected: <strong className="red-text">5</strong></span>
                  </div>
                </div>

                <div className="agent-panels-grid">
                  <div className="agent-left-panel">
                    <div className="objections-stream">
                      {mockChallengerObjections.map(obj => (
                        <div key={obj.id} className="objection-card">
                          <div className="objection-header">
                            <span className="objection-title">{obj.title}</span>
                            <span className={`objection-status ${obj.status.toLowerCase()}`}>{obj.status}</span>
                          </div>
                          <p className="objection-reasoning"><strong>Reasoning</strong>: {obj.reasoning}</p>
                          <div className="objection-evidence-tags">
                            {obj.evidence.map(ev => <span key={ev} className="ev-tag">{ev}</span>)}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="agent-right-panel">
                    <div className="panel-box">
                      <h3>Challenger Confidence</h3>
                      <div className="confidence-gauge">
                        <div className="gauge-val">72%</div>
                        <p>Medium threat to leading hypothesis</p>
                      </div>
                    </div>
                    
                    <div className="panel-box">
                      <h3>Top contradictions found</h3>
                      <ol className="contradictions-list">
                        <li>Connection pool reduction was the first change before errors. <strong>High</strong></li>
                        <li>Request rate increase is insufficient to explain 100% pool utilization. <strong>Medium</strong></li>
                      </ol>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {/* Remediation Agent view */}
            {agentSubTab === 'Remediation' && (
              <div className="agent-tab-content remediation-agent">
                <div className="agent-header-row">
                  <div>
                    <h2>Remediation Agent <span className="status-badge-inline active">ACTIVE</span></h2>
                    <p>Testing fixes in the digital twin and recommending the best action.</p>
                  </div>
                </div>

                <div className="remediation-main">
                  {appliedFix ? (
                    <div className="applied-fix-success">
                      <h2>✔ Fix Applied Successfully!</h2>
                      <p>The payment-db connection pool has been restored to 100. Recovery pipeline is active.</p>
                      <button className="reset-fix-btn" onClick={() => setAppliedFix(false)}>Reset Fix Simulation</button>
                    </div>
                  ) : (
                    <>
                      <div className="best-fix-card">
                        <span className="best-tag">BEST RECOMMENDATION</span>
                        <h2>Restore payment-db connection pool size</h2>
                        <p>Increase connection pool from 20 to 100. Most effective fix with minimal side effects.</p>
                        <div className="fix-meta">
                          <span>⏱ Recovery time: <strong>2m 15s</strong></span>
                          <span>🛡 Risk level: <strong>Low</strong></span>
                          <span>📈 Confidence: <strong>High</strong></span>
                        </div>
                      </div>

                      <div className="tested-fixes-section">
                        <h3>Tested Fixes</h3>
                        <table className="fixes-table">
                          <thead>
                            <tr>
                              <th>Action</th>
                              <th>Type</th>
                              <th>Success Rate</th>
                              <th>Time to Recover</th>
                              <th>Side Effects</th>
                              <th>Status</th>
                            </tr>
                          </thead>
                          <tbody>
                            {mockRemediationFixes.map(f => (
                              <tr key={f.rank} className={f.best ? 'best-row' : ''}>
                                <td><strong>{f.fix}</strong></td>
                                <td>{f.type}</td>
                                <td>{f.success}%</td>
                                <td>{f.time}</td>
                                <td>{f.risk}</td>
                                <td><span className={`status-badge-inline ${f.status.toLowerCase()}`}>{f.status}</span></td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>

                      <div className="remediation-actions-box">
                        <button className="apply-fix-btn" onClick={() => setAppliedFix(true)}>Apply recommended fix</button>
                      </div>
                    </>
                  )}
                </div>
              </div>
            )}
          </div>
        )}

        {subTab === 'Report' && (
          <div className="run-subview report-view">
            <div className="subview-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
              <div>
                <h1>Investigation Report <span className="status-badge complete">COMPLETE</span></h1>
                <p>Generated automatically by Pulsepoint. Comprehensive root cause analysis with evidence.</p>
              </div>
              <button 
                className="bench-export-btn" 
                onClick={() => {
                  const text = 'PULSEPOINT ANOMALY REPORT\n\nIncident: Database Connection Pool Exhaustion\nConfidence: 78%\nAffected path: payment-db (uSVC)\n\nExecutive Summary:\nA spike in order failures occurred between 10:14 and 10:17, coinciding with increased payment latency, checkout retries, and a packet-loss alert. Our analysis confirms that Database Connection Pool Exhaustion in payment-db is the root cause, triggered by a configuration change (CFG-102) that reduced the pool size from 100 to 20 connections.\n\nRecommended Actions:\n- Restore payment-db connection pool to 100\n- Configure pool utilization alarms at 80%\n- Review retry configurations in API gateway';
                  const url = URL.createObjectURL(new Blob([text], { type: 'text/plain' }));
                  const a = document.createElement('a');
                  a.href = url;
                  a.download = 'pulsepoint-anomaly-report.txt';
                  a.click();
                  URL.revokeObjectURL(url);
                }}
              >
                📥 Download Report
              </button>
            </div>

            <div className="report-card">
              <div className="report-meta-header">
                <div>
                  <h3>Database Connection Pool Exhaustion</h3>
                  <span>CONFIRMED • 78% Confidence</span>
                </div>
                <div>
                  <span className="impact-tag high">HIGH IMPACT</span>
                </div>
              </div>

              <div className="report-content-body">
                <h2>Executive Summary</h2>
                <p>
                  A spike in order failures occurred between 10:14 and 10:17, coinciding with increased payment latency, checkout retries, and a packet-loss alert. Our analysis confirms that <strong>Database Connection Pool Exhaustion</strong> in payment-db is the root cause, triggered by a configuration change (CFG-102) that reduced the pool size from 100 to 20 connections.
                </p>

                <h2>Root Cause</h2>
                <p>
                  The connection pool size reduction limited the database throughput, causing connection timeouts under typical API gateway load. The resulting backlog propagated upstream, saturating checkout services and causing checkout retry spikes.
                </p>

                <h2>Recommended Actions</h2>
                <ul className="recs-list">
                  <li><strong>Restore payment-db connection pool to 100</strong> (High Priority - Owner: DB Team)</li>
                  <li>Configure pool utilization alarms at 80% (Medium Priority - Owner: SRE Team)</li>
                  <li>Review retry configurations in API gateway (Medium Priority - Owner: Service Team)</li>
                </ul>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  </div>
  )
}

function ConsoleView({ onStartDemo }) {
  const [demos, setDemos] = useState([])
  const [cases, setCases] = useState([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('All')

  useEffect(() => {
    Promise.all([mockApi.getDemos(), mockApi.getCases()]).then(([demosRes, casesRes]) => {
      setDemos(demosRes)
      setCases(casesRes)
      setLoading(false)
    })
  }, [])

  const filteredCases = useMemo(() => {
    return cases.filter(c => {
      const matchesSearch = c.name.toLowerCase().includes(search.toLowerCase())
      const matchesFilter = filter === 'All' || 
                            (filter === 'uSVC' && c.type === 'uSVC') ||
                            (filter === 'NET' && c.type === 'NET') ||
                            (filter === 'Synthetic' && c.subtype === 'SYNTH') ||
                            (filter === 'Real' && c.subtype === 'REAL')
      return matchesSearch && matchesFilter
    })
  }, [cases, search, filter])

  if (loading) {
    return <div className="console-full-content" style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '300px', fontFamily: 'DM Mono, monospace', fontSize: '12px' }}>Loading console metadata from backend...</div>
  }

  return (
    <div className="console-full-content" style={{ padding: '30px 0' }}>
      {/* Demos Section */}
      <div className="console-section">
        <h2>Demos</h2>
        <p>Each demo runs at 10x speed with seed 42 and digital twin verification enabled.</p>
        
        <div className="demos-grid-layout">
          {demos.map(d => (
            <div key={d.id} className="demo-card" onClick={() => onStartDemo(d)} style={{ cursor: 'pointer' }}>
              <div className={`demo-card-icon ${d.isNet ? 'net' : ''}`}>
                {d.isNet ? (
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M5 12h14M12 5l7 7-7 7"/></svg>
                ) : (
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><polygon points="5 3 19 12 5 21 5 3"/></svg>
                )}
              </div>
              <div className="demo-card-label">{d.label}</div>
              <div className="demo-card-title">{d.title}</div>
              {d.isNet && <span className="demo-card-tag">NET</span>}
            </div>
          ))}
        </div>
      </div>

      {/* Cases Section */}
      <div className="console-section" style={{ borderTop: '1px solid #ddd6d2', paddingTop: '20px' }}>
        <h2>All cases</h2>
        <p>Historical dataset representing real fault injections in microservice environments.</p>

        <div className="case-explorer-controls">
          <div className="case-filter-pills">
            {['All', 'uSVC', 'NET', 'Synthetic', 'Real'].map(pill => (
              <button 
                key={pill} 
                className={`case-filter-pill ${filter === pill ? 'active' : ''}`}
                onClick={() => setFilter(pill)}
              >
                {pill}
              </button>
            ))}
          </div>

          <div className="case-search-wrapper">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>
            <input 
              placeholder="Search cases..." 
              value={search}
              onChange={e => setSearch(e.target.value)}
            />
          </div>
        </div>

        <div className="cases-grid">
          {filteredCases.map(c => (
            <div key={c.id} className="case-card">
              <div className="case-card-title">{c.name}</div>
              <div className="case-card-tags">
                <span className={`case-card-tag usvc`}>{c.type}</span>
                <span className={`case-card-tag ${c.subtype === 'REAL' ? 'real' : 'synth'}`}>{c.subtype}</span>
              </div>
              <div className="case-card-app">{c.app}</div>
              {c.extra && <div style={{ fontSize: '9px', fontFamily: 'DM Mono, monospace', color: '#e71f2a', marginBottom: '8px' }}>{c.extra}</div>}
              <div className="case-card-footer">
                <div>
                  <span>📦 {c.events}</span>
                  <span>⏱ {c.duration}</span>
                </div>
                <button className="case-play-btn" onClick={() => onStartDemo(c)} aria-label="Run case">
                  <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"><polygon points="5 3 19 12 5 21 5 3"/></svg>
                </button>
              </div>
            </div>
          ))}
        </div>

        <div className="case-pagination">
          <span>Showing 1-8 of 8 cases</span>
          <div className="pagination-pages">
            <button className="pagination-btn" disabled>&lt;</button>
            <button className="pagination-btn active">1</button>
            <button className="pagination-btn" disabled>&gt;</button>
          </div>
        </div>
      </div>
    </div>
  )
}

function BenchmarkView() {
  const [domainFilter, setDomainFilter] = useState('All domains')
  const [timeFilter, setTimeFilter] = useState('Last 30 days')
  const [activeSubTab, setActiveSubTab] = useState('Overview')

  return (
    <div className="benchmark-layout" style={{ padding: '30px 0' }}>
      {/* Header section with filters */}
      <div className="benchmark-header-row">
        <div>
          <h1 className="benchmark-main-title">Benchmark</h1>
          <p className="benchmark-subtitle">Compare Pulse Point's performance against baselines and track accuracy over time.</p>
        </div>
        <div className="benchmark-controls">
          <select value={domainFilter} onChange={e => setDomainFilter(e.target.value)} className="bench-select">
            <option>All domains</option>
            <option>uSVC only</option>
            <option>NET only</option>
          </select>
          <select value={timeFilter} onChange={e => setTimeFilter(e.target.value)} className="bench-select">
            <option>Last 30 days</option>
            <option>Last 7 days</option>
            <option>Last 90 days</option>
          </select>
          <button className="bench-export-btn">📤 Export</button>
        </div>
      </div>

      {/* Sub tabs */}
      <div className="benchmark-tabs">
        {['Overview', 'Leaderboards', 'Case results', 'Trends', 'Configs'].map(tab => (
          <button 
            key={tab} 
            className={`bench-tab-btn ${activeSubTab === tab ? 'active' : ''}`}
            onClick={() => setActiveSubTab(tab)}
          >
            {tab}
          </button>
        ))}
      </div>

      {activeSubTab === 'Overview' && (
        <div className="benchmark-dashboard">
          {/* Stats Cards Row */}
          <div className="bench-stats-row">
            <div className="bench-stat-card">
              <span className="stat-card-title">AC@1 (Top-1 Accuracy)</span>
              <div className="stat-card-value">72.4%</div>
              <div className="stat-card-trend green-text">↑ 8.6% <span className="trend-lbl">vs previous 30 days</span></div>
              <div className="stat-card-spark">
                <svg viewBox="0 0 120 30" width="100%" height="30">
                  <path d="M0 25 C15 20 30 28 45 18 S75 22 90 10 S105 15 120 5" fill="none" stroke="#158451" strokeWidth="1.5" />
                </svg>
              </div>
            </div>

            <div className="bench-stat-card">
              <span className="stat-card-title">AC@3 (Top-3 Accuracy)</span>
              <div className="stat-card-value">91.3%</div>
              <div className="stat-card-trend green-text">↑ 5.2% <span className="trend-lbl">vs previous 30 days</span></div>
              <div className="stat-card-spark">
                <svg viewBox="0 0 120 30" width="100%" height="30">
                  <path d="M0 22 C15 18 30 20 45 15 S75 14 90 8 S105 10 120 3" fill="none" stroke="#158451" strokeWidth="1.5" />
                </svg>
              </div>
            </div>

            <div className="bench-stat-card">
              <span className="stat-card-title">False Blame Rate</span>
              <div className="stat-card-value">4.2%</div>
              <div className="stat-card-trend green-text">↓ 2.1% <span className="trend-lbl">vs previous 30 days</span></div>
              <div className="stat-card-spark">
                <svg viewBox="0 0 120 30" width="100%" height="30">
                  <path d="M0 8 C15 12 30 9 45 14 S75 10 90 6 S105 12 120 22" fill="none" stroke="#158451" strokeWidth="1.5" />
                </svg>
              </div>
            </div>

            <div className="bench-stat-card">
              <span className="stat-card-title">Median RCA Time</span>
              <div className="stat-card-value">6m 12s</div>
              <div className="stat-card-trend green-text">↓ 18% <span className="trend-lbl">vs previous 30 days</span></div>
              <div className="stat-card-spark">
                <svg viewBox="0 0 120 30" width="100%" height="30">
                  <path d="M0 25 C15 22 30 18 45 12 S75 15 90 8 S105 14 120 5" fill="none" stroke="#158451" strokeWidth="1.5" />
                </svg>
              </div>
            </div>

            <div className="bench-stat-card">
              <span className="stat-card-title">Digital Twin Validity</span>
              <div className="stat-card-value">92.1%</div>
              <div className="stat-card-trend green-text">↑ 6.7% <span className="trend-lbl">vs previous 30 days</span></div>
              <div className="stat-card-spark">
                <svg viewBox="0 0 120 30" width="100%" height="30">
                  <path d="M0 20 C15 18 30 24 45 15 S75 16 90 8 S105 12 120 4" fill="none" stroke="#158451" strokeWidth="1.5" />
                </svg>
              </div>
            </div>
          </div>

          {/* Charts Row */}
          <div className="bench-charts-grid">
            <div className="bench-card">
              <h3>Accuracy over time</h3>
              <div className="accuracy-chart-container">
                <svg viewBox="0 0 450 180" className="accuracy-chart-svg">
                  {/* Grid Lines */}
                  <line x1="40" y1="20" x2="430" y2="20" stroke="#f0eded" strokeWidth="1" />
                  <line x1="40" y1="60" x2="430" y2="60" stroke="#f0eded" strokeWidth="1" />
                  <line x1="40" y1="100" x2="430" y2="100" stroke="#f0eded" strokeWidth="1" />
                  <line x1="40" y1="140" x2="430" y2="140" stroke="#f0eded" strokeWidth="1" />
                  
                  {/* Labels Y */}
                  <text x="30" y="24" textAnchor="end" className="chart-label-text">100%</text>
                  <text x="30" y="64" textAnchor="end" className="chart-label-text">75%</text>
                  <text x="30" y="104" textAnchor="end" className="chart-label-text">50%</text>
                  <text x="30" y="144" textAnchor="end" className="chart-label-text">25%</text>
                  
                  {/* Paths */}
                  {/* AC@3 (Top Line - Green) */}
                  <path d="M 40 50 Q 100 45 160 38 T 280 44 T 400 35 L 430 32" fill="none" stroke="#158451" strokeWidth="2" />
                  
                  {/* AC@1 (Middle Line - Blue) */}
                  <path d="M 40 85 Q 100 80 160 74 T 280 82 T 400 70 L 430 65" fill="none" stroke="#1a73e8" strokeWidth="2" />
                  
                  {/* False Blame (Bottom Line - Red) */}
                  <path d="M 40 155 Q 100 152 160 156 T 280 151 T 400 154 L 430 152" fill="none" stroke="#d9202b" strokeWidth="2" />
                  
                  {/* Axis X */}
                  <text x="40" y="170" textAnchor="middle" className="chart-label-text">Jun 15</text>
                  <text x="140" y="170" textAnchor="middle" className="chart-label-text">Jun 25</text>
                  <text x="240" y="170" textAnchor="middle" className="chart-label-text">Jul 5</text>
                  <text x="340" y="170" textAnchor="middle" className="chart-label-text">Jul 15</text>
                </svg>
              </div>
              <div className="chart-legend-row" style={{ marginTop: '10px' }}>
                <span className="legend-item"><i className="dot blue" /> AC@1 (Top-1)</span>
                <span className="legend-item"><i className="dot green" /> AC@3 (Top-3)</span>
                <span className="legend-item"><i className="dot red" /> False Blame Rate</span>
              </div>
            </div>

            <div className="bench-card flex-col-between">
              <div>
                <h3>Performance by domain</h3>
                <table className="bench-table">
                  <thead>
                    <tr>
                      <th>Domain</th>
                      <th>Cases</th>
                      <th>AC@1</th>
                      <th>AC@3</th>
                      <th>False Blame</th>
                      <th>Median Time</th>
                    </tr>
                  </thead>
                  <tbody>
                    {mockDomainPerformance.map(dp => (
                      <tr key={dp.domain} className={dp.domain === 'Overall' ? 'overall-row' : ''}>
                        <td><strong>{dp.domain}</strong></td>
                        <td>{dp.cases}</td>
                        <td>{dp.ac1}</td>
                        <td>{dp.ac3}</td>
                        <td className="red-text">{dp.falseBlame}</td>
                        <td>{dp.medianTime}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div style={{ marginTop: '16px' }}>
                <h3>Performance distribution</h3>
                <div className="perf-distribution-bar">
                  <div className="bar-group">
                    <div className="bar-column" style={{ height: '10%' }} />
                    <span>0-20%</span>
                  </div>
                  <div className="bar-group">
                    <div className="bar-column" style={{ height: '30%' }} />
                    <span>20-40%</span>
                  </div>
                  <div className="bar-group">
                    <div className="bar-column" style={{ height: '50%' }} />
                    <span>40-60%</span>
                  </div>
                  <div className="bar-group">
                    <div className="bar-column" style={{ height: '70%' }} />
                    <span>60-80%</span>
                  </div>
                  <div className="bar-group">
                    <div className="bar-column" style={{ height: '90%' }} />
                    <span>80-100%</span>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Tables Row */}
          <div className="bench-tables-grid">
            <div className="bench-card">
              <h3>Top performing cases</h3>
              <table className="bench-table">
                <thead>
                  <tr>
                    <th>Rank</th>
                    <th>Case ID</th>
                    <th>Domain</th>
                    <th>AC@1</th>
                    <th>AC@3</th>
                    <th>RCA Time</th>
                  </tr>
                </thead>
                <tbody>
                  {mockTopCases.map(tc => (
                    <tr key={tc.rank}>
                      <td><span className="rank-badge">{tc.rank}</span></td>
                      <td><code>{tc.name}</code></td>
                      <td>{tc.domain}</td>
                      <td>{tc.ac1}</td>
                      <td>{tc.ac3}</td>
                      <td>{tc.time}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="bench-card">
              <h3>Recent runs</h3>
              <table className="bench-table">
                <thead>
                  <tr>
                    <th>Run ID</th>
                    <th>Case ID</th>
                    <th>Domain</th>
                    <th>Status</th>
                    <th>Time</th>
                  </tr>
                </thead>
                <tbody>
                  {mockRecentRuns.map(rr => (
                    <tr key={rr.id}>
                      <td><code>{rr.id}</code></td>
                      <td><code>{rr.caseId}</code></td>
                      <td>{rr.domain}</td>
                      <td><span className="status-badge-inline confirmed">{rr.status}</span></td>
                      <td>{rr.time}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

export default function App() {
  const [tab, setTab] = useState('Home');
  const [network, setNetwork] = useState('metro');
  const [nodes, setNodes] = useState(initialNodes);
  const [selected, setSelected] = useState(null);
  const [faultActive, setFaultActive] = useState(false);
  const [logs, setLogs] = useState([]);
  const [messages, setMessages] = useState([{ role: 'ai', text: 'I’m monitoring the network. Ask me to investigate any node or run a diagnostic.' }]);
  
  // Pipeline simulation states
  const [pipelineStep, setPipelineStep] = useState(2); // Start at RANK
  const [elapsedSeconds, setElapsedSeconds] = useState(402); // Start at 06:42
  const [pipelineActive, setPipelineActive] = useState(false);

  // Time Formatter
  const formatTime = (secs) => {
    const m = Math.floor(secs / 60);
    const s = secs % 60;
    return `${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
  };

  useEffect(() => {
    const timer = setInterval(() => {
      setElapsedSeconds(s => s + 1);
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    let stepTimer;
    if (pipelineActive) {
      stepTimer = setInterval(() => {
        setPipelineStep(step => {
          if (step < 5) return step + 1;
          setPipelineActive(false);
          return step;
        });
      }, 10000); // 10s per step
    }
    return () => clearInterval(stepTimer);
  }, [pipelineActive]);

  const selectedNode = useMemo(() => nodes.find(n => n.id === selected), [nodes, selected]);
  
  const injectFault = () => {
    if (faultActive) return;
    setFaultActive(true);
    faultSequence.forEach((id, index) => setTimeout(() => {
      setNodes(current => current.map(n => n.id === id ? { ...n, status: 'fault' } : n));
      setLogs(current => [...current, logLines[index]]);
      setSelected(id);
    }, 700 * (index + 1)));
    setTimeout(() => setLogs(current => [...current, ...logLines.slice(3)]), 2700);
  };

  const handleStartDemo = () => {
    setPipelineStep(0);
    setElapsedSeconds(0);
    setPipelineActive(true);
    injectFault();
    setTab('Current Run');
  };

  const left = tab === 'Home' ? <Home /> : 
               tab === 'Console' ? <ConsoleView onStartDemo={handleStartDemo} /> : 
               tab === 'Current Run' ? <CurrentRunView elapsedSeconds={elapsedSeconds} pipelineStep={pipelineStep} formatTime={formatTime} /> : 
               tab === 'Benchmark' ? <BenchmarkView /> :
               <Console {...{ faultActive, onInject: injectFault, logs, messages, setMessages }} />;

  return (
    <main>
      <header>
        <a className="brand" href="#">
          <span className="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 32 32">
              <circle cx="16" cy="16" r="13" />
              <path d="M5 17h5l3-7 4 13 3-6h7" />
              <circle cx="13" cy="10" r="1.6" />
              <circle cx="20" cy="23" r="1.6" />
            </svg>
          </span>
          <span>pulse<span>point</span></span>
        </a>
        <nav aria-label="Main navigation">
          {tabs.map(item => (
            <button className={tab === item ? 'active' : ''} key={item} onClick={() => setTab(item)}>
              {item}
            </button>
          ))}
        </nav>
        
        <div className="header-status">
          <span className="status-ring" /> System live
        </div>
      </header>
      
      {tab === 'Home' || tab === 'Console' || tab === 'Current Run' || tab === 'Benchmark' ? (
        <div className="workspace full-width">{left}</div>
      ) : (
        <div className="app-layout">
          <section className="workspace">{left}</section>
          <Topology nodes={nodes} selectedId={selected} onSelect={(id) => { setSelected(id); }} faultActive={faultActive} />
        </div>
      )}
      
      <footer>
        <span>© 2026 PULSEPOINT</span>
        <span>NETWORK ANOMALY ROOT-CAUSE ASSISTANT</span>
        <span className="footer-live"><i /> TELEMETRY STREAM CONNECTED</span>
      </footer>
    </main>
  );
}


