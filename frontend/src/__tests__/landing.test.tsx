import {describe,it,expect,vi} from 'vitest'
import {render,screen} from '@testing-library/react'
import {MemoryRouter} from 'react-router-dom'
import Landing from '../pages/Landing'
vi.mock('../context/AuthContext',()=>({useAuth:()=>({user:null,loading:false})}))
describe('landing page',()=>{
 it('explains the product with honest free-tier note and CTAs',()=>{
  render(<MemoryRouter><Landing/></MemoryRouter>)
  expect(screen.getByText(/Know the moment something breaks/)).toBeTruthy()
  expect(screen.getByText('Website & API checks')).toBeTruthy()
  expect(screen.getByText(/take about a minute to wake/)).toBeTruthy()
  expect(screen.getAllByText(/Create free account|Start monitoring/).length).toBeGreaterThan(0)
 })
})
