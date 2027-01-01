// Run against a disposable local Chrome profile with the isolated test database.
import {spawn} from 'node:child_process'
import {mkdtemp,readFile} from 'node:fs/promises'
import {setTimeout as sleep} from 'node:timers/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import assert from 'node:assert/strict'
const dir=await mkdtemp(join(tmpdir(),'dp-t08-'))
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
 await send('Page.navigate',{url:(process.env.DP_TEST_CLUSTER?'http://127.0.0.1:15174':'http://127.0.0.1:15173')+'/#imports'})
 await wait("document.body.innerText.includes('MAP-V1')")
 async function upload(name){
  const root=(await send('DOM.getDocument',{})).root
  const {nodeId}=await send('DOM.querySelector',{nodeId:root.nodeId,selector:'input[type=file]'})
  await send('DOM.setFileInputFiles',{nodeId,files:[join(process.argv[3],name)]})
  await wait("btn('上传并预检')&&!btn('上传并预检').disabled")
  await js("btn('上传并预检').click()")
 }
 await js("var btn=t=>[...document.querySelectorAll('button')].find(b=>b.textContent===t)")
 await upload('mapping_overlap.csv')
 await wait("document.querySelector('details')?.innerText.includes('第 2、3 行')")
 assert(await js("document.body.innerText.includes('99.72%')&&!btn('完整替换入版')"))
 await js('window.beforeReload=true')
 await send('Page.reload',{})
 await wait("!window.beforeReload && document.readyState==='complete'")
 await wait("document.querySelector('details')?.innerText.includes('E103')")
 await js("var btn=t=>[...document.querySelectorAll('button')].find(b=>b.textContent===t)")
 await upload('mapping_valid.csv')
 await wait("!!btn('完整替换入版')")
 assert(await js("document.body.innerText.includes('362 / 362')"))
 assert(await js("btn('完整替换入版').disabled&&document.body.innerText.includes('W201')"))
 await js("document.querySelector('input[type=checkbox]').click()")
 await js("btn('完整替换入版').click()")
 await js("btn('确认整批入版').click()")
 await wait("document.body.innerText.includes('已写入 3 行')")
 console.log('PASS T08 Chrome CSV upload, 99.72% overlap, reload, 362 unique days, double confirmation and receipt')
 ws.close()
}finally{chrome.kill()}
