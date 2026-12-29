import {lazy,Suspense,useEffect,Component,ReactNode} from 'react'
import {Routes,Route,Navigate,Outlet,useLocation,Link} from 'react-router-dom'
import {PageSkeleton,ErrorState} from './components/ui'
import {Layout} from './components/Layout';import {useAuth} from './context/AuthContext'
// Route-level code splitting: each page module is its own chunk, loaded on
// first visit, so the initial bundle no longer ships every page (and the
// recharts chart code pulled in by Dashboard/ServiceViews) up front.
const Login=lazy(()=>import('./pages/Auth').then(m=>({default:m.Login})))
const Register=lazy(()=>import('./pages/Auth').then(m=>({default:m.Register})))
const Forgot=lazy(()=>import('./pages/Auth').then(m=>({default:m.Forgot})))
const Reset=lazy(()=>import('./pages/Auth').then(m=>({default:m.Reset})))
const Invite=lazy(()=>import('./pages/Auth').then(m=>({default:m.Invite})))
const Verify=lazy(()=>import('./pages/Auth').then(m=>({default:m.Verify})))
const Landing=lazy(()=>import('./pages/Landing'))
const Dashboard=lazy(()=>import('./pages/Dashboard'))
const Health=lazy(()=>import('./pages/Health'))
const Websites=lazy(()=>import('./pages/SimplePages').then(m=>({default:m.Websites})))
const WebsiteDetail=lazy(()=>import('./pages/SimplePages').then(m=>({default:m.WebsiteDetail})))
const NetworkDetail=lazy(()=>import('./pages/SimplePages').then(m=>({default:m.NetworkDetail})))
const Apis=lazy(()=>import('./pages/SimplePages').then(m=>({default:m.Apis})))
const ApiDetail=lazy(()=>import('./pages/SimplePages').then(m=>({default:m.ApiDetail})))
const Servers=lazy(()=>import('./pages/SimplePages').then(m=>({default:m.Servers})))
const ServerDetail=lazy(()=>import('./pages/SimplePages').then(m=>({default:m.ServerDetail})))
const Network=lazy(()=>import('./pages/SimplePages').then(m=>({default:m.Network})))
const Agents=lazy(()=>import('./pages/SimplePages').then(m=>({default:m.Agents})))
const Insights=lazy(()=>import('./pages/SimplePages').then(m=>({default:m.Insights})))
const InsightDetail=lazy(()=>import('./pages/SimplePages').then(m=>({default:m.InsightDetail})))
const Performance=lazy(()=>import('./pages/SimplePages').then(m=>({default:m.Performance})))
const UptimePage=lazy(()=>import('./pages/SimplePages').then(m=>({default:m.UptimePage})))
const Docs=lazy(()=>import('./pages/SimplePages').then(m=>({default:m.Docs})))
const ApiReference=lazy(()=>import('./pages/SimplePages').then(m=>({default:m.ApiReference})))
const Incidents=lazy(()=>import('./pages/Incidents').then(m=>({default:m.Incidents})))
const IncidentDetail=lazy(()=>import('./pages/Incidents').then(m=>({default:m.IncidentDetail})))
const Alerts=lazy(()=>import('./pages/Alerts'))
const Recovery=lazy(()=>import('./pages/Recovery'))
const Team=lazy(()=>import('./pages/Management').then(m=>({default:m.Team})))
const StatusPages=lazy(()=>import('./pages/Management').then(m=>({default:m.StatusPages})))
const PublicStatus=lazy(()=>import('./pages/Management').then(m=>({default:m.PublicStatus})))
const Audit=lazy(()=>import('./pages/Management').then(m=>({default:m.Audit})))
const Reports=lazy(()=>import('./pages/Management').then(m=>({default:m.Reports})))
const Settings=lazy(()=>import('./pages/Management').then(m=>({default:m.Settings})))
class ChunkBoundary extends Component<{children:ReactNode},{failed:boolean}>{
 state={failed:false};static getDerivedStateFromError(){return {failed:true}}
 render(){if(this.state.failed)return <div className="min-h-screen p-6 max-w-2xl mx-auto"><ErrorState message="This page failed to load — a new version may have been deployed. Reload to get the latest." onRetry={()=>window.location.reload()}/></div>;return this.props.children}}
function Protected(){const {user,loading,authError,refresh}=useAuth();const loc=useLocation()
 if(loading)return <div className="min-h-screen p-6 max-w-7xl mx-auto"><PageSkeleton/></div>
 if(!user&&authError)return <div className="min-h-screen p-6 max-w-2xl mx-auto"><ErrorState message={`Could not verify your session: ${authError}`} onRetry={()=>refresh()}/></div>
 if(!user)return <Navigate to={`/login?next=${encodeURIComponent(loc.pathname+loc.search)}`} replace/>
 return <Layout><Outlet/></Layout>}
const TITLES:Record<string,string>={'/':'SentinelOps — Monitor. Detect. Diagnose. Protect.','/login':'Sign in · SentinelOps','/register':'Create account · SentinelOps','/dashboard':'Command Center · SentinelOps','/health':'System Health · SentinelOps','/websites':'Websites · SentinelOps','/apis':'APIs · SentinelOps','/servers':'Servers · SentinelOps','/network':'Network · SentinelOps','/agents':'Monitoring Agents · SentinelOps','/incidents':'Incidents · SentinelOps','/alerts':'Alerts · SentinelOps','/insights':'AI Insights · SentinelOps','/recovery':'Recovery · SentinelOps','/team':'Team · SentinelOps','/status':'Status Page · SentinelOps','/audit':'Audit Logs · SentinelOps','/settings':'Settings · SentinelOps','/docs':'Documentation · SentinelOps','/api-reference':'API Reference · SentinelOps','/forgot-password':'Forgot password · SentinelOps','/reset-password':'Reset password · SentinelOps','/invite':'Workspace invite · SentinelOps','/analytics':'Analytics · SentinelOps'}
function RouteEffects(){const {pathname}=useLocation();useEffect(()=>{window.scrollTo({top:0});document.title=TITLES[pathname]||TITLES['/'+pathname.split('/')[1]]||'SentinelOps'},[pathname]);return null}
export default function App(){return <><RouteEffects/><ChunkBoundary><Suspense fallback={<div className="min-h-screen p-6 max-w-7xl mx-auto"><PageSkeleton/></div>}><Routes>
 <Route path="/" element={<Landing/>}/><Route path="/login" element={<Login/>}/><Route path="/register" element={<Register/>}/><Route path="/forgot-password" element={<Forgot/>}/><Route path="/reset-password" element={<Reset/>}/><Route path="/reset-password/:token" element={<Reset/>}/><Route path="/verify-email" element={<Verify/>}/><Route path="/verify-email/:token" element={<Verify/>}/><Route path="/invite/:token" element={<Invite/>}/><Route path="/status/:slug" element={<PublicStatus/>}/>
 <Route element={<Protected/>}>
  <Route path="/dashboard" element={<Dashboard/>}/><Route path="/health" element={<Health/>}/>
  <Route path="/websites" element={<Websites/>}/><Route path="/websites/:id" element={<WebsiteDetail/>}/>
  <Route path="/apis" element={<Apis/>}/><Route path="/apis/:id" element={<ApiDetail/>}/>
  <Route path="/servers" element={<Servers/>}/><Route path="/servers/:id" element={<ServerDetail/>}/><Route path="/network" element={<Network/>}/><Route path="/network/:id" element={<NetworkDetail/>}/><Route path="/agents" element={<Agents/>}/>
  <Route path="/incidents" element={<Incidents/>}/><Route path="/incidents/:id" element={<IncidentDetail/>}/>
  <Route path="/alerts" element={<Alerts/>}/><Route path="/insights" element={<Insights/>}/><Route path="/insights/:id" element={<InsightDetail/>}/><Route path="/recovery" element={<Recovery/>}/>
  <Route path="/analytics/performance" element={<Performance/>}/><Route path="/analytics/uptime" element={<UptimePage/>}/><Route path="/analytics/reports" element={<Reports/>}/>
  <Route path="/team" element={<Team/>}/><Route path="/status" element={<StatusPages/>}/><Route path="/audit" element={<Audit/>}/><Route path="/settings" element={<Settings/>}/>
  <Route path="/docs" element={<Docs/>}/><Route path="/api-reference" element={<ApiReference/>}/>
 </Route>
 <Route path="*" element={<div className="min-h-screen flex items-center justify-center p-4"><div className="card p-8 text-center max-w-md"><p className="font-bold mb-2">🛰️ SENTINELOPS</p><h1 className="text-2xl font-bold">404 — Page not found</h1><p className="text-sm text-muted mt-2">This page does not exist or was moved.</p><div className="flex justify-center gap-2 mt-5"><Link to="/" className="px-3 py-2 rounded-lg bg-emerald-600 text-white text-sm font-medium">Home</Link><Link to="/dashboard" className="px-3 py-2 rounded-lg border border-slate-600 text-sm">Command Center</Link></div></div></div>}/>
</Routes></Suspense></ChunkBoundary></>}
