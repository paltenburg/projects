// Cloudflare Worker: shared development backlog API.
// Configure D1 binding DB and secret ACCESS_CODE (never put the secret in Git).
const ORIGIN = 'https://paltenburg.github.io';
const LIMIT = 512 * 1024;
const HEADERS = {
  'Access-Control-Allow-Origin': ORIGIN,
  'Access-Control-Allow-Methods': 'GET, PUT, OPTIONS',
  'Access-Control-Allow-Headers': 'Authorization, Content-Type',
  'Cache-Control': 'no-store',
  'Vary': 'Origin',
  'Content-Type': 'application/json; charset=utf-8'
};
const response = (data,status=200) => new Response(JSON.stringify(data),{status,headers:HEADERS});
const digest = async s => new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s)));
async function authorized(request,env) {
  if (!env.ACCESS_CODE) return false;
  const token = request.headers.get('Authorization')?.match(/^Bearer ([0-9a-f]{64})$/i)?.[1];
  if (!token) return false;
  const [a,b] = await Promise.all([digest(token),digest(env.ACCESS_CODE)]);
  let diff=0; for(let i=0;i<a.length;i++) diff |= a[i]^b[i];
  return diff===0;
}
// v3 supports multiple assignees; v1/v2 data is migrated on read.
function decode(row) {
  const stored=JSON.parse(row.items);
  const items=(Array.isArray(stored)?stored:stored.items).map(({id,text,assignee,assignees})=>({id,text,assignees:Array.isArray(assignees)?assignees:assignee==null?[]:[assignee]}));
  const colleagues=Array.isArray(stored)?[]:stored.colleagues;
  return {apiVersion:3,revision:row.revision,updated_at:row.updated_at,items,colleagues};
}
async function state(db) {
  const row=await db.prepare('SELECT revision, items, updated_at FROM backlog WHERE id=1').first();
  if (!row) throw Error('Database not initialized');
  return decode(row);
}
function validColleagues(colleagues) {
  if(!Array.isArray(colleagues)||colleagues.length>100) return false;
  const ids=new Set(),names=new Set();
  for(const person of colleagues) {
    if(!person||typeof person.id!=='string'||!person.id||person.id.length>128||ids.has(person.id)||typeof person.name!=='string'||!person.name.trim()||person.name.length>100) return false;
    const name=person.name.trim().toLowerCase();
    if(names.has(name)) return false;
    ids.add(person.id);names.add(name);
  }
  return true;
}
function valid(items,colleagues) {
  if(!Array.isArray(items)||items.length>2000) return false;
  const ids=new Set(), people=new Set(colleagues.map(p=>p.id));
  for(const item of items) {
    if(!item||typeof item.id!=='string'||item.id.length<1||item.id.length>128||ids.has(item.id)||typeof item.text!=='string'||!item.text.trim()||item.text.length>4000) return false;
    if(!Array.isArray(item.assignees)||new Set(item.assignees).size!==item.assignees.length||item.assignees.some(id=>typeof id!=='string'||!people.has(id))) return false;
    ids.add(item.id);
  }
  return true;
}
export default {
  async fetch(request,env) {
    const url=new URL(request.url);
    if(url.pathname!=='/items') return response({error:'Not found'},404);
    const origin=request.headers.get('Origin');
    if(origin && origin!==ORIGIN) return response({error:'Forbidden'},403);
    if(request.method==='OPTIONS') return new Response(null,{status:204,headers:HEADERS});
    if(!['GET','PUT'].includes(request.method)) return response({error:'Method not allowed'},405);
    if(!env.ACCESS_CODE||!env.DB) return response({error:'Server not configured'},503);
    if(!await authorized(request,env)) return response({error:'Unauthorized'},401);
    try {
      if(request.method==='GET') return response(await state(env.DB));
      const size=Number(request.headers.get('Content-Length'));
      if(size>LIMIT) return response({error:'List too large'},413);
      // Bound the request body even when Content-Length is absent.
      const reader=request.body?.getReader();
      if(!reader) return response({error:'Missing body'},400);
      const decoder=new TextDecoder();
      let total=0,raw='';
      while(true) {
        const {done,value}=await reader.read();
        if(done) break;
        total+=value.byteLength;
        if(total>LIMIT) { await reader.cancel(); return response({error:'List too large'},413); }
        raw+=decoder.decode(value,{stream:true});
      }
      raw+=decoder.decode();
      let data;try{data=JSON.parse(raw)}catch{return response({error:'Invalid JSON'},400)}
      if(data?.apiVersion!==3) return response({error:'Refresh the website to use the current version'},426);
      if(!Number.isSafeInteger(data.revision)||data.revision<0||!validColleagues(data.colleagues)||!valid(data.items,data.colleagues)) return response({error:'Invalid list'},400);
      const items=JSON.stringify({items:data.items.map(({id,text,assignees})=>({id,text,assignees})),colleagues:data.colleagues.map(({id,name})=>({id,name:name.trim()}))});
      const row=await env.DB.prepare("UPDATE backlog SET items=?,revision=revision+1,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=1 AND revision=? RETURNING revision,items,updated_at").bind(items,data.revision).first();
      if(!row) return response({conflict:true,...await state(env.DB)},409);
      return response(decode(row));
    } catch { return response({error:'Server error'},500); }
  }
};
