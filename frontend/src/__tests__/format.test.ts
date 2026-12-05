import {describe,it,expect} from 'vitest'
import {fmtMs,fmtPct,fmtDuration,fmtDate} from '../utils/format'
describe('formatters',()=>{
 it('fmtMs',()=>{expect(fmtMs(123)).toBe('123 ms');expect(fmtMs(null)).toBe('—')})
 it('fmtPct',()=>{expect(fmtPct(99.95)).toBe('100.0%');expect(fmtPct(undefined)).toBe('—')})
 it('fmtDuration',()=>{expect(fmtDuration(45)).toBe('45s');expect(fmtDuration(90)).toBe('1m 30s');expect(fmtDuration(7200)).toBe('2.0h')})
 it('fmtDate handles invalid',()=>{expect(fmtDate(null)).toBe('—')})
})
