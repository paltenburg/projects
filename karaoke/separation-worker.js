// Dedicated worker for local PCM WAV input. Native Web Audio decoding stays on the page.
class PCMBuffer {
 constructor({length,numberOfChannels=1,sampleRate=44100}) {
  this.length=length;this.numberOfChannels=numberOfChannels;this.sampleRate=sampleRate;this.duration=length/sampleRate;
  this.channels=Array.from({length:numberOfChannels},()=>new Float32Array(length));
 }
 getChannelData(i){if(!this.channels[i])throw Error('Ongeldig kanaal');return this.channels[i]}
 copyToChannel(a,i,offset=0){this.channels[i].set(a.subarray(0,this.length-offset),offset)}
 copyFromChannel(a,i,offset=0){a.set(this.channels[i].subarray(offset,offset+a.length))}
}
function decodeWav(bytes,rate){
 const d=new DataView(bytes),str=(p,n)=>String.fromCharCode(...new Uint8Array(bytes,p,n));
 if(d.byteLength<44||str(0,4)!=='RIFF'||str(8,4)!=='WAVE')throw Error('Worker verwacht PCM WAV.');
 let fmt,data;
 for(let p=12;p+8<=d.byteLength;){const id=str(p,4),n=d.getUint32(p+4,true),q=p+8;if(q+n>d.byteLength)throw Error('Onvolledige WAV.');if(id==='fmt '&&n>=16)fmt={format:d.getUint16(q,true),ch:d.getUint16(q+2,true),rate:d.getUint32(q+4,true),align:d.getUint16(q+12,true),bits:d.getUint16(q+14,true)};if(id==='data')data={q,n};p=q+n+(n%2)}
 if(!fmt||!data||!fmt.ch||!fmt.align||!fmt.rate||!((fmt.format===1&&fmt.bits===16)||(fmt.format===3&&fmt.bits===32)))throw Error('Niet-ondersteund PCM-formaat.');
 if(rate&&rate!==fmt.rate)throw Error('Worker kan deze samplerate niet verwerken: '+fmt.rate);
 const out=new PCMBuffer({length:Math.floor(data.n/fmt.align),numberOfChannels:fmt.ch,sampleRate:fmt.rate});
 for(let c=0;c<fmt.ch;c++){const a=out.getChannelData(c);for(let i=0;i<a.length;i++){const p=data.q+i*fmt.align+c*(fmt.bits/8);a[i]=fmt.bits===16?d.getInt16(p,true)/32768:d.getFloat32(p,true)}}
 return out
}
class PCMContext {
 constructor(a,b,c){this.sampleRate=typeof a==='object'?a.sampleRate||44100:c||44100}
 async decodeAudioData(bytes,ok,fail){try{const b=decodeWav(bytes,this.sampleRate);ok?.(b);return b}catch(e){fail?.(e);throw e}}
 createBuffer(ch,length,sampleRate){return new PCMBuffer({length,numberOfChannels:ch,sampleRate})}
 async close(){}
 async resume(){}
}
globalThis.AudioBuffer??=PCMBuffer;
globalThis.AudioContext??=PCMContext;
globalThis.OfflineAudioContext??=PCMContext;
globalThis.webkitAudioContext??=PCMContext;
let engine=null,working=false;
self.onmessage=async({data:m})=>{
 if(working){postMessage({id:m.id,error:'Worker is al bezig.'});return}
 working=true;
 let input,urls;
 try{
  if(m.action==='load'){
   const {createSeparator}=await import('https://esm.sh/web-audio-separation@0.3.1?deps=onnxruntime-web@1.29.0');
   engine=createSeparator(m.model,{mdx:{batchSize:1,executionProviders:m.wasm?['wasm']:['webgpu','wasm']}});
   await engine.loadModel();postMessage({id:m.id,ok:true})
  }else if(m.action==='separate'){
   if(!engine)throw Error('AI-model niet geladen.');
   input=URL.createObjectURL(new Blob([m.bytes],{type:'audio/wav'}));
   urls=await engine.separate(input);
   if(!Array.isArray(urls)||urls.length!==2)throw Error('Geen twee tracks ontvangen.');
   const blobs=await Promise.all(urls.map(async u=>{const r=await fetch(u);if(!r.ok)throw Error('Uitvoer onleesbaar');return r.blob()}));
   postMessage({id:m.id,blobs})
  }else throw Error('Onbekende workeropdracht.');
 }catch(e){postMessage({id:m.id,error:e?.message||String(e)})}
 finally{if(input)URL.revokeObjectURL(input);if(Array.isArray(urls))for(const u of urls)if(typeof u==='string'&&u.startsWith('blob:'))URL.revokeObjectURL(u);working=false}
};
