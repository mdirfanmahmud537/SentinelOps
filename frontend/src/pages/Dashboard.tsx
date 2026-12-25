import {useEffect} from 'react'
import {Link} from 'react-router-dom'
import {AreaChart,Area,XAxis,YAxis,Tooltip,ResponsiveContainer,CartesianGrid} from 'recharts'
import {useDashboard,useTimeseries} from '../hooks/useApi';import {useWebSocket} from '../hooks/useWebSocket';import {useAuth} from '../context/AuthContext'
import {Card,Skeleton,EmptyState,ErrorState,StatusBadge,PageHeader} from '../components/ui';import {fmtMs,fmtPct} from '../utils/format'
const ctaBtn='px-3 py-2 rounded-lg text-sm font-medium bg-emerald-600 text-white hover:bg-emerald-500 inline-block'
const ctaBtnAlt='px-3 py-2 rounded-lg text-sm font-medium border border-slate-600 hover:bg-slate-800 inline-block'
export function EmptyCtas(){return <div className="flex flex-wrap justify-center gap-2"><Link to="/websites" className={ctaBtn}>Add website</Link><Link to="/agents" className={ctaBtnAlt}>Install agent</Link></div>}
export default function Dashboard(){const {data,error,isLoading,refetch}=useDashboard();const {data:ts}=useTimeseries('response_time','24h');const {workspace}=useAuth();const {connected,lastEvent}=useWebSocket(workspace?.id||'')
 useEffect(()=>{if(lastEvent)refetch()},[lastEvent])
 if(isLoading)return <div className="space-y-3" aria-label="Loading dashboard"><Skeleton className="h-24"/><Skeleton className="h-64"/><Skeleton className="h-40"/></div>
 if(error)return <ErrorState message={(error as Error).message} onRetry={()=>refetch()}/>
 if(!data)return <EmptyState title="No data yet" desc="No services or incidents yet. Add a website or install an agent to start monitoring." action={<EmptyCtas/>}/>
 const pts=(ts?.points||[]).map(p=>({t:new Date(p.t).toLocaleTimeString(),value:Math.round(p.value)}))
 return <div><PageHeader title="Command Center" sub={`${connected?'Live · WebSocket connected':'Live · polling fallback (WebSocket reconnecting)'} · Updated ${new Date().toLocaleTimeString()}`} actions={<span className={`text-xs px-2 py-1 rounded-full ${connected?'bg-emerald-500/15 text-emerald-400':'bg-amber-500/15 text-amber-400'}`}>{connected?'● Live':'○ Reconnecting'}</span>}/>
 <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-4">
  <Card><p className="text-xs text-muted">Services up</p><p className="text-2xl font-mono font-bold">{data.services_up}<span className="text-sm text-muted">/{data.services_total}</span></p></Card>
  <Card><p className="text-xs text-muted">Services down</p><p className={`text-2xl font-mono font-bold ${data.services_down>0?'text-red-400':''}`}>{data.services_down}</p><p className="text-xs text-muted">{data.services_degraded} degraded</p></Card>
  <Card><p className="text-xs text-muted">Active incidents</p><p className="text-2xl font-mono font-bold">{data.incidents_active}</p><p className="text-xs text-muted">{data.incidents_resolved_30d} resolved (30d)</p></Card>
  <Card><p className="text-xs text-muted">Uptime 30d / Avg response</p><p className="text-2xl font-mono font-bold">{fmtPct(data.uptime_30d_pct)}</p><p className="text-xs text-muted">{fmtMs(data.avg_response_ms)}</p></Card>
 </div>
 {data.services_total===0&&<div className="mb-4"><EmptyState title="Nothing monitored yet" desc="Add a website to start uptime checks, or install an agent to monitor a server." action={<EmptyCtas/>}/></div>}
 <div className="grid md:grid-cols-3 gap-3 mb-4"><Card className="md:col-span-2"><p className="font-semibold mb-2">Response time (24h)</p>{pts.length===0?<><p className="text-sm text-muted">No timeseries data yet.</p>{data.services_total===0&&<Link to="/websites" className={`${ctaBtn} mt-2`}>Add website</Link>}</>:<div className="h-56"><ResponsiveContainer width="100%" height="100%"><AreaChart data={pts}><CartesianGrid stroke="#1e293b"/><XAxis dataKey="t"/><YAxis unit="ms" width={56}/><Tooltip/><Area type="monotone" dataKey="value" stroke="#10B981" fill="#10B98133"/></AreaChart></ResponsiveContainer></div>}</Card>
 <Card><p className="font-semibold mb-2">Hosts</p><p className="text-sm">Online {data.hosts?.online??0}/{data.hosts?.total??0}</p><p className="text-sm text-muted">CPU avg {fmtPct(data.hosts?.cpu_avg)} · Memory {fmtPct(data.hosts?.memory_avg)} · Disk max {fmtPct(data.hosts?.disk_max)}</p>{(data.hosts?.total??0)===0&&<><p className="text-sm text-muted mt-2">No agents reporting yet.</p><Link to="/agents" className={`${ctaBtn} mt-2`}>Install agent</Link></>}</Card></div>
 <div className="grid md:grid-cols-3 gap-3">
  <Card><p className="font-semibold mb-2">Recent alerts</p>{(data.recent_alerts||[]).length===0?<p className="text-sm text-muted">No alerts yet.</p>:data.recent_alerts.map(a=><div key={a.id} className="py-2 border-b border-slate-800 text-sm"><p className="font-medium">{a.title}</p><p className="text-muted text-xs">{a.body||''}</p></div>)}</Card>
  <Card><p className="font-semibold mb-2">Recent incidents</p>{(data.recent_incidents||[]).length===0?<p className="text-sm text-muted">No incidents yet.</p>:data.recent_incidents.map(i=><Link key={i.id} to={`/incidents/${i.id}`} className="block py-2 border-b border-slate-800 text-sm"><span className="font-medium">{i.title}</span> <StatusBadge status={i.status}/></Link>)}</Card>
  <Card><p className="font-semibold mb-2">Recent activity</p>{(data.recent_activity||[]).length===0?<p className="text-sm text-muted">No activity recorded yet.</p>: (data.recent_activity as any[]).slice(0,8).map((a:any,idx)=><p key={idx} className="py-1 text-sm border-b border-slate-800">{a.action||JSON.stringify(a)}</p>)}</Card>
 </div></div>}
