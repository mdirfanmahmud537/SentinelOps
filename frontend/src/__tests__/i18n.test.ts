import {describe,it,expect} from 'vitest'
import en from '../i18n/en.json';import bn from '../i18n/bn.json';import {missingKeys,t} from '../i18n'
describe('i18n coverage',()=>{
 it('every en key exists in bn',()=>{expect(missingKeys()).toEqual([])})
 it('t falls back to key for unknown',()=>{expect(t('no_such_key_xyz')).toBe('no_such_key_xyz')})
 it('bn has same count as en',()=>{expect(Object.keys(bn).length).toBe(Object.keys(en).length)})
})
