import {Routes,Route,Navigate,Outlet} from 'react-router-dom'
import {Layout} from './components/Layout';import {useAuth} from './context/AuthContext'
import {Login,Register,Forgot,Reset,Invite} from './pages/Auth'
import Dashboard from './pages/Dashboard';import Health from './pages/Health'
import {Websites,WebsiteDetail,Apis,ApiDetail,Servers,ServerDetail,Network,Agents,Insights,InsightDetail,Performance,UptimePage,Docs,ApiReference} from './pages/SimplePages'
import {Incidents,IncidentDetail} from './pages/Incidents';import Alerts from './pages/Alerts';import Recovery from './pages/Recovery'
import {Team,StatusPages,PublicStatus,Audit,Reports,Settings} from './pages/Management'
function Protected(){const {user,loading}=useAuth();if(loading)return <div className="p-8">Loading…</div>;if(!user)return <Navigate to="/login" replace/>;return <Layout><Outlet/></Layout>}
export default function App(){return <Routes>
 <Route path="/login" element={<Login/>}/><Route path="/register" element={<Register/>}/><Route path="/forgot-password" element={<Forgot/>}/><Route path="/reset-password/:token" element={<Reset/>}/><Route path="/invite/:token" element={<Invite/>}/><Route path="/status/:slug" element={<PublicStatus/>}/>
 <Route element={<Protected/>}>
  <Route path="/" element={<Navigate to="/dashboard" replace/>}/><Route path="/dashboard" element={<Dashboard/>}/><Route path="/health" element={<Health/>}/>
  <Route path="/websites" element={<Websites/>}/><Route path="/websites/:id" element={<WebsiteDetail/>}/>
  <Route path="/apis" element={<Apis/>}/><Route path="/apis/:id" element={<ApiDetail/>}/>
  <Route path="/servers" element={<Servers/>}/><Route path="/servers/:id" element={<ServerDetail/>}/><Route path="/network" element={<Network/>}/><Route path="/agents" element={<Agents/>}/>
  <Route path="/incidents" element={<Incidents/>}/><Route path="/incidents/:id" element={<IncidentDetail/>}/>
  <Route path="/alerts" element={<Alerts/>}/><Route path="/insights" element={<Insights/>}/><Route path="/insights/:id" element={<InsightDetail/>}/><Route path="/recovery" element={<Recovery/>}/>
  <Route path="/analytics/performance" element={<Performance/>}/><Route path="/analytics/uptime" element={<UptimePage/>}/><Route path="/analytics/reports" element={<Reports/>}/>
  <Route path="/team" element={<Team/>}/><Route path="/status" element={<StatusPages/>}/><Route path="/audit" element={<Audit/>}/><Route path="/settings" element={<Settings/>}/>
  <Route path="/docs" element={<Docs/>}/><Route path="/api-reference" element={<ApiReference/>}/>
 </Route>
 <Route path="*" element={<div className="p-8"><h1 className="text-2xl font-bold">404 — Page not found</h1><a href="/dashboard" className="text-emerald-400 underline">Go to Command Center</a></div>}/>
</Routes>}
