// Run against a disposable local Chrome profile with the isolated test database.
import {spawn} from 'node:child_process'
import {mkdtemp,readFile} from 'node:fs/promises'
import {setTimeout as sleep} from 'node:timers/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import assert from 'node:assert/strict'
const dir=await mkdtemp(join(tmpdir(),'dp-t06-'))
const chrome=spawn(process.argv[2],['--headless','--no-first-run','--disable-background-networking',
 '--user-data-dir='+dir,'--remote-debugging-port=0','about:blank'],{stdio:'ignore'})
try{
 let port
 for(let i=0;i<100&&!port;i++){
  await sleep(100)
  try{port=(await readFile(join(dir,'DevToolsActivePort'),'utf8')).split('\n')[0]}catch{}
 }
 const targets=await (await fetch('http://127.0.0.1:'+port+'/json/list')).json()
 const ws=new WebSocket(targets.find(t=>t.type==='page').webSocketDebuggerUrl)
 await new Promise((ok,fail)=>{ws.onopen=ok;ws.onerror=fail})
 let id=0
 function send(method,params){
  return new Promise((ok,fail)=>{
   const timer=setTimeout(()=>fail(Error(method+' timeout')),6000)
   ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id===id){clearTimeout(timer);ok(m.result)}}
   ws.send(JSON.stringify({id:++id,method,params}))
  })
 }
 async function js(expression){
  const data=await send('Runtime.evaluate',{expression,returnByValue:true})
  assert(!data.exceptionDetails,JSON.stringify(data.exceptionDetails))
  return data.result.value
 }
 async function wait(expr){
  for(let i=0;i<80;i++){if(await js(expr))return;await sleep(100)}
  throw Error(expr+' '+await js('document.body.innerText'))
 }
 await send('Page.navigate',{url:(process.env.DP_TEST_CLUSTER?'http://127.0.0.1:15174':'http://127.0.0.1:15173')+'/#products'})
 await wait("document.querySelector('#version')?.options.length===2")
 await js(`var click=t=>Array.from(document.querySelectorAll('button')).find(x=>x.textContent===t).click();
 var set=(id,v)=>{const el=document.querySelector(id);el.value=v;el.dispatchEvent(new Event(id==='input[type=search]'?'input':'change'))};
 set('input[type=search]','K01');click('2027-03-31')`)
 await wait("document.querySelector('.path')?.textContent.includes('FA')")
 await js("click('2027-04-01')")
 await wait("document.querySelector('.path')?.textContent.includes('FB')")
 await js("set('#version',document.querySelector('#version').options[1].value)")
 await wait("document.querySelector('.path')?.textContent.includes('FA')")
 console.log('PASS T06 Chrome K01 AC02 and V07 history')
 // Hold an actual response past a newer scope load, ignoring cancellation.
 await js(`var real=window.fetch,release;window.fetch=async (u,opt)=>{
   if(!String(u).includes('scope_id=MBG-DEMO'))return real(u,opt);
   const response=await real(u,{...opt,signal:undefined});
   return new Promise(ok=>release=()=>ok(response))
 };click('2027-03-31')`)
 await wait("typeof release==='function'")
 await js("set('#scope','Z-EMPTY')")
 await wait("document.body.innerText.includes('暂无当前发布版')")
 await js('release()')
 await sleep(400)
 assert(await js("!document.querySelector('.path')&&!document.body.innerText.includes('K01')&&document.body.innerText.includes('暂无当前发布版')"))
 console.log('PASS T06 Chrome AC40 delayed previous scope response')
 ws.close()
}finally{chrome.kill()}
