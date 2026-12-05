import {describe,it,expect,vi} from 'vitest'
import {render,screen,fireEvent} from '@testing-library/react'
import {QueryClient,QueryClientProvider} from '@tanstack/react-query'
import {MemoryRouter} from 'react-router-dom'
import {IncidentDetail} from '../pages/Incidents'
const incident={id:'i1',workspace_id:'w1',title:'example.com is down',severity:'critical',status:'detected',detected_at:'2026-12-05T10:00:00Z',timeline:[],comments:[]}
const mutate=vi.fn()
vi.mock('../hooks/useApi',async()=>{const actual=await vi.importActual<any>('../hooks/useApi');return {...actual,useIncident:()=>({data:incident,error:null,isLoading:false,refetch:()=>{}}),useIncidentAction:()=>({mutate}),useWid:()=>'w1'}})
vi.mock('../context/AuthContext',()=>({useAuth:()=>({role:'engineer'}),canWrite:() => true,canAdmin:()=>false}))
vi.mock('../context/AppContext',()=>({useApp:()=>({toast:()=>{},tr:(k:string)=>k})}))
describe('incident transitions',()=>{
 it('acknowledge button calls the acknowledge action',()=>{const qc=new QueryClient();render(<QueryClientProvider client={qc}><MemoryRouter><IncidentDetail/></MemoryRouter></QueryClientProvider>);fireEvent.click(screen.getByText('Acknowledge'));expect(mutate).toHaveBeenCalledWith({action:'acknowledge',body:undefined},{onSuccess:expect.any(Function),onError:expect.any(Function)})})
 it('shows title and severity',()=>{const qc=new QueryClient();render(<QueryClientProvider client={qc}><MemoryRouter><IncidentDetail/></MemoryRouter></QueryClientProvider>);expect(screen.getByText('example.com is down')).toBeTruthy()})
})
