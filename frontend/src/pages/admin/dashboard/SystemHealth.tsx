import { useState, useEffect } from 'react'
import { 
  Activity, 
  Cpu, 
  HardDrive, 
  Database, 
  Server,
  AlertCircle,
  CheckCircle,
  Clock
} from 'lucide-react'
import { api } from '../../../utils/api'

interface HealthComponent {
  status: string
  [key: string]: any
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
      const response = await api.get('/admin/dashboard/health')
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

  if (error || !health) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-red-700">
        {error || 'Failed to load system health'}
      </div>
    )
  }

  const formatDuration = (seconds: number) => {
    const hours = Math.floor(seconds / 3600)
    const minutes = Math.floor((seconds % 3600) / 60)
    return `${hours}h ${minutes}m`
  }

  const formatBytes = (bytes: number) => {
    const mb = bytes / 1024 / 1024
    return `${mb.toFixed(1)} MB`
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-gray-900">System Health</h2>
          <p className="text-gray-500">
            Last updated: {new Date(health.timestamp).toLocaleString()}
          </p>
        </div>
        <StatusBadge status={health.status} />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {/* API Status */}
        <MetricCard 
          title="API Server" 
          icon={Server}
          status={health.components.api?.status}
        >
          {health.components.api && (
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-gray-500">Uptime</span>
                <span className="font-medium">{formatDuration(health.uptime_seconds)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">CPU</span>
                <span className="font-medium">{health.components.api.cpu_percent?.toFixed(1)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Memory</span>
                <span className="font-medium">{formatBytes(health.components.api.memory_mb * 1024 * 1024)}</span>
              </div>
            </div>
          )}
        </MetricCard>

        {/* System Status */}
        <MetricCard title="System" icon={Cpu}>
          {health.components.system && (
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-gray-500">CPU Usage</span>
                <span className="font-medium">{health.components.system.cpu_percent?.toFixed(1)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Memory</span>
                <span className="font-medium">{health.components.system.memory_percent?.toFixed(1)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Disk</span>
                <span className="font-medium">{health.components.system.disk_usage_percent?.toFixed(1)}%</span>
              </div>
            </div>
          )}
        </MetricCard>

        {/* Cache Status */}
        <MetricCard title="Cache" icon={Activity}>
          {health.components.cache && (
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-gray-500">Hit Rate</span>
                <span className="font-medium">{(health.components.cache.hit_rate * 100)?.toFixed(1)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Total Keys</span>
                <span className="font-medium">{health.components.cache.total_keys}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Memory</span>
                <span className="font-medium">{formatBytes(health.components.cache.memory_usage_bytes)}</span>
              </div>
            </div>
          )}
        </MetricCard>

        {/* Database Status */}
        <MetricCard title="Database" icon={Database}>
          {health.components.database && (
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-gray-500">Connections</span>
                <span className="font-medium">
                  {health.components.database.active_connections} / {health.components.database.max_connections}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Utilization</span>
                <span className="font-medium">{health.components.database.utilization_percent?.toFixed(1)}%</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Success Rate</span>
                <span className="font-medium">{health.components.database.success_rate?.toFixed(1)}%</span>
              </div>
            </div>
          )}
        </MetricCard>

        {/* Query Stats */}
        <MetricCard title="Query Performance" icon={Clock}>
          {health.components.queries && (
            <div className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-gray-500">Total Queries</span>
                <span className="font-medium">{health.components.queries.total_queries}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Avg Duration</span>
                <span className="font-medium">{health.components.queries.avg_duration_ms?.toFixed(2)}ms</span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-500">Slow Queries</span>
                <span className={`font-medium ${health.components.queries.slow_queries > 0 ? 'text-red-600' : ''}`}>
                  {health.components.queries.slow_queries}
                </span>
              </div>
            </div>
          )}
        </MetricCard>
      </div>
    </div>
  )
}

export default SystemHealth
