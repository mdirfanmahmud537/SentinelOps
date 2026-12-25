import {describe,it,expect,vi,beforeEach} from 'vitest'
import {render,screen,fireEvent} from '@testing-library/react'
import {MemoryRouter} from 'react-router-dom'
import {api,apiFetch,setTokens,clearTokens,wsUrl,formatDetail} from '../services/api'
import {fmtDate,fmtDuration,fmtAgo,initials} from '../utils/format'
import {Pager,BackLink} from '../components/ui'

beforeEach(()=>{localStorage.clear();vi.restoreAllMocks()})

describe('api auth error handling',()=>{
 it('login 401 surfaces the real error and does not refresh/redirect',async()=>{
  setTokens('stale-access','stale-refresh')
  const fetchMock=vi.fn().mockResolvedValue(new Response(JSON.stringify({detail:'Invalid credentials'}),{status:401}))
  vi.stubGlobal('fetch',fetchMock)
  await expect(api('/auth/login',{method:'POST',body:'{}'})).rejects.toThrow('Invalid credentials')
  expect(fetchMock).toHaveBeenCalledTimes(1) // no refresh attempt
  expect(localStorage.getItem('sentinelops_access')).toBe('stale-access')
 })
 it('formats FastAPI 422 detail arrays readably',()=>{
  expect(formatDetail([{loc:['body','email'],msg:'value is not a valid email'}],422)).toBe('email: value is not a valid email')
  expect(formatDetail('Nope',400)).toBe('Nope')
  expect(formatDetail(undefined,500)).toBe('HTTP 500')
 })
 it('clearTokens also clears the stored workspace',()=>{
  setTokens('a','b');localStorage.setItem('sentinelops_workspace','w1');clearTokens()
  expect(localStorage.getItem('sentinelops_workspace')).toBeNull()
 })
 it('wsUrl encodes token and workspace id',()=>{
  setTokens('a+b/c=','r')
  const u=wsUrl('w 1')
  expect(u).toContain('token=a%2Bb%2Fc%3D')
  expect(u).toContain('workspace_id=w%201')
 })
 it('GET 502 cold-start retry still allows a later 401 refresh',async()=>{
  setTokens('old','good-refresh')
  const fetchMock=vi.fn()
   .mockResolvedValueOnce(new Response('bad gateway',{status:502}))
   .mockResolvedValueOnce(new Response(JSON.stringify({detail:'expired'}),{status:401}))
   .mockResolvedValueOnce(new Response(JSON.stringify({access_token:'new',refresh_token:'r2'}),{status:200}))
   .mockResolvedValueOnce(new Response(JSON.stringify({ok:true}),{status:200}))
  vi.stubGlobal('fetch',fetchMock)
  vi.useFakeTimers()
  const p=apiFetch('/workspaces/x/dashboard')
  await vi.advanceTimersByTimeAsync(3100)
  const res=await p
  vi.useRealTimers()
  expect(res.status).toBe(200)
  expect(localStorage.getItem('sentinelops_access')).toBe('new')
 })
})

describe('formatters survive bad input',()=>{
 it('invalid dates render as —, not "Invalid Date"',()=>{
  expect(fmtDate('not-a-date')).toBe('—');expect(fmtAgo('nope')).toBe('—')
 })
 it('durations round and clamp',()=>{
  expect(fmtDuration(90.6)).toBe('1m 31s');expect(fmtDuration(-5)).toBe('0s');expect(fmtDuration(NaN)).toBe('—')
 })
 it('initials handles extra spaces and empty names',()=>{
  expect(initials('  Md  Irfan Mahmud ')).toBe('MI');expect(initials('')).toBe('?')
 })
})

describe('pager + back link',()=>{
 it('pager navigates and disables at the ends',()=>{
  const on=vi.fn();render(<Pager page={1} pages={3} total={120} onPage={on}/>)
  expect(screen.getByRole('button',{name:/Previous/})).toBeDisabled()
  fireEvent.click(screen.getByRole('button',{name:/Next/}));expect(on).toHaveBeenCalledWith(2)
  expect(screen.getByText(/120 total/)).toBeTruthy()
 })
 it('pager hides for a single page',()=>{
  const {container}=render(<Pager page={1} pages={1} onPage={()=>{}}/>);expect(container.firstChild).toBeNull()
 })
 it('back link is an SPA link with the right href',()=>{
  render(<MemoryRouter><BackLink to="/apis" label="All services"/></MemoryRouter>)
  expect(screen.getByRole('link',{name:/All services/})).toHaveAttribute('href','/apis')
 })
})
