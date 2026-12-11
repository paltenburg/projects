// Routewacht public subscription API. All personal data stays in D1 and trusted scan jobs.
const SITE='https://paltenburg.github.io/projects/routewacht/';
const ORIGIN=new URL(SITE).origin;
const DAY=86400, encoder=new TextEncoder();
const now=()=>Math.floor(Date.now()/1000);
const bytes=n=>Array.from(crypto.getRandomValues(new Uint8Array(n)),x=>x.toString(16).padStart(2,'0')).join('');
async function hash(s){return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',encoder.encode(s))),x=>x.toString(16).padStart(2,'0')).join('')}
async function keyed(env,s){const k=await crypto.subtle.importKey('raw',encoder.encode(env.RATE_KEY),{name:'HMAC',hash:'SHA-256'},false,['sign']);return Array.from(new Uint8Array(await crypto.subtle.sign('HMAC',k,encoder.encode(s))),x=>x.toString(16).padStart(2,'0')).join('')}
class HttpError extends Error{constructor(status,message){super(message);this.status=status}}
function assert(ok,msg='Ongeldige invoer',code=400){if(!ok)throw new HttpError(code,msg)}
function json(data,status=200){return Response.json(data,{status,headers:{'Access-Control-Allow-Origin':ORIGIN,'Access-Control-Allow-Methods':'POST, OPTIONS, GET','Access-Control-Allow-Headers':'Content-Type','Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer'}})}
async function body(req){assert(req.headers.get('content-type')?.startsWith('application/json'),'JSON vereist',415);const reader=req.body?.getReader();assert(reader,'Lege aanvraag');let size=0;const chunks=[];while(true){const {done,value}=await reader.read();if(done)break;size+=value.length;if(size>384000){await reader.cancel();throw new HttpError(413,'Aanvraag te groot')}chunks.push(value)}const all=new Uint8Array(size);let offset=0;for(const c of chunks){all.set(c,offset);offset+=c.length}try{return JSON.parse(new TextDecoder().decode(all))}catch{throw new HttpError(400,'Ongeldige JSON')}}
function validateRoutes(routes){
  assert(Array.isArray(routes)&&routes.length>=1&&routes.length<=5,'Maximaal vijf routes');
  let total=0;const ids=new Set();
  return routes.map(r=>{
    assert(r&&typeof r==='object'&&typeof r.id==='string'&&/^[a-zA-Z0-9_-]{1,80}$/.test(r.id)&&!ids.has(r.id),'Ongeldige route-ID');ids.add(r.id);
    assert(typeof r.name==='string'&&r.name.trim().length>0&&r.name.length<=100,'Ongeldige routenaam');
    assert(Array.isArray(r.line)&&r.line.length>=2&&r.line.length<=8000,'Route bevat te veel punten of is leeg');
    total+=r.line.length;assert(total<=12000,'Maximaal 12.000 routepunten totaal');
    const line=r.line.map(c=>{assert(Array.isArray(c)&&c.length===2&&Number.isFinite(c[0])&&Number.isFinite(c[1])&&c[0]>=2&&c[0]<=9&&c[1]>=49&&c[1]<=55,'Route buiten ondersteund gebied');return c.map(v=>Math.round(v*1e6)/1e6)});
    assert(Array.isArray(r.days)&&r.days.length>0&&r.days.every(d=>Number.isInteger(d)&&d>=0&&d<=6),'Ongeldige reisdagen');
    const time=t=>typeof t==='string'&&/^([01]\d|2[0-3]):[0-5]\d$/.test(t);
    assert(time(r.out)&&(r.back===''||time(r.back)),'Ongeldige reistijden');
    assert(Number.isInteger(r.duration)&&r.duration>=1&&r.duration<=720&&[1,7,30].includes(r.horizon)&&[15,35,75,150].includes(r.radius)&&['full','partial','all'].includes(r.kind),'Ongeldige routefilters');
    return {id:r.id,name:r.name.trim(),line,days:[...new Set(r.days)],out:r.out,back:r.back,duration:r.duration,horizon:r.horizon,radius:r.radius,kind:r.kind};
  });
}
async function quota(env,key,limit,expires){
  const row=await env.DB.prepare('INSERT INTO rate_limits(key,count,expires) VALUES(?,1,?) ON CONFLICT(key) DO UPDATE SET count=count+1 WHERE count<? RETURNING count').bind(key,expires,limit).first();
  return !!row;
}
async function daily(env,key,limit){const d=Math.floor(now()/DAY);return quota(env,key+':'+d,limit,(d+1)*DAY)}
async function mail(env,to,subject,text){
  assert(await daily(env,'mail-total',250),'Daglimiet bereikt',429);
  const resp=await fetch('https://api.brevo.com/v3/smtp/email',{method:'POST',headers:{'api-key':env.BREVO_API_KEY,'Content-Type':'application/json','Accept':'application/json'},body:JSON.stringify({sender:{name:'Routewacht',email:env.SENDER_EMAIL},to:[{email:to}],subject,textContent:text})});
  if(!resp.ok){await resp.body?.cancel();throw new HttpError(503,'E-mailverzending tijdelijk niet beschikbaar')}
  await resp.body?.cancel();
}
async function captcha(env,token,ip){
  assert(typeof token==='string'&&token.length>0&&token.length<=2048,'Spambeveiliging vereist');
  const f=new URLSearchParams({secret:env.TURNSTILE_SECRET,response:token,remoteip:ip});
  const resp=await fetch('https://challenges.cloudflare.com/turnstile/v0/siteverify',{method:'POST',body:f});assert(resp.ok,'Spambeveiliging niet beschikbaar',503);
  const r=await resp.json();assert(r.success&&r.hostname===new URL(SITE).hostname&&r.action==='routewacht-signup','Spambeveiliging mislukt');
}
async function lookup(env,token){
  assert(typeof token==='string'&&/^[a-f0-9]{64}$/.test(token),'Ongeldige beheerlink',404);
  const row=await env.DB.prepare('SELECT * FROM subscriptions WHERE token_hash=? AND expires>?').bind(await hash(token),now()).first();
  assert(row,'Link verlopen of abonnement verwijderd',404);return row;
}
function link(token){return SITE+'abonnement.html#'+token}
async function signup(req,env,b){
  const ip=req.headers.get('CF-Connecting-IP')||'unknown';assert(await daily(env,'ip:'+await keyed(env,ip),8),'Te veel aanvragen',429);
  await captcha(env,b.captcha,ip);
  const email=typeof b.email==='string'?b.email.trim().toLowerCase():'';
  assert(email.length<=254&&/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email),'Ongeldig e-mailadres');
  assert(b.consent===true,'Toestemming is vereist');const routes=validateRoutes(b.routes);
  assert(await daily(env,'email:'+await keyed(env,email),2),'Te veel aanvragen voor dit adres',429);
  assert(await daily(env,'signup',40),'Daglimiet voor aanmeldingen bereikt',429);
  const count=await env.DB.prepare('SELECT count(*) AS n FROM subscriptions WHERE expires>?').bind(now()).first();
  assert(count.n<500,'Routewacht heeft de proefcapaciteit bereikt',503);
  const same=await env.DB.prepare('SELECT count(*) AS n FROM subscriptions WHERE email=? AND expires>?').bind(email,now()).first();
  assert(same.n<3,'Maximaal drie abonnementen per adres',429);
  const token=bytes(32),id=crypto.randomUUID(),t=now();
  await env.DB.prepare('INSERT INTO subscriptions(id,email,token_hash,config,status,created,updated,expires) VALUES(?,?,?,?,?,?,?,?)').bind(id,email,await hash(token),JSON.stringify(routes),'pending',t,t,t+DAY).run();
  try{await mail(env,email,'Bevestig je Routewacht-abonnement','Je hebt een abonnement aangevraagd bij Routewacht.\n\nBevestig via deze link (24 uur geldig):\n'+link(token)+'\n\nGeen aanvraag gedaan? Negeer deze mail. Er worden geen meldingen verstuurd zonder bevestiging.')}
  catch(e){await env.DB.prepare('DELETE FROM subscriptions WHERE id=? AND status=?').bind(id,'pending').run();throw e}
  return json({ok:true,message:'Bevestigingsmail aangevraagd. Controleer je inbox en spammap.'});
}
async function publicAPI(req,env,path,b){
  if(path==='/subscribe')return signup(req,env,b);
  const s=await lookup(env,b.token);
  if(path==='/manage')return json({status:s.status,routes:JSON.parse(s.config),revision:s.revision});
  if(path==='/confirm'){if(s.status==='pending'){await env.DB.prepare("UPDATE subscriptions SET status='active',expires=?,updated=? WHERE id=? AND status='pending'").bind(now()+365*DAY,now(),s.id).run()}return json({ok:true})}
  if(path==='/delete'){await env.DB.prepare('DELETE FROM subscriptions WHERE id=?').bind(s.id).run();return json({ok:true})}
  assert(s.status==='active','Bevestig eerst je e-mailadres',409);
  if(path==='/update'){const routes=validateRoutes(b.routes);const r=await env.DB.prepare("UPDATE subscriptions SET config=?,revision=revision+1,updated=?,expires=?,seen='[]',lease=NULL,lease_until=0 WHERE id=? AND revision=?").bind(JSON.stringify(routes),now(),now()+365*DAY,s.id,b.revision).run();assert(r.meta.changes===1,'Abonnement is gewijzigd; laad opnieuw',409);return json({ok:true})}
  throw new HttpError(404,'Onbekende functie');
}
async function scan(env,path,b){
  if(path==='/scan/list'){
    await env.DB.prepare('DELETE FROM subscriptions WHERE expires<=?').bind(now()).run();
    await env.DB.prepare('DELETE FROM rate_limits WHERE expires<=?').bind(now()).run();
    const rows=await env.DB.prepare("SELECT id,config,revision,seen FROM subscriptions WHERE status='active' AND expires>? AND id>? ORDER BY id LIMIT 20").bind(now(),typeof b.after==='string'?b.after:'').all();
    return json({items:rows.results.map(r=>({id:r.id,routes:JSON.parse(r.config),revision:r.revision,seen:JSON.parse(r.seen)}))});
  }
  assert(path==='/scan/result','Onbekende functie',404);
  assert(typeof b.id==='string'&&Number.isInteger(b.revision)&&Array.isArray(b.hits)&&b.hits.length<=500,'Ongeldig scanresultaat');
  assert(b.hits.every(h=>h&&typeof h.key==='string'&&/^[a-f0-9]{64}$/.test(h.key)&&typeof h.text==='string'&&h.text.length<=800),'Ongeldig scanresultaat');
  const s=await env.DB.prepare("SELECT * FROM subscriptions WHERE id=? AND revision=? AND status='active' AND expires>?").bind(b.id,b.revision,now()).first();
  if(!s)return json({ok:true,skipped:true});
  const seen=new Set(JSON.parse(s.seen)),fresh=b.hits.filter(h=>!seen.has(h.key)),keys=[...new Set(b.hits.map(h=>h.key))];
  const lease=bytes(16),locked=await env.DB.prepare("UPDATE subscriptions SET lease=?,lease_until=? WHERE id=? AND revision=? AND status='active' AND lease_until<?").bind(lease,now()+120,s.id,s.revision,now()).run();
  if(!locked.meta.changes)return json({ok:true,skipped:true});
  try{
    if(fresh.length){
      // Management token is never retained in plaintext. Issue a replacement link only on explicit recovery;
      // ongoing emails instead point to the existing confirmation email or a recovery page.
      const content=fresh.slice(0,20).map(h=>h.text).join('\n\n');
      await mail(env,s.email,'Routewacht: '+fresh.length+' nieuwe of gewijzigde mogelijke stremming(en)',content+(fresh.length>20?'\n\nMeer meldingen: '+(fresh.length-20):'')+'\n\nControleer de officiële melding: https://melvin.ndw.nu/\nDit is een geografische indicatie, geen garantie over doorgang.\nBeheer of beëindig je abonnement met je oorspronkelijke bevestigingslink, of vraag een nieuwe beheerlink aan op '+SITE+'abonnement.html');
    }
    await env.DB.prepare('UPDATE subscriptions SET seen=?,lease=NULL,lease_until=0 WHERE id=? AND revision=? AND lease=?').bind(JSON.stringify(keys),s.id,s.revision,lease).run();
  }catch(e){await env.DB.prepare('UPDATE subscriptions SET lease=NULL,lease_until=0 WHERE id=? AND lease=?').bind(s.id,lease).run();throw e}
  return json({ok:true,sent:fresh.length>0});
}
async function recover(req,env,b){
  const ip=req.headers.get('CF-Connecting-IP')||'unknown';assert(await daily(env,'ip:'+await keyed(env,ip),8),'Te veel aanvragen',429);await captcha(env,b.captcha,ip);
  const email=typeof b.email==='string'?b.email.trim().toLowerCase():'';
  assert(email.length<=254&&/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email),'Ongeldig e-mailadres');
  assert(await daily(env,'email:'+await keyed(env,email),2),'Te veel aanvragen',429);assert(await daily(env,'signup',40),'Daglimiet bereikt',429);
  const rows=await env.DB.prepare("SELECT id,token_hash FROM subscriptions WHERE email=? AND status='active' AND expires>? LIMIT 3").bind(email,now()).all();
  if(rows.results.length){
    const changes=[];for(const s of rows.results){changes.push({id:s.id,old:s.token_hash,token:bytes(32)})}
    for(const c of changes)c.hash=await hash(c.token);
    // Rotate only after Brevo accepts the recovery message; concurrent recovery is rate limited.
    await mail(env,email,'Routewacht: nieuwe beheerlink',changes.map(c=>link(c.token)).join('\n\n')+'\n\nMet deze link kun je je abonnement beheren of verwijderen. Oude links vervallen.');
    await env.DB.batch(changes.map(c=>env.DB.prepare('UPDATE subscriptions SET token_hash=? WHERE id=? AND token_hash=?').bind(c.hash,c.id,c.old)));
  }
  return json({ok:true,message:'Als dit adres een actief abonnement heeft, ontvang je een beheerlink.'});
}
export default {async fetch(req,env){
  try{
    const path=new URL(req.url).pathname;
    if(req.method==='OPTIONS')return json({});
    if(path==='/health'&&req.method==='GET')return json({ok:!!(env.DB&&env.BREVO_API_KEY&&env.SENDER_EMAIL&&env.SCAN_KEY&&env.RATE_KEY&&env.TURNSTILE_SECRET)});
    assert(req.method==='POST','Methode niet toegestaan',405);
    assert(env.DB&&env.BREVO_API_KEY&&env.SENDER_EMAIL&&env.SCAN_KEY&&env.RATE_KEY&&env.TURNSTILE_SECRET,'Dienst nog niet geactiveerd',503);
    if(path.startsWith('/scan/')){
      assert(req.headers.get('Authorization')==='Bearer '+env.SCAN_KEY,'Niet geautoriseerd',401);return await scan(env,path,await body(req));
    }
    assert(req.headers.get('Origin')===ORIGIN,'Niet toegestane oorsprong',403);
    const b=await body(req);assert(b&&typeof b==='object'&&!Array.isArray(b),'Ongeldige aanvraag');
    return path==='/recover'?await recover(req,env,b):await publicAPI(req,env,path,b);
  }catch(e){return e instanceof HttpError?json({error:e.message},e.status):json({error:'Tijdelijke serverfout'},500)}
}};
export {validateRoutes};
