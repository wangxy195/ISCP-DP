// Run against a disposable local Chrome profile with the isolated test database.
import {spawn} from 'node:child_process'
import {mkdtemp,readFile} from 'node:fs/promises'
import {setTimeout as sleep} from 'node:timers/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import assert from 'node:assert/strict'
const dir=await mkdtemp(join(tmpdir(),'dp-t07-'))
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
 await send('Page.navigate',{url:(process.env.DP_TEST_CLUSTER?'http://127.0.0.1:15174':'http://127.0.0.1:15173')+'/#mapping'})
 await wait("document.querySelector('.mapping .meta')?.innerText.includes('修订 11')")
 await js(`var btn=t=>[...document.querySelectorAll('button')].find(n=>n.textContent===t),
 click=t=>btn(t).click(),set=(name,v)=>{
 const el=[...document.querySelectorAll('label')].find(l=>l.firstChild.textContent===name).lastChild;
 el.value=v;el.dispatchEvent(new Event(el.tagName==='SELECT'?'change':'input'))};
 set('变更原因','四月迁移')`)
 await js("click('预览改挂')")
 await wait("document.querySelectorAll('.slice').length===2")
 await js("set('变更原因','变更依据更新')")
 assert(await js("btn('保存改挂').disabled && !document.querySelector('.slice')"))
 await js("click('预览改挂')")
 await wait("!btn('保存改挂').disabled")
 // Another session updates K02 after the K01 preview.
 await js(`void (async()=>{
 const post=async(op,payload)=>fetch('/api/dp/v1/versions/'+d.id+'/paths/'+op+'?scope_id=MBG-DEMO',
 {method:'POST',headers:{'Content-Type':'application/json','If-Match':String(d.rev),'Idempotency-Key':'browser-test'},body:JSON.stringify(payload)})
 const d=await (await fetch('/api/dp/v1/mapping-draft?scope_id=MBG-DEMO')).json()
 const body={path_id:'P2',target_mtm:'TB',effective_date:'2027-01-01',reason:'other session'}
 const proof=await (await post('preview',body)).json()
 window.otherSaved=(await post('split',{...body,preview_token:proof.preview_token})).ok
 })()`)
 await wait("window.otherSaved===true")
 await js("click('保存改挂')")
 await wait("document.querySelector('.problem')?.innerText.includes('E107')")
 await js("click('保留输入并重新比对')")
 assert(await js("document.querySelector('input[type=text]').value==='变更依据更新'&&btn('保存改挂').disabled"))
 await js("click('预览改挂')")
 await wait("!btn('保存改挂').disabled")
 await js("click('保存改挂')")
 await wait("document.querySelector('.meta').innerText.includes('修订 13')&&document.querySelectorAll('.segments button').length===3")
 await js("click('替代关系')")
 await js("set('审批依据','TEST01')")
 await js("click('加入列表')")
 await js("click('保存替代关系')")
 await wait("document.querySelector('.meta').innerText.includes('修订 14')")
 await js("set('原 SKU','K03');set('替代 SKU','K01');set('审批依据','TEST02')")
 await js("click('加入列表')")
 await js("click('保存替代关系')")
 await wait("document.querySelector('.problem')?.innerText.includes('E106')")
 assert(await js("document.querySelectorAll('.edge').length===2 && document.querySelector('.problem').innerText.includes('K01 → K03 → K01')"))
 console.log('PASS T07 Chrome preview invalidation, AC29 conflict and re-preview, split save, separate links, E106 chain and preserved input')
 ws.close()
}finally{chrome.kill()}
