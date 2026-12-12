import { Component, StrictMode } from 'react'
import type { ReactNode, ErrorInfo } from 'react'
import { createRoot } from 'react-dom/client'
import './styles/index.css'

function renderStartupError(error: Error) {
  return (
    <main className="grid min-h-screen place-items-center bg-canvas-100 p-6">
      <div role="alert" className="w-full max-w-md space-y-3 rounded-xl border border-charcoal-200 bg-white p-6 shadow-card">
        <h1 className="text-lg font-bold text-charcoal-900">Nexora could not start</h1>
        <p className="text-sm text-red-800">{error.message}</p>
        <p className="text-sm text-charcoal-700">
          Check the Supabase URL and publishable key in <code>frontend/.env.local</code>,
          then restart the frontend.
        </p>
      </div>
    </main>
  )
}

class StartupErrorBoundary extends Component<
  { children: ReactNode },
  { error: Error | null }
> {
  constructor(props: { children: ReactNode }) {
    super(props)
    this.state = { error: null }
  }

  static getDerivedStateFromError(error: Error) {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('[Nexora] Startup error:', error, info)
  }

  render() {
    const { error } = this.state
    return error ? renderStartupError(error) : this.props.children
  }
}

const root = createRoot(document.getElementById('root')!)

async function mount() {
  try {
    const [{ default: App }, { AuthProvider }] = await Promise.all([
      import('./App.tsx'),
      import('./auth/AuthProvider.tsx'),
    ])
    root.render(
      <StrictMode>
        <StartupErrorBoundary>
          <AuthProvider><App /></AuthProvider>
        </StartupErrorBoundary>
      </StrictMode>,
    )
  } catch (failure) {
    const error = failure instanceof Error ? failure : new Error('The workspace could not be loaded.')
    root.render(renderStartupError(error))
  }
}

void mount()
