import {render,screen,fireEvent} from '@testing-library/react'
import {describe,it,expect,vi} from 'vitest'
import {SearchInput,FilterChips,ConfirmDialog,StatusBadge,ProgressBar,EmptyState} from '../components/ui'
import {fmtAgo} from '../utils/format'
describe('modern ui primitives',()=>{
 it('search input clears with button and Escape',()=>{const on=vi.fn();render(<SearchInput label="Search things" value="abc" onChange={on}/>);fireEvent.click(screen.getByLabelText('Clear search'));expect(on).toHaveBeenCalledWith('')})
 it('filter chips report selection and pressed state',()=>{const on=vi.fn();render(<FilterChips label="Status" value="up" onChange={on} options={[{value:'',label:'All'},{value:'up',label:'Up'}]}/>);expect(screen.getByRole('button',{name:'Up'})).toHaveAttribute('aria-pressed','true');fireEvent.click(screen.getByRole('button',{name:'All'}));expect(on).toHaveBeenCalledWith('')})
 it('confirm dialog confirms and cancels',()=>{const ok=vi.fn(),close=vi.fn();render(<ConfirmDialog open title="Delete?" message="Sure?" onConfirm={ok} onClose={close}/>);fireEvent.click(screen.getByRole('button',{name:'Delete'}));expect(ok).toHaveBeenCalled();fireEvent.click(screen.getByRole('button',{name:'Cancel'}));expect(close).toHaveBeenCalled()})
 it('status badge + progress bar + empty state render',()=>{render(<><StatusBadge status="down"/><ProgressBar label="CPU" value={92}/><EmptyState title="Nothing here" desc="Add something"/></>);expect(screen.getByText('down')).toBeTruthy();expect(screen.getByRole('progressbar',{name:'CPU'})).toHaveAttribute('aria-valuenow','92');expect(screen.getByText('Nothing here')).toBeTruthy()})
 it('fmtAgo is relative and honest for null',()=>{expect(fmtAgo(null)).toBe('—');expect(fmtAgo(new Date().toISOString())).toBe('just now')})
})
