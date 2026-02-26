import { useState } from 'react'
import './App.css'

function App() {
  const [count, setCount] = useState(0)

  return (
    <div className="min-h-screen bg-gray-50 flex flex-col items-center justify-center p-4">
      <div className="bg-white rounded-xl shadow-lg p-8 max-w-md w-full">
        <h1 className="text-3xl font-bold text-gray-900 mb-4">
          Marketplace Apps
        </h1>
        <p className="text-gray-600 mb-6">
          Platform for third-party app integrations
        </p>
        
        <div className="flex flex-col gap-4">
          <button 
            onClick={() => setCount(c => c + 1)}
            className="bg-blue-600 hover:bg-blue-700 text-white font-medium py-2 px-4 rounded-lg transition-colors"
          >
            Count: {count}
          </button>
          
          <div className="text-sm text-gray-500 text-center">
            React + Vite + Tailwind CSS
          </div>
        </div>
      </div>
    </div>
  )
}

export default App
