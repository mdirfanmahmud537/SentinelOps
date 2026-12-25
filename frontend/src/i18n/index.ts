import en from './en.json'; import bn from './bn.json'
export type Lang='en'|'bn'; export const dicts:Record<Lang,Record<string,string>>={en,bn}
export function getLang():Lang{try{const v=localStorage.getItem('sentinelops_lang');return v==='bn'?'bn':'en'}catch{return 'en'}}
export function t(key:string,lang?:Lang):string{const l=lang||getLang();return dicts[l]?.[key]??dicts.en[key]??key}
export function missingKeys():string[]{return Object.keys(en).filter(k=>!(k in bn))}
