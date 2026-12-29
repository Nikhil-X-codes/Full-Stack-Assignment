let refreshing;
function csrf() { return document.cookie.split('; ').find(v=>v.startsWith('csrftoken='))?.split('=')[1] || ''; }
export async function api(path, options={}, retry=true) {
 const isForm=options.body instanceof FormData;
 const response=await fetch('/api'+path,{...options, credentials:'same-origin',headers:{
  ...(!isForm?{'Content-Type':'application/json'}:{}),'X-CSRFToken':csrf(),...options.headers}});
 if(response.status===401 && retry && !path.startsWith('/auth/')) {
  refreshing ||= api('/auth/refresh/',{method:'POST'},false).finally(()=>{refreshing=null;});
  try {await refreshing; return await api(path,options,false);} catch { /* use original status */ }
 }
 if(response.status===204) return null;
 const data=await response.json().catch(()=>({detail:'The service is unavailable. Please retry.'}));
 if(!response.ok){
  const message=response.status===429?'Too many requests. Please wait a minute.':
    typeof data.detail==='string'?data.detail:Object.entries(data).map(([k,v])=>`${k}: ${Array.isArray(v)?v.join(' '):v}`).join(' ');
  const err=new Error(message||'Request failed.');err.status=response.status;throw err;
 }
 return data;
}
export const money=paise=>paise===0?'Free':new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR'}).format(paise/100);
export const date=value=>new Intl.DateTimeFormat(undefined,{dateStyle:'medium',timeStyle:'short'}).format(new Date(value));
export async function upload(file) {const body=new FormData();body.append('file',file);return api('/uploads/',{method:'POST',body});}
