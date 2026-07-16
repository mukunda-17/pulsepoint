export const networks = [
  { id: 'metro', label: 'Metro Edge Network', location: 'HYD · India', health: '98.7%' },
  { id: 'cloud', label: 'Cloud Core Network', location: 'AWS · ap-south-1', health: '99.3%' },
]

export const initialNodes = [
  { id: 'gw-01', label: 'Gateway 01', type: 'gateway', x: 15, y: 49, load: 42, latency: 11, status: 'healthy' },
  { id: 'sw-02', label: 'Switch 02', type: 'switch', x: 37, y: 25, load: 68, latency: 15, status: 'healthy' },
  { id: 'sw-03', label: 'Switch 03', type: 'switch', x: 39, y: 69, load: 52, latency: 13, status: 'healthy' },
  { id: 'db-01', label: 'Database', type: 'data', x: 62, y: 24, load: 34, latency: 8, status: 'healthy' },
  { id: 'api-01', label: 'API Service', type: 'service', x: 62, y: 52, load: 57, latency: 18, status: 'healthy' },
  { id: 'cache-01', label: 'Cache Cluster', type: 'data', x: 64, y: 76, load: 46, latency: 10, status: 'healthy' },
  { id: 'edge-04', label: 'Edge Relay', type: 'gateway', x: 86, y: 49, load: 71, latency: 20, status: 'healthy' },
]

export const links = [['gw-01', 'sw-02'], ['gw-01', 'sw-03'], ['sw-02', 'db-01'], ['sw-02', 'api-01'], ['sw-03', 'api-01'], ['sw-03', 'cache-01'], ['db-01', 'edge-04'], ['api-01', 'edge-04'], ['cache-01', 'edge-04']]

export const apiContract = {
  topology: '/api/networks/{networkId}/topology',
  metrics: '/api/nodes/{nodeId}/metrics',
  injectFault: '/api/faults/inject',
  assistant: '/api/assistant/messages',
  report: '/api/reports/latest',
}

export const mockEvidence = [
  { id: 'E-009', title: 'Request Rate Baseline', desc: 'Baseline request rate before the incident was ~1100 rps.', source: 'gateway', detail: '1100 rps', time: '10:11:00', type: 'METRIC', status: 'normal' },
  { id: 'E-001', title: 'Request Rate', desc: 'Incoming request rate rose ~12% above the hourly mean starting 10:12.', source: 'gateway', detail: '1240 rps', time: '10:12:00', type: 'METRIC', status: 'elevated' },
  { id: 'E-002', title: 'Connection Pool Size', desc: 'Config change CFG-102 reduced payment-db connection pool from 100 to 20.', source: 'payment-db', detail: '20 connections', time: '10:13:42', type: 'CONFIG CHANGE', status: 'warning' },
  { id: 'E-003', title: 'Connection Pool Utilization', desc: 'Payment-db connection pool utilization reached 100% at 10:14:11.', source: 'payment-db', detail: '100 percent', time: '10:14:11', type: 'METRIC', status: 'critical' },
  { id: 'E-008', title: 'Connection Timeout Errors', desc: 'Payment-service logged a surge of DB connection-timeout errors around 10:14:30.', source: 'payment-service', detail: '418 count/min', time: '10:14:30', type: 'LOG', status: 'critical' },
  { id: 'E-004', title: 'P95 Latency', desc: 'Payment-service p95 latency rose from ~180ms to 4.2s at 10:14:45.', source: 'payment-service', detail: '4200 ms', time: '10:14:45', type: 'METRIC', status: 'critical' },
  { id: 'E-010', title: 'Query Latency P95', desc: 'Orders-db p95 query latency increased from ~45ms to 140ms.', source: 'orders-db', detail: '140 ms', time: '10:15:02', type: 'METRIC', status: 'warning' },
  { id: 'E-005', title: 'Retry Count', desc: 'Checkout-service retry count increased to 863/min at 10:15:18.', source: 'checkout-service', detail: '863 count/min', time: '10:15:18', type: 'LOG', status: 'critical' },
  { id: 'E-006', title: 'Order Failure Rate', desc: 'Order failure rate climbed to 37% starting 10:16:03.', source: 'order-service', detail: '37 percent', time: '10:16:03', type: 'METRIC', status: 'critical' }
]

export const mockHypotheses = [
  { rank: 1, hypothesis: 'Database Connection Pool Exhaustion', service: 'payment-db', confidence: 78, breakdown: [80, 75, 82, 30, 85], evidence: '18 / 21', similarity: 'High similarity (92%)', status: 'CONFIRMED' },
  { rank: 2, hypothesis: 'Increased Traffic Load', service: 'checkout-service', confidence: 54, breakdown: [60, 45, 52, 70, 45], evidence: '12 / 20', similarity: 'Medium similarity (61%)', status: 'CORRELATED' },
  { rank: 3, hypothesis: 'Slow Query Regression', service: 'orders-db', confidence: 31, breakdown: [30, 25, 42, 20, 35], evidence: '7 / 18', similarity: 'Low similarity (38%)', status: 'MISSING EVIDENCE' },
  { rank: 4, hypothesis: 'Network Latency Spike', service: 'payment-service ↔ db', confidence: 22, breakdown: [20, 15, 22, 10, 40], evidence: '5 / 16', similarity: 'Low similarity (24%)', status: 'MISSING EVIDENCE' },
  { rank: 5, hypothesis: 'Degraded Cache Hit Rate', service: 'inventory-service', confidence: 18, breakdown: [15, 10, 18, 5, 30], evidence: '3 / 15', similarity: '—', status: 'MISSING EVIDENCE' }
]

export const mockInvestigatorChats = [
  { time: '10:14:25', text: "I'm seeing a sharp increase in checkout service errors starting at 10:14:30. Let me check database connection pool metrics.", tool: 'get_metric' },
  { time: '10:14:27', text: "Connection pool utilization hit 100% at 10:14:11 and pool size was reduced from 100 to 20 just before that.", tool: 'get_config_change' },
  { time: '10:14:29', text: "Let me correlate this with timeout errors in payment-service.", tool: 'search_logs' },
  { time: '10:14:31', text: "Found a surge in DB connection timeout errors (418/min) in payment-service following pool exhaustion.", tool: 'get_metric' },
  { time: '10:14:33', text: "This strongly suggests Database Connection Pool Exhaustion in payment-db as the root cause.", alert: 'Hypothesis updated' }
]

export const mockChallengerObjections = [
  { id: '1', time: '10:15:02', title: 'Could this be a traffic spike instead?', status: 'REJECTED', evidence: ['E-001', 'E-007', 'E-009'], reasoning: 'Request rate increased 12% only, which is within normal variation.' },
  { id: '2', time: '10:15:35', title: 'Could this be a network issue?', status: 'REJECTED', evidence: ['E-010', 'E-012', 'E-013'], reasoning: 'No packet loss detected. Latency spike is likely due to DB saturation.' },
  { id: '3', time: '10:16:01', title: 'Could checkout service be the root cause?', status: 'ACCEPTED', evidence: ['E-005', 'E-006', 'E-008'], reasoning: 'Retries are a symptom of DB timeouts, not the initial cause.' }
]

export const mockRemediationFixes = [
  { rank: 1, fix: 'Restore payment-db connection pool size', desc: 'Increase connection pool from 20 to 100', type: 'Config', success: 92, time: '2m 15s', risk: 'Low', status: 'SUCCESS', best: true },
  { rank: 2, fix: 'Add connection pool auto-scaling', desc: 'Enable dynamic scaling (20-150)', type: 'Config', success: 88, time: '2m 45s', risk: 'Low', status: 'SUCCESS' },
  { rank: 3, fix: 'Reduce checkout service retries', desc: 'Lower max retries from 5 to 2', type: 'Config', success: 71, time: '3m 10s', risk: 'Medium', status: 'PARTIAL' },
  { rank: 4, fix: 'Restart payment-db service', desc: 'Rolling restart of DB pods', type: 'Action', success: 35, time: '8m 30s', risk: 'High', status: 'FAILED' }
]

export const mockDomainPerformance = [
  { domain: 'uSVC (Microservices)', cases: 56, ac1: '74.1%', ac3: '92.8%', falseBlame: '4.7%', medianTime: '5m 48s' },
  { domain: 'NET (Network)', cases: 18, ac1: '68.3%', ac3: '88.9%', falseBlame: '3.2%', medianTime: '7m 21s' },
  { domain: 'Overall', cases: 74, ac1: '72.4%', ac3: '91.3%', falseBlame: '4.2%', medianTime: '6m 12s' }
]

export const mockTopCases = [
  { rank: 1, name: 'ss_carts_cpu_1', domain: 'uSVC', ac1: '100%', ac3: '100%', time: '2m 41s' },
  { rank: 2, name: 'nt_link_failure_1', domain: 'NET', ac1: '100%', ac3: '100%', time: '3m 22s' },
  { rank: 3, name: 'ss_orders_db_3', domain: 'uSVC', ac1: '95.0%', ac3: '100%', time: '4m 05s' },
  { rank: 4, name: 'ss_user_journey_2', domain: 'uSVC', ac1: '94.6%', ac3: '98.2%', time: '4m 18s' },
  { rank: 5, name: 'n4_acl_herring_1', domain: 'NET', ac1: '92.3%', ac3: '96.2%', time: '5m 12s' }
]

export const mockRecentRuns = [
  { id: 'a7c9f2e1', caseId: 'ss_carts_cpu_1', domain: 'uSVC', status: 'Completed', time: 'Just now' },
  { id: 'b1e3d4a7', caseId: 'n1_link_failure_1', domain: 'NET', status: 'Completed', time: '10m ago' },
  { id: 'c2d4e5f8', caseId: 'ss_orders_db_3', domain: 'uSVC', status: 'Completed', time: '25m ago' },
  { id: 'd3f5a6b9', caseId: 'ss_checkout_errors_2', domain: 'uSVC', status: 'Completed', time: '42m ago' },
  { id: 'e4a6b7c1', caseId: 'n4_acl_herring_1', domain: 'NET', status: 'Completed', time: '1h ago' }
]


