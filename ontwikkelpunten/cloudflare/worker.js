// Cloudflare Worker: shared development backlog API.
// Configure D1 binding DB and retain ACCESS_CODE for the original list.
// New lists use an independent 256-bit bearer code; only its SHA-256 hash is stored.
const ORIGIN = 'https://paltenburg.github.io';
const LIMIT = 512 * 1024;
const HEADERS = {
  'Access-Control-Allow-Origin': ORIGIN,
  'Access-Control-Allow-Methods': 'GET, PUT, POST, OPTIONS',
  'Access-Control-Allow-Headers': 'Authorization, Content-Type',
  'Cache-Control': 'no-store',
  'Vary': 'Origin',
  'Content-Type': 'application/json; charset=utf-8'
};
const response = (data,status=200) => new Response(JSON.stringify(data),{status,headers:HEADERS});
const digest = async s => new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s)));
const hex = bytes => Array.from(bytes,x=>x.toString(16).padStart(2,'0')).join('');
function bearer(request){return request.headers.get('Authorization')?.match(/^Bearer ([0-9a-f]{64})$/i)?.[1]??null;}
async function isLegacy(hash,env){
  if(!env.ACCESS_CODE)return false;
  const other=await digest(env.ACCESS_CODE);
  let diff=0;for(let i=0;i<hash.length;i++)diff|=hash[i]^other[i];
  return diff===0;
}
// Automatic initialization; original backlog table is never modified.
const CREATE_LISTS = "CREATE TABLE IF NOT EXISTS shared_lists (id TEXT PRIMARY KEY, revision INTEGER NOT NULL DEFAULT 0, items TEXT NOT NULL DEFAULT '{\"items\":[],\"colleagues\":[]}' CHECK(json_valid(items)), updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')))";
const MAX_LISTS=1000;
const INVITE_TTL=7*24*60*60*1000;
const INVITE_AAD=new TextEncoder().encode('ontwikkelpunten/invite/v1');
const b64url=bytes=>btoa(String.fromCharCode(...bytes)).replaceAll('+','-').replaceAll('/','_').replace(/=+$/,'');
const unb64url=value=>Uint8Array.from(atob(value.replaceAll('-','+').replaceAll('_','/')+'='.repeat((4-value.length%4)%4)),c=>c.charCodeAt(0));
async function inviteKey(db){
  await db.prepare('CREATE TABLE IF NOT EXISTS invite_config (id INTEGER PRIMARY KEY CHECK(id=1), secret TEXT NOT NULL)').run();
  const candidate=hex(crypto.getRandomValues(new Uint8Array(32)));
  await db.prepare('INSERT OR IGNORE INTO invite_config(id,secret) VALUES(1,?)').bind(candidate).run();
  const row=await db.prepare('SELECT secret FROM invite_config WHERE id=1').first();
  if(!row||!/^[a-f0-9]{64}$/.test(row.secret))throw Error('Invite key unavailable');
  return crypto.subtle.importKey('raw',Uint8Array.from(row.secret.match(/../g),v=>parseInt(v,16)),{name:'AES-GCM'},false,['encrypt','decrypt']);
}
async function issueInvite(db,code){
  const expiresAt=Date.now()+INVITE_TTL,iv=crypto.getRandomValues(new Uint8Array(12));
  const clear=new TextEncoder().encode(JSON.stringify({code,expiresAt}));
  const encrypted=new Uint8Array(await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:INVITE_AAD},await inviteKey(db),clear));
  const packed=new Uint8Array(iv.length+encrypted.length);packed.set(iv);packed.set(encrypted,iv.length);
  return {code:'op1.'+b64url(packed),expiresAt};
}
async function readInvite(db,value){
  if(!/^op1\.[A-Za-z0-9_-]{100,300}$/.test(value??''))return null;
  const key=await inviteKey(db);
  try{
    const bytes=unb64url(value.slice(4));
    if('op1.'+b64url(bytes)!==value||bytes.length<29)return null;
    const clear=await crypto.subtle.decrypt({name:'AES-GCM',iv:bytes.slice(0,12),additionalData:INVITE_AAD},key,bytes.slice(12));
    const data=JSON.parse(new TextDecoder().decode(clear));
    return /^[a-f0-9]{64}$/i.test(data.code??'')&&Number.isSafeInteger(data.expiresAt)&&data.expiresAt>Date.now()?data.code:null;
  }catch{return null;}
}
const CREATE_KEYS="CREATE TABLE IF NOT EXISTS list_keys (list_id TEXT PRIMARY KEY, code_hash TEXT NOT NULL UNIQUE)";
// Audit rows are written by SQLite triggers in the same transaction as the mutation.
const AUDIT_TABLE = "CREATE TABLE IF NOT EXISTS list_audit (list_id TEXT NOT NULL, seq INTEGER NOT NULL, revision INTEGER NOT NULL, at TEXT NOT NULL, kind TEXT NOT NULL, before_json TEXT, after_json TEXT, PRIMARY KEY(list_id,seq))";
function auditInsert(id,revision,kind,before,after,at="strftime('%Y-%m-%dT%H:%M:%fZ','now')"){
  return `INSERT INTO list_audit(list_id,seq,revision,at,kind,before_json,after_json)
    VALUES(${id},(SELECT COALESCE(MAX(seq),0)+1 FROM list_audit WHERE list_id=${id}),${revision},${at},'${kind}',${before},${after});`;
}
const keyRevision="CASE WHEN NEW.list_id='legacy' THEN (SELECT revision FROM backlog WHERE id=1) ELSE (SELECT revision FROM shared_lists WHERE id=NEW.list_id) END";
export const AUDIT_DDL=[AUDIT_TABLE,
  `CREATE TRIGGER IF NOT EXISTS audit_backlog_update AFTER UPDATE OF revision ON backlog WHEN OLD.revision<>NEW.revision BEGIN ${auditInsert("'legacy'","NEW.revision","change","OLD.items","NEW.items","NEW.updated_at")} END`,
  `CREATE TRIGGER IF NOT EXISTS audit_shared_update AFTER UPDATE OF revision ON shared_lists WHEN OLD.revision<>NEW.revision BEGIN ${auditInsert("NEW.id","NEW.revision","change","OLD.items","NEW.items","NEW.updated_at")} END`,
  `CREATE TRIGGER IF NOT EXISTS audit_shared_create AFTER INSERT ON shared_lists BEGIN ${auditInsert("NEW.id","NEW.revision","create","NULL","NEW.items","NEW.updated_at")} END`,
  `CREATE TRIGGER IF NOT EXISTS audit_key_insert AFTER INSERT ON list_keys BEGIN ${auditInsert("NEW.list_id",keyRevision,"rotate","NULL","NULL")} END`,
  `CREATE TRIGGER IF NOT EXISTS audit_key_update AFTER UPDATE OF code_hash ON list_keys WHEN OLD.code_hash<>NEW.code_hash BEGIN ${auditInsert("NEW.list_id",keyRevision,"rotate","NULL","NULL")} END`
];
async function ensureLists(db){
  await db.batch([CREATE_LISTS,CREATE_KEYS,...AUDIT_DDL].map(sql=>db.prepare(sql)));
}
const AUTH_GUARD="COALESCE((SELECT code_hash FROM list_keys WHERE list_id=?),?)=?";
async function resolveAccess(db,presented,original){
  const mapping=await db.prepare("SELECT list_id FROM list_keys WHERE code_hash=?").bind(presented).first();
  const id=mapping?.list_id??(presented===original?'legacy':presented);
  return {id,legacy:id==='legacy',original:id==='legacy'?original:id,presented};
}
// v3 supports multiple assignees; v1/v2 data is migrated on read.
function decode(row) {
  const stored=JSON.parse(row.items);
  const items=(Array.isArray(stored)?stored:stored.items).map(({id,text,assignee,assignees})=>({id,text,assignees:Array.isArray(assignees)?assignees:assignee==null?[]:[assignee]}));
  const colleagues=Array.isArray(stored)?[]:stored.colleagues;
  const title=Array.isArray(stored)?'Ontwikkelpunten':stored.title??'Ontwikkelpunten';
  return {apiVersion:3,multiList:true,listTitle:true,rotateCode:true,auditHistory:true,auditTitle:stored.auditTitle===true,title,revision:row.revision,updated_at:row.updated_at,items,colleagues};
}
async function state(db,access) {
  const {id,legacy,original,presented}=access;
  const row=legacy?await db.prepare('SELECT revision,items,updated_at FROM backlog WHERE id=1 AND '+AUTH_GUARD).bind(id,original,presented).first():await db.prepare('SELECT revision,items,updated_at FROM shared_lists WHERE id=? AND '+AUTH_GUARD).bind(id,id,original,presented).first();
  return row?decode(row):null;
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
    const creating=url.pathname==='/lists';
    const rotating=url.pathname==='/rotate', history=url.pathname==='/history';
    const inviting=url.pathname==='/invite', unlocking=url.pathname==='/unlock';
    if(!creating&&!rotating&&!inviting&&!unlocking&&!history&&url.pathname!=='/items')return response({error:'Not found'},404);
    const origin=request.headers.get('Origin');
    if(origin && origin!==ORIGIN) return response({error:'Forbidden'},403);
    if(request.method==='OPTIONS') return new Response(null,{status:204,headers:HEADERS});
    if(!(history?request.method==='GET':(creating||rotating||inviting||unlocking)?request.method==='POST':['GET','PUT'].includes(request.method)))return response({error:'Method not allowed'},405);
    if(!env.ACCESS_CODE||!env.DB)return response({error:'Server not configured'},503);
    try {
      const code=unlocking?await readInvite(env.DB,request.headers.get('Authorization')?.match(/^Bearer (op1\.[A-Za-z0-9_-]{100,300})$/)?.[1]):bearer(request);
      if(!code)return response({error:'Unauthorized'},401);
      const presented=hex(await digest(code)),original=hex(await digest(env.ACCESS_CODE));
      await ensureLists(env.DB);
      const access=await resolveAccess(env.DB,presented,original);
      const {id,legacy}=access;
      if(inviting||unlocking){
        const current=await state(env.DB,access);
        if(!current)return response({error:'Unauthorized or unknown list'},401);
        return inviting?response(await issueInvite(env.DB,code),201):response({sessionCode:code,state:current});
      }
      if(creating){
        if(presented===original||id!==presented)return response({error:'Reserved list code'},409);
        // A rotated initial code must not recreate its old list.
        await env.DB.prepare('INSERT OR IGNORE INTO shared_lists(id) SELECT ? WHERE (SELECT COUNT(*) FROM shared_lists) < ? AND NOT EXISTS (SELECT 1 FROM list_keys WHERE list_id=? OR code_hash=?)').bind(id,MAX_LISTS,id,presented).run();
        const created=await state(env.DB,access);
        return created?response(created,201):response({error:'List limit or unavailable code'},409);
      }
      if(history){
        const cursor=url.searchParams.get('before');
        if(cursor!==null&&(!/^\d+$/.test(cursor)||!Number.isSafeInteger(Number(cursor))||Number(cursor)<1))return response({error:'Invalid cursor'},400);
        const current=await state(env.DB,access);
        if(!current)return response({error:'Unauthorized or unknown list'},401);
        const rows=await env.DB.prepare("SELECT seq,revision,at,kind,before_json,after_json FROM list_audit WHERE list_id=? AND seq<? AND "+AUTH_GUARD+" ORDER BY seq DESC LIMIT 5")
          .bind(id,cursor===null?Number.MAX_SAFE_INTEGER:Number(cursor),id,access.original,presented).all();
        const records=rows.results;
        return response({records,next:records.length===5?records[records.length-1].seq:null});
      }
      if(request.method==='GET'){
        const current=await state(env.DB,access);
        return current?response(current):response({error:'Unauthorized or unknown list'},401);
      }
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
      if(rotating){
        if(typeof data?.newCode!=='string'||!/^[0-9a-f]{64}$/.test(data.newCode))return response({error:'Invalid new code'},400);
        const next=hex(await digest(data.newCode));
        if(next===original||next===presented)return response({error:'Unavailable code'},409);
        // Authenticate and replace the key in one statement. The data row and its stable ID never move.
        // Old in-flight writes also have the same auth guard in their UPDATE statement.
        const exists=legacy?'EXISTS (SELECT 1 FROM backlog WHERE id=1)':'EXISTS (SELECT 1 FROM shared_lists WHERE id=?)';
        const sql="INSERT INTO list_keys(list_id,code_hash) SELECT ?,? WHERE "+AUTH_GUARD+" AND "+exists+" AND NOT EXISTS (SELECT 1 FROM shared_lists WHERE id=?) AND NOT EXISTS (SELECT 1 FROM list_keys WHERE code_hash=?) ON CONFLICT(list_id) DO UPDATE SET code_hash=excluded.code_hash RETURNING list_id";
        const bindings=[id,next,id,access.original,presented,...(legacy?[]:[id]),next,next];
        const rotated=await env.DB.prepare(sql).bind(...bindings).first();
        if(!rotated){
          const current=await state(env.DB,access);
          return response({error:current?'Unavailable code':'Unauthorized or unknown list'},current?409:401);
        }
        // Do not return credentials or expose the stable ID.
        return response({ok:true});
      }
      if(data?.apiVersion!==3) return response({error:'Refresh the website to use the current version'},426);
      if(!Number.isSafeInteger(data.revision)||data.revision<0||!validColleagues(data.colleagues)||!valid(data.items,data.colleagues)) return response({error:'Invalid list'},400);
      if(data.title!==undefined&&(typeof data.title!=='string'||!data.title.trim()||data.title.length>120||/[\r\n]/.test(data.title)))return response({error:'Invalid title'},400);
      // Preserve the server title migration marker across edits by older clients.
      const current=await state(env.DB,access);
      if(!current)return response({error:'Unauthorized or unknown list'},401);
      if(current.revision!==data.revision)return response({conflict:true,...current},409);
      const title=data.title?.trim()??current.title;
      const auditTitle=current.auditTitle||data.auditTitle===true;
      const items=JSON.stringify({title,auditTitle,items:data.items.map(({id,text,assignees})=>({id,text,assignees})),colleagues:data.colleagues.map(({id,name})=>({id,name:name.trim()}))});
      const row=legacy?
        await env.DB.prepare("UPDATE backlog SET items=?,revision=revision+1,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=1 AND revision=? AND "+AUTH_GUARD+" RETURNING revision,items,updated_at").bind(items,data.revision,id,access.original,presented).first():
        await env.DB.prepare("UPDATE shared_lists SET items=?,revision=revision+1,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=? AND revision=? AND "+AUTH_GUARD+" RETURNING revision,items,updated_at").bind(items,id,data.revision,id,access.original,presented).first();
      if(!row){
        const current=await state(env.DB,access);
        return current?response({conflict:true,...current},409):response({error:'Unauthorized or unknown list'},401);
      }
      return response(decode(row));
    } catch { return response({error:'Server error'},500); }
  }
};
