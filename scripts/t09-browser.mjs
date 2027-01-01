// Run against a disposable local Chrome profile with the isolated test database.
import {spawn} from 'node:child_process'
import {mkdtemp,readFile,writeFile} from 'node:fs/promises'
import {setTimeout as sleep} from 'node:timers/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import assert from 'node:assert/strict'
const dir=await mkdtemp(join(tmpdir(),'dp-t09-'))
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
 async function capture(name){
  if(!process.env.DP_G1_EVIDENCE)return
  const shot=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:true})
  await writeFile(join(process.env.DP_G1_EVIDENCE,name+'.png'),Buffer.from(shot.data,'base64'))
 }
 await send('Emulation.setDeviceMetricsOverride',{width:1360,height:900,deviceScaleFactor:1,mobile:false})
 await send('Page.navigate',{url:(process.env.DP_TEST_CLUSTER?'http://127.0.0.1:15174':'http://127.0.0.1:15173')+'/#approval'})
 await wait("document.querySelector('.approval .version')")
 await js(`var btn=name=>[...document.querySelectorAll('button,.rail a')].find(b=>b.innerText===name),
 fill=(selector,val)=>{const el=document.querySelector(selector);el.value=val;el.dispatchEvent(new Event(el.tagName==='SELECT'?'change':'input'))}`)
 async function click(name){
  await wait("btn('"+name+"')&&!btn('"+name+"').disabled")
  await js("btn('"+name+"').click()")
  await wait("!document.querySelector('#review-person').disabled")
  assert(!await js("document.querySelector('.failure')?.innerText"),await js('document.body.innerText'))
 }
 async function user(name){
  await js("fill('#review-person','"+name+"')")
  await wait("!!document.querySelector('.version')&&!document.querySelector('#review-person').disabled")
 }
 async function submit(){
  await click('整版预检')
  await js("document.querySelector('input[type=checkbox]').click()")
  await click('提交审核')
  assert(await js("!btn('批准')&&!btn('认领任务')"))
 }
 await submit()
 await user('reviewer')
 await click('认领任务')
 await js("fill('#review-issue','K01');fill('#review-note','核对切换日')")
 await click('退回修改')
 await user('editor')
 assert(await js("document.body.innerText.includes('核对切换日')"))
 await js("fill('#review-note','已复核')")
 await click('重开草稿')
 assert(await js("btn('提交审核').disabled"))
 await submit()
 await user('reviewer2')
 await click('认领任务')
 await click('批准')
 await user('publisher')
 await click('发布版本')
 await click('确认发布')
 assert(await js("document.body.innerText.includes('第 2 代')&&document.body.innerText.includes('第 2 轮')"))
 await js("btn('产品查询').click()")
 await wait("document.querySelector('#version')?.options.length===3")
 assert(await js("document.querySelector('#version').selectedOptions[0].text.includes('V09')"))
 assert(await js("document.querySelector('#version').innerText.includes('V08')"))
 console.log('PASS T09 Chrome V09 two review rounds, independent approval, publish and T06 version switch')
 await js("btn('追溯与报表').click()")
 const has=t=>"document.body.innerText.includes('"+t+"')"
 const ready=async t=>wait(has(t)+"&&!document.querySelector('.reports select').disabled")
 const press=async t=>{await wait("btn('"+t+"')&&!btn('"+t+"').disabled");await js("btn('"+t+"').click()")}
 await ready('操作链')
 await js("document.querySelector('.reports details').open=true")
 await ready('publish')
 await capture('P05')
 await press('P07 结构迁移')
 await ready('150')
 await capture('P07')
 await press('FA')
 await ready('-120')
 await js("document.querySelector('.reports details').open=true")
 await ready('D04-01')
 await js("fill('[aria-label=演示身份]','auditor')")
 await ready('仅显示结构差异')
 assert(!await js(has('120 台')))
 await js("fill('[aria-label=演示身份]','publisher')")
 await ready('150')
 await press('P05 版本追溯')
 await ready('操作链')
 await js("fill('[aria-label=版本]',[...document.querySelector('[aria-label=版本]').options].find(o=>o.text.includes('V08')).value)")
 await ready('50%')
 assert(!await js("btn('重投 DP-05')"))
 await press('重投 SP')
 await ready('已排队')
 await press('模拟签收 SP')
 await ready('100%')
 assert(!await js("btn('重投 SP')"))
 await press('P08 签收监控')
 await ready('100%')
 await capture('P08-live')
 await js("fill('input[type=datetime-local]','2026-12-30T09:31');document.querySelector('input[type=datetime-local]').dispatchEvent(new Event('change'))")
 await ready('50%')
 await capture('P08-history')
 await press('返回实时')
 await ready('100%')
 await js("fill('[aria-label=演示身份]','editor')")
 await ready('100%')
 await press('P06 预检质量')
 await ready('99.72%')
 await js("document.querySelector('.reports details').open=true")
 await capture('P06')
 await press('定位 P03 原始行')
 await wait("document.querySelector('.imports details')?.innerText.includes('第 2、3 行')")
 console.log('PASS DP-01-001 T10 Chrome P05 V09 actions, P07 D04 and masking, E081 SP-only queue 50% to 100%, P08 09:31 50%, P06 to P03 lines 2+3')
 ws.close()
}finally{chrome.kill()}
