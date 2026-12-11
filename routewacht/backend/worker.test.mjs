import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import worker,{validateRoutes} from './worker.mjs';
function database(){
 const sql=new DatabaseSync(':memory:');sql.exec(readFileSync(new URL('./schema.sql',import.meta.url),'utf8'));
 function prepare(query){let args=[];const stmt=sql.prepare(query);return {bind(...v){args=v;return this},async first(){return stmt.get(...args)||null},async all(){return {results:stmt.all(...args)}},async run(){return {meta:{changes:Number(stmt.run(...args).changes)}}}}}
 return {prepare,async batch(q){return Promise.all(q.map(s=>s.run()))}};
}
const route={id:'a',name:'Test',line:[[5.5,53],[5.51,53.01]],days:[1,2],out:'07:00',back:'17:00',duration:60,horizon:30,radius:35,kind:'partial'};
const env=()=>({DB:database(),BREVO_API_KEY:'fake',SENDER_EMAIL:'test@example.com',SCAN_KEY:'test-scan',RATE_KEY:'test-key',TURNSTILE_SECRET:'fake'});
function call(e,path,body,admin=false,origin='https://paltenburg.github.io'){return worker.fetch(new Request('https://routewacht.example'+path,{method:'POST',headers:{'Content-Type':'application/json','Origin':origin,'CF-Connecting-IP':'192.0.2.1',...(admin?{Authorization:'Bearer test-scan'}:{})},body:JSON.stringify(body)}),e)}
test('validates route bounds and filters',()=>{assert.equal(validateRoutes([route]).length,1);assert.throws(()=>validateRoutes([{...route,line:[[200,53],[5,53]]}]));assert.throws(()=>validateRoutes([{...route,days:[9]}]));assert.throws(()=>validateRoutes([route,route]));});
test('signup, explicit confirmation, one alert, deduplication, deletion',async t=>{
 const e=env(),emails=[];
 t.mock.method(globalThis,'fetch',async (url,opts)=>{
   if(String(url).includes('siteverify'))return Response.json({success:true,hostname:'paltenburg.github.io',action:'routewacht-signup'});
   if(String(url).includes('brevo.com')){emails.push(JSON.parse(opts.body));return Response.json({messageId:'test'},{status:201})}
   throw Error('unexpected network request');
 });
 let r=await call(e,'/subscribe',{email:'test@example.com',consent:true,routes:[route],captcha:'fake'});assert.equal(r.status,200);assert.equal(emails.length,1);
 const token=emails[0].textContent.match(/#([a-f0-9]{64})/)[1];
 r=await call(e,'/scan/list',{},true);assert.deepEqual((await r.json()).items,[]);
 assert.equal((await call(e,'/confirm',{token})).status,200);
 r=await call(e,'/scan/list',{},true);const s=(await r.json()).items[0];assert.equal(s.routes[0].name,'Test');
 const body={id:s.id,revision:s.revision,hits:[{key:'a'.repeat(64),text:'Wegafsluiting test'}]};
 r=await call(e,'/scan/result',body,true);assert.equal(r.status,200);assert.equal(emails.length,2);assert.ok(emails[1].textContent.includes('#'+token));
 r=await call(e,'/scan/result',body,true);assert.equal(r.status,200);assert.equal(emails.length,2);
 r=await call(e,'/delete',{token});assert.equal(r.status,200);
 r=await call(e,'/manage',{token});assert.equal(r.status,404);
 r=await call(e,'/scan/list',{},true);assert.deepEqual((await r.json()).items,[]);
});
test('rejects unauthorized and cross-origin requests',async()=>{const e=env();assert.equal((await call(e,'/scan/list',{})).status,401);assert.equal((await call(e,'/subscribe',{},false,'https://evil.example')).status,403)});
