import { useState } from 'react'
import { 
  LayoutDashboard, 
  Activity, 
  Database, 
  Shield, 
  Settings,
  Bell
} from 'lucide-react'
import { SystemHealth } from './SystemHealth'

interface Tab {
  id: string
  label: string
  icon: React.ElementType
  component: React.ComponentType
}

const tabs: Tab[] = [
  { id: 'health', label: 'System Health', icon: Activity, component: SystemHealth },
  // Additional tabs can be added here
]

export const AdminDashboard = () => {
  const [activeTab, setActiveTab] = useState('health')
  
  const ActiveComponent = tabs.find(t => t.id === activeTab)?.component || SystemHealth

  return (
    <div className="min-h-screen bg-gray-50">
      <div className="bg-white border-b">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <div className="flex items-center gap-2">
              <LayoutDashboard className="w-6 h-6 text-blue-600" />
              <h1 className="text-xl font-bold text-gray-900">Admin Dashboard</h1>
            </div>
            <div className="flex items-center gap-4">
              <button className="p-2 text-gray-400 hover:text-gray-600">
                <Bell className="w-5 h-5" />
              </button>
              <button className="p-2 text-gray-400 hover:text-gray-600">
                <Settings className="w-5 h-5" />
              </button>
            </div>
          </div>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="flex flex-col lg:flex-row gap-8">
          {/* Sidebar */}
          <aside className="w-full lg:w-64 flex-shrink-0">
            <nav className="space-y-1">
              {tabs.map((tab) => {
                const Icon = tab.icon
                return (
                  <button
                    key={tab.id}
                    onClick={() => setActiveTab(tab.id)}
                    className={`w-full flex items-center gap-3 px-3 py-2 text-sm font-medium rounded-md transition-colors ${
                      activeTab === tab.id
                        ? 'bg-blue-50 text-blue-700'
                        : 'text-gray-700 hover:bg-gray-100'
                    }`}
                  >
                    <Icon className="w-5 h-5" />
                    {tab.label}
                  </button>
                )
              })}
            </nav>
          </aside>

          {/* Main Content */}
          <main className="flex-1">
            <ActiveComponent />
          </main>
        </div>
      </div>
    </div>
  )
}

export default AdminDashboard
