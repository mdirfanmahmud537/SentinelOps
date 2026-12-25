import {describe,it,expect,vi} from 'vitest'
import {render,screen} from '@testing-library/react'
import {QueryClient,QueryClientProvider} from '@tanstack/react-query'
import {MemoryRouter} from 'react-router-dom'
import Dashboard from '../pages/Dashboard'
vi.mock('../hooks/useApi',async()=>{const actual=await vi.importActual<any>('../hooks/useApi');return {...actual,useDashboard:()=>({data:{services_total:0,services_up:0,services_down:0,services_degraded:0,incidents_active:0,incidents_resolved_30d:0,uptime_30d_pct:0,avg_response_ms:0,hosts:{online:0,total:0,cpu_avg:0,memory_avg:0,disk_max:0},recent_alerts:[],recent_activity:[],recent_incidents:[]},error:null,isLoading:false,refetch:()=>{}}),useTimeseries:()=>({data:{points:[]}})}})
vi.mock('../hooks/useWebSocket',()=>({useWebSocket:()=>({connected:false,lastEvent:null})}))
vi.mock('../context/AuthContext',()=>({useAuth:()=>({workspace:{id:'w1'}}),canWrite:()=>true,canAdmin:()=>true}))
describe('dashboard empty state',()=>{
 it('shows honest zeros and empty states, no fake data',()=>{const qc=new QueryClient();render(<QueryClientProvider client={qc}><MemoryRouter><Dashboard/></MemoryRouter></QueryClientProvider>);expect(screen.getByText('Command Center')).toBeTruthy();expect(screen.getByText('No alerts yet.')).toBeTruthy();expect(screen.getByText('No incidents yet.')).toBeTruthy();expect(screen.getByText('No timeseries data yet.')).toBeTruthy();expect(screen.getAllByText('Add website').length).toBeGreaterThan(0);expect(screen.getAllByText('Install agent').length).toBeGreaterThan(0);const down=screen.getByText('Services down').parentElement!.querySelector('p:nth-child(2)')!;expect(down.className).not.toContain('text-red-400')})
})
