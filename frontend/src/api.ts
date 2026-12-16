export type Dict = Record<string, any>;
export async function api<T=any>(path:string,options:RequestInit={}) : Promise<T> {
  const response=await fetch(`/api${path}`,options);
  if(!response.ok){const body=await response.json().catch(()=>({}));throw new Error(body.detail||`요청 실패 (${response.status})`);}
  return response.json();
}
export function fmt(value:any,digits=4):string{
  if(value==null||typeof value==='number'&&!Number.isFinite(value))return '—';
  if(typeof value==='number')return Number.isInteger(value)?value.toLocaleString():Math.abs(value)<.0001&&value!==0?value.toExponential(2):value.toLocaleString(undefined,{maximumFractionDigits:digits});
  if(typeof value==='object')return JSON.stringify(value);
  return String(value);
}
export function short(name:string){return name.split('/').pop()||name;}
