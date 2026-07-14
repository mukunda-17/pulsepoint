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
