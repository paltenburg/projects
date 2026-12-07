const assert = require('node:assert/strict');
const { webcrypto } = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const html = fs.readFileSync(path.join(__dirname, '../filmpje/index.html'), 'utf8');
for (const [, js] of html.matchAll(/<script>([\s\S]*?)<\/script>/g)) new vm.Script(js);
assert.match(html, /id="syncPairDecisions"[^>]*><button[^>]*id="syncApprovePair"[^>]*>[^<]+<\/button><button[^>]*id="syncRejectPair"/);
const code = html.slice(html.indexOf('function mirrorB64('), html.indexOf('function mirrorRequest(')) +
  html.slice(html.indexOf('function mirrorCode('), html.indexOf('function mirrorInit('));
const records = new Map(), writes = [];
const profile = { ns: 'example-profile', key: 'dummy-private-key', secret: 'dummy-secret' };
let now = Date.now();
function device(){
  const nodes = {}, document = { body: { classList: { add(){}, remove(){} } } };
  function el(id){
    if (nodes[id]) return nodes[id];
    const attributes = new Map(), css = new Map();
    return nodes[id] = { id, hidden:id==='syncPairBox', textContent:'', disabled:false,
      style:{setProperty:(k,v)=>css.set(k,v),getPropertyValue:k=>css.get(k)},
      focus(){ document.activeElement=this; },
      setAttribute(k,v){ attributes.set(k,v); }, removeAttribute(k){ attributes.delete(k); },
      hasAttribute(k){ return attributes.has(k); } };
  }
  const context = vm.createContext({ window:{Promise,visualViewport:{width:320,height:240,offsetTop:10,offsetLeft:12}}, document, el, btoa, atob, mirrorPair:null,
    mirrorConfig:null, mirrorCrypto:webcrypto, setTimeout(){}, setInterval(){return 1;}, clearInterval(){},
    Date:{now:()=>now}, mirrorError:e=>e.message,
    mirrorStatus:msg=>el('syncStatus').textContent=msg,
    text:(n,value)=>{n.textContent=value;},
    mirrorRequest:async (method,key,data)=>{
      if(method==='POST'){ writes.push({key,data});records.set(key,data); }
      if(method==='DELETE') records.delete(key);
      if(method==='GET') return records.get(key)||null;
      return {};
    },
    mirrorCreateProfile:async()=>context.mirrorConfig=profile,
    mirrorAttach:async (data, guard)=>{assert(guard());context.mirrorConfig=data;}
  });
  vm.runInContext(code,context);
  return context;
}
async function request(host, phone){
  await host.mirrorShowCode();
  assert.equal(host.el('syncPairDecisions').hidden,true);
  assert.equal(host.el('syncCancelPair').hidden,false);
  assert.equal(host.el('siteSurface').hasAttribute('inert'),true);
  const c=host.el('syncCodeDisplay').textContent;
  assert.match(c,/^[A-Z]{6}$/);
  phone.mirrorEnterCode();
  assert.equal(phone.el('syncCodeInputBox').hidden,false);
  const frame=phone.el('syncPairViewport');
  assert.equal(frame.style.getPropertyValue('--pair-vv-width'),'320px');
  assert.equal(frame.style.getPropertyValue('--pair-vv-left'),'12px');
  phone.window.visualViewport.height=175;
  phone.mirrorPairFitViewport();
  assert.equal(frame.style.getPropertyValue('--pair-vv-height'),'175px');
  phone.el('syncCodeInput').value=c;
  await phone.mirrorSubmitCode();
  await host.mirrorPairPoll(host.mirrorPair);
  await phone.mirrorPairPoll(phone.mirrorPair);
  assert.equal(host.el('syncPairDecisions').hidden,false);
  assert.equal(host.el('syncCancelPair').hidden,true);
  assert.equal(host.el('syncCodeDisplay').textContent,'');
  assert.equal(phone.mirrorConfig,null);
  assert.equal(writes.filter(x=>x.data.envelope).length,0);
}
async function test(){
  const host=device(), phone=device();
  host.el('syncShowCode').focus();
  await host.mirrorShowCode();
  host.mirrorCancelPair();
  assert.equal(host.el('syncPairBox').hidden,true);
  assert.equal(host.el('siteSurface').hasAttribute('inert'),false);
  assert.equal(host.document.activeElement.id,'syncShowCode');
  await request(host,phone);
  host.mirrorCancelPair();
  await phone.mirrorPairPoll(phone.mirrorPair);
  assert.match(phone.el('syncPairStatus').textContent,/geweigerd/);
  assert.equal(phone.mirrorConfig,null);
  assert.equal(writes.filter(x=>x.data.envelope).length,0);
  await request(host,phone);
  now=host.mirrorPair.expires;
  await host.mirrorApprovePair();
  await host.mirrorPairPoll(host.mirrorPair);
  assert.match(host.el('syncPairStatus').textContent,/verlopen/);
  assert.equal(writes.filter(x=>x.data.envelope).length,0);
  await request(host,phone);
  const tab={key:'Tab',preventDefault(){},stopImmediatePropagation(){}};
  host.mirrorPairKeyboard(tab);
  assert.equal(host.document.activeElement.id,'syncApprovePair');
  host.mirrorPairKeyboard(tab);
  assert.equal(host.document.activeElement.id,'syncRejectPair');
  await host.mirrorApprovePair();
  assert.equal(host.el('syncPairBox').hidden,true);
  assert.equal(host.el('siteSurface').hasAttribute('inert'),false);
  assert.match(host.el('syncStatus').textContent,/goedgekeurd/);
  assert.equal(phone.mirrorConfig,null);
  await phone.mirrorPairPoll(phone.mirrorPair);
  assert.equal(phone.el('syncPairBox').hidden,true);
  assert.equal(phone.el('siteSurface').hasAttribute('inert'),false);
  assert.deepEqual(JSON.parse(JSON.stringify(phone.mirrorConfig)),profile);
  const replies=writes.filter(x=>x.data.envelope);
  assert.equal(replies.length,1);
  assert(!JSON.stringify(replies[0]).includes(profile.key));
  console.log('Pairing: modal, cancellation, rejection, expiry, encryption and approval-only profile transfer passed.');
}
test().catch(error=>{console.error(error);process.exitCode=1;});
