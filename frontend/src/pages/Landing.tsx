import {Link,Navigate} from 'react-router-dom'
import {Globe,Server,AlertTriangle,Bell,Lightbulb,Monitor,ShieldCheck,Github} from 'lucide-react'
import {useAuth} from '../context/AuthContext'

const FEATURES=[
 {icon:Globe,title:'Website & API checks',desc:'HTTP/HTTPS, TCP and DNS checks on your schedule, with SSL-expiry tracking and SSRF-safe validation.'},
 {icon:Server,title:'Server agent',desc:'A lightweight Python agent reports live CPU, memory, disk, network and uptime from any server.'},
 {icon:AlertTriangle,title:'Incidents, handled',desc:'Failures open deduplicated incidents with severity, timeline, comments and auto-resolution on recovery.'},
 {icon:Bell,title:'Alerts that matter',desc:'Threshold rules with cooldowns for downtime, response time, CPU, memory, disk and SSL expiry.'},
 {icon:Lightbulb,title:'Honest AI insights',desc:'Anomaly detection that separates observed facts from inferred causes — and says so when data is thin.'},
 {icon:Monitor,title:'Public status pages',desc:'Share service health with outsiders without exposing hostnames, IPs or internal details.'},
]

export default function Landing(){
 const {user,loading}=useAuth()
 if(loading)return <div className="min-h-screen bg-bg flex items-center justify-center" role="status" aria-label="Loading"><p className="font-bold tracking-tight">🛰️ SENTINELOPS</p></div>
 if(user)return <Navigate to="/dashboard" replace/>
 return <div className="min-h-screen bg-bg text-ink">
  <header className="max-w-6xl mx-auto flex items-center justify-between px-4 py-5">
   <p className="font-bold text-lg tracking-tight">🛰️ SENTINELOPS</p>
   <nav className="flex items-center gap-3 text-sm">
    <a href="https://github.com/mdirfanmahmud537/SentinelOps" target="_blank" rel="noreferrer" className="flex items-center gap-1 text-muted hover:text-ink"><Github size={16}/> GitHub</a>
    <Link to="/login" className="px-3 py-2 rounded-lg border border-slate-600 hover:bg-slate-800">Sign in</Link>
    <Link to="/register" className="px-3 py-2 rounded-lg bg-emerald-600 text-white font-medium hover:bg-emerald-500">Create free account</Link>
   </nav>
  </header>
  <main className="max-w-6xl mx-auto px-4 pb-16">
   <section className="text-center py-14">
    <p className="text-xs font-semibold tracking-widest text-emerald-400 mb-3">MONITOR · DETECT · DIAGNOSE · PROTECT</p>
    <h1 className="text-4xl md:text-5xl font-bold leading-tight">Know the moment something breaks —<br className="hidden md:block"/> before your users do.</h1>
    <p className="text-muted max-w-2xl mx-auto mt-4">SentinelOps watches your websites, APIs and servers in one command center: scheduled checks, live host metrics, incidents with timelines, and alerts — with real data and honest empty states.</p>
    <div className="flex flex-wrap justify-center gap-3 mt-8">
     <Link to="/register" className="px-5 py-3 rounded-lg bg-emerald-600 text-white font-medium hover:bg-emerald-500">Start monitoring — free</Link>
     <Link to="/login" className="px-5 py-3 rounded-lg border border-slate-600 hover:bg-slate-800">Sign in</Link>
    </div>
    <p className="text-xs text-muted mt-4">Live demo on free hosting: the backend may take about a minute to wake on first sign-in.</p>
   </section>
   <section className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3" aria-label="Features">
    {FEATURES.map(f=>{const Icon=f.icon;return <div key={f.title} className="card p-5"><Icon size={22} className="text-emerald-400"/><h2 className="font-semibold mt-3">{f.title}</h2><p className="text-sm text-muted mt-1">{f.desc}</p></div>})}
   </section>
   <section className="card p-5 mt-6" aria-label="How it works"><h2 className="font-semibold mb-3">How it works</h2><ol className="grid sm:grid-cols-3 gap-4 text-sm"><li><span className="font-mono text-emerald-400 font-bold">1.</span> <b>Add a website</b><span className="block text-muted mt-0.5">Paste a URL — checks start on your interval, no code needed.</span></li><li><span className="font-mono text-emerald-400 font-bold">2.</span> <b>Install the agent</b><span className="block text-muted mt-0.5">One small Python program reports CPU, memory and disk live.</span></li><li><span className="font-mono text-emerald-400 font-bold">3.</span> <b>Get alerted</b><span className="block text-muted mt-0.5">Incidents open automatically and resolve when service recovers.</span></li></ol></section>
   <section className="card p-5 mt-6 flex flex-wrap items-center gap-3">
    <ShieldCheck size={22} className="text-emerald-400 shrink-0"/>
    <p className="text-sm text-muted flex-1 min-w-64">Built with React + TypeScript, FastAPI, PostgreSQL and WebSockets. Workspace roles, audit log, recovery-action allowlist — no arbitrary shell commands, ever.</p>
    <a href="https://github.com/mdirfanmahmud537/SentinelOps" target="_blank" rel="noreferrer" className="px-3 py-2 rounded-lg border border-slate-600 text-sm hover:bg-slate-800">View source</a>
   </section>
  </main>
  <footer className="border-t border-slate-800 py-5 text-center text-xs text-muted">SentinelOps · Developed by Md Irfan Mahmud</footer>
 </div>
}
