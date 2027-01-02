import {spawn} from 'node:child_process'
import {mkdtemp,readFile,writeFile} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {setTimeout as sleep} from 'node:timers/promises'
import assert from 'node:assert/strict'
const dir=await mkdtemp(join(tmpdir(),'dp-largebidload-'))
const chrome=spawn(process.argv[2],['--headless','--no-first-run','--disable-background-networking','--user-data-dir='+dir,'--remote-debugging-port=0','about:blank'],{stdio:'ignore'})
try{
 let port
 for(let i=0;i<100&&!port;i++){await sleep(100);try{port=(await readFile(join(dir,'DevToolsActivePort'),'utf8')).split('\n')[0]}catch{}}
 const targets=await(await fetch('http://127.0.0.1:'+port+'/json/list')).json()
 const ws=new WebSocket(targets.find(t=>t.type==='page').webSocketDebuggerUrl)
 await new Promise((ok,fail)=>{ws.onopen=ok;ws.onerror=fail})
 let id=0
 function send(method,params){return new Promise((ok,fail)=>{const timer=setTimeout(()=>fail(Error(method+' timeout')),7000);ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id===id){clearTimeout(timer);ok(m.result)}};ws.send(JSON.stringify({id:++id,method,params}))})}
 async function js(expression){const r=await send('Runtime.evaluate',{expression,returnByValue:true});assert(!r.exceptionDetails,JSON.stringify(r.exceptionDetails));return r.result.value}
 async function wait(expr){for(let i=0;i<100;i++){if(await js(expr))return;await sleep(100)}throw Error(await js('document.body.innerText'))}
 async function shot(name){if(process.env.DP_LARGEBIDLOAD_EVIDENCE){const x=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:true});await writeFile(join(process.env.DP_LARGEBIDLOAD_EVIDENCE,name+'.png'),Buffer.from(x.data,'base64'))}}
 await send('Emulation.setDeviceMetricsOverride',{width:1360,height:900,deviceScaleFactor:1,mobile:false})
 await send('Page.navigate',{url:(process.env.DP_TEST_CLUSTER?'http://127.0.0.1:15174':'http://127.0.0.1:15173')+'/#/largebidload'})
 await wait("document.body.innerText.includes('新建候选')")
 await js("var btn=t=>Array.from(document.querySelectorAll('button')).find(x=>x.textContent===t),set=(n,v)=>{const e=Array.from(document.querySelectorAll('[aria-label]')).find(x=>x.getAttribute('aria-label')===n);e.value=v;e.dispatchEvent(new Event(e.type==='date'?'input':'change'))},has=t=>document.body.innerText.includes(t)")
 async function click(t){await wait("btn('"+t+"')&&!btn('"+t+"').disabled");await js("btn('"+t+"').click()");await sleep(400);assert(!await js("document.querySelector('.sales [role=status]').textContent.includes('Error')"),await js('document.body.innerText'))}
 async function actor(t){await js("set('演示身份','"+t+"')");await wait("!btn('刷新').disabled")}
 await click('新建候选')
 await click('预览指定厂装载')
 await wait("has('已含于大单，从普通分厂基数扣除')")
 await shot('P02')
 await click('保存候选')
 await click('开始核验')
 await wait("!!btn('提交复核')")
 await click('提交复核')
 await actor('reviewer')
 await click('P04 复核确认')
 await click('认领复核')
 await click('200')
 await wait("has('LARGEBID-DEMO-03')&&has('普通分厂基数')")
 await shot('P04')
 await click('确认生效')
 await actor('publisher')
 await click('P05 追溯交付')
 await click('签收 TASK-CACHE')
 await actor('editor')
 await click('P06 指定厂核验')
 await wait("has('指定保留 200')")
 await click('200')
 await wait("has('普通分厂基数')&&has('独立增量')")
 await shot('P07')
 await actor('auditor')
 await wait("has('当前身份无指定厂装载指标和明细权限')")
 assert(!await js("has('LARGEBID-DEMO-03')"))
 console.log('PASS DP-15-002 Chrome preview, review, receipt, reservation drill and restricted view')
 ws.close()
}finally{chrome.kill()}
