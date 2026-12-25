import {StrictMode} from 'react'
import {createRoot} from 'react-dom/client'
import {BrowserRouter} from 'react-router-dom'
import {QueryClient,QueryClientProvider} from '@tanstack/react-query'
import '@fontsource/inter/latin-400.css'
import '@fontsource/inter/latin-500.css'
import '@fontsource/inter/latin-600.css'
import '@fontsource/inter/latin-700.css'
import '@fontsource/jetbrains-mono/latin-400.css'
import '@fontsource/jetbrains-mono/latin-600.css'
import './index.css'
import App from './App'
import {AuthProvider} from './context/AuthContext'
import {AppProvider} from './context/AppContext'
import {ApiError} from './services/api'
// Don't retry client errors (401/403/404 will not fix themselves and the
// retry only doubles requests + delays the error state); retry transient
// network/5xx failures once.
const qc=new QueryClient({defaultOptions:{queries:{retry:(count,err)=>count<1&&!(err instanceof ApiError&&err.status>=400&&err.status<500&&err.status!==408&&err.status!==429),refetchOnWindowFocus:false,staleTime:30000}}})
createRoot(document.getElementById('root')!).render(<StrictMode><QueryClientProvider client={qc}><AppProvider><AuthProvider><BrowserRouter><App/></BrowserRouter></AuthProvider></AppProvider></QueryClientProvider></StrictMode>)
