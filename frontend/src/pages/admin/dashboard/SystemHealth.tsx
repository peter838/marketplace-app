import { useState, useEffect } from 'react'
import { 
  Activity, 
  Cpu, 
  Database, 
  Server,
  AlertCircle,
  CheckCircle,
  Clock
} from 'lucide-react'
import { api } from '../../../utils/api'

interface HealthComponent {
  status: string
  [key: string]: unknown
}

interface SystemHealthData {
  status: string
  timestamp: string
  uptime_seconds: number
  components: {
    api?: HealthComponent
    system?: HealthComponent
    cache?: HealthComponent
    database?: HealthComponent
    queries?: HealthComponent
  }
}

const StatusBadge = ({ status }: { status: string }) => {
  const colors = {
    healthy: 'bg-green-100 text-green-800',
    warning: 'bg-yellow-100 text-yellow-800',
    critical: 'bg-red-100 text-red-800',
  }
  
  const icons = {
    healthy: CheckCircle,
    warning: AlertCircle,
    critical: AlertCircle,
  }
  
  const Icon = icons[status as keyof typeof icons] || AlertCircle
  const colorClass = colors[status as keyof typeof colors] || colors.warning
  
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-1 rounded-full text-xs font-medium ${colorClass}`}>
      <Icon className="w-3 h-3" />
      {status.charAt(0).toUpperCase() + status.slice(1)}
    </span>
  )
}

const MetricCard = ({ 
  title, 
  icon: Icon, 
  children,
  status 
}: { 
  title: string
  icon: React.ElementType
  children: React.ReactNode
  status?: string 
}) => (
  <div className="bg-white rounded-lg shadow p-4">
    <div className="flex items-center justify-between mb-4">
      <div className="flex items-center gap-2">
        <Icon className="w-5 h-5 text-gray-500" />
        <h3 className="font-medium text-gray-900">{title}</h3>
      </div>
      {status && <StatusBadge status={status} />}
    </div>
    {children}
  </div>
)

export const SystemHealth = () => {
  const [health, setHealth] = useState<SystemHealthData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const fetchHealth = async () => {
    try {
      const response = await api.health.detailed() as SystemHealthData
      setHealth(response)
      setError(null)
    } catch (err) {
      setError('Failed to fetch system health')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchHealth()
    const interval = setInterval(fetchHealth, 30000) // Refresh every 30s
    return () => clearInterval(interval)
  }, [])

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
      </div>
    )
  }

  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-lg p-4">
        <div className="flex items-center gap-2 text-red-700">
          <AlertCircle className="w-5 h-5" />
          <span>{error}</span>
        </div>
      </div>
    )
  }

  if (!health) return null

  const formatUptime = (seconds: number) => {
    const hours = Math.floor(seconds / 3600)
    const minutes = Math.floor((seconds % 3600) / 60)
    return `${hours}h ${minutes}m`
  }

  const getMetricValue = (component: HealthComponent | undefined, key: string): string => {
    if (!component || !(key in component)) return 'N/A'
    const value = component[key]
    if (typeof value === 'number') return value.toString()
    if (typeof value === 'string') return value
    return 'N/A'
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-semibold">System Health</h2>
        <div className="flex items-center gap-4">
          <span className="text-sm text-gray-500">
            Uptime: {formatUptime(health.uptime_seconds)}
          </span>
          <StatusBadge status={health.status} />
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        <MetricCard 
          title="API Status" 
          icon={Server}
          status={health.components.api?.status}
        >
          <div className="text-sm text-gray-600">
            <p>Response time: {getMetricValue(health.components.api, 'response_time_ms')}ms</p>
          </div>
        </MetricCard>

        <MetricCard 
          title="System" 
          icon={Cpu}
          status={health.components.system?.status}
        >
          <div className="text-sm text-gray-600">
            <p>Memory: {getMetricValue(health.components.system, 'memory_usage')}</p>
            <p>CPU: {getMetricValue(health.components.system, 'cpu_usage')}</p>
          </div>
        </MetricCard>

        <MetricCard 
          title="Database" 
          icon={Database}
          status={health.components.database?.status}
        >
          <div className="text-sm text-gray-600">
            <p>Connections: {getMetricValue(health.components.database, 'active_connections')}</p>
          </div>
        </MetricCard>

        <MetricCard 
          title="Cache" 
          icon={Activity}
          status={health.components.cache?.status}
        >
          <div className="text-sm text-gray-600">
            <p>Hit rate: {getMetricValue(health.components.cache, 'hit_rate')}%</p>
          </div>
        </MetricCard>
      </div>

      <div className="text-sm text-gray-500 flex items-center gap-2">
        <Clock className="w-4 h-4" />
        Last updated: {new Date(health.timestamp).toLocaleString()}
      </div>
    </div>
  )
}
