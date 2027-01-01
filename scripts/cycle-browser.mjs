// Run against a disposable local Chrome profile with the isolated test database.
import {spawn} from 'node:child_process'
import {mkdtemp,readFile,writeFile} from 'node:fs/promises'
import {setTimeout as sleep} from 'node:timers/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import assert from 'node:assert/strict'
const dir=await mkdtemp(join(tmpdir(),'dp-cycle-'))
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
 async function shot(name){
  if(!process.env.DP_CYCLE_EVIDENCE)return
  const image=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:true})
  await writeFile(join(process.env.DP_CYCLE_EVIDENCE,name+'.png'),Buffer.from(image.data,'base64'))
 }
 await send('Emulation.setDeviceMetricsOverride',{width:1360,height:900,deviceScaleFactor:1,mobile:false})
 await send('Page.navigate',{url:(process.env.DP_TEST_CLUSTER?'http://127.0.0.1:15174':'http://127.0.0.1:15173')+'/#cycle'})
 await wait("document.body.innerText.includes('新建候选')")
 await js(`var btn=t=>Array.from(document.querySelectorAll('button')).find(x=>x.textContent===t),
 set=(name,v)=>{const el=document.querySelector('[aria-label="'+name+'"]');el.value=v;el.dispatchEvent(new Event(el.type==='date'?'input':'change'))},
 has=t=>document.body.innerText.includes(t)`)
 const click=async t=>{
  await wait("btn('"+t+"')&&!btn('"+t+"').disabled")
  await js("btn('"+t+"').click()")
  await wait("!btn('刷新').disabled")
  assert(!await js("document.querySelector('.sales [role=status]').textContent.includes('Error')"),await js('document.body.innerText'))
 }
 const user=async t=>{
  await js("set('演示身份','"+t+"')")
  await wait("!btn('刷新').disabled")
 }
 await click('新建候选')
 await js(`var fill=(name,v)=>{const el=document.querySelector('[aria-label="'+name+'"]');el.value=v;el.dispatchEvent(new Event('input'))}
 fill('申报截止','17日')`)
 await js("btn('预览缓冲天数').click()")
 await wait("has('顺延后申报须早于锁版')&&has('R04 · S01')&&btn('保存候选').disabled&&!btn('刷新').disabled")
 await shot('holiday')
 await js("fill('申报截止','16日')")
 assert(!await js("document.querySelector('.proof')"))
 await click('预览缓冲天数')
 await wait("has('缓冲天数 2')&&has('2027-04-16 10:00:00Z')&&has('适用段 APR+')")
 await shot('P02')
 await click('保存候选')
 await click('开始核验')
 await wait("!!btn('提交复核')")
 await click('提交复核')
 await user('reviewer')
 await click('认领复核')
 await click('2')
 await wait("has('R03 · S01')&&has('2027-04-16 10:00:00Z')&&has('财历截面 ROL-01')")
 await shot('P04')
 await click('确认生效')
 await user('publisher')
 await click('签收 TASK-CACHE')
 await click('模拟失败 DP-01-011')
 await click('重试 DP-01-011')
 await click('P08 配置生效')
 await wait("has('完成率 50%')")
 await shot('P08')
 await click('待处理 1')
 await click('签收 DP-01-011')
 await user('editor')
 await click('P01 查询明细')
 await click('2')
 await wait("!!btn('保存申报草稿')&&!btn('刷新').disabled")
 await js("fill('申报内容','销售申报演示')")
 await click('保存申报草稿')
 await click('刷新')
 await click('2')
 await wait("has('销售申报演示')")
 await shot('draft')
 await click('提交申报')
 await wait("has('准时提交')||has('晚到例外')")
 await shot('submitted')
 await click('P07 配置差异')
 await click('2')
 await wait("has('R03 · S01')&&has('2027-04-16 10:00:00Z')&&has('财历截面 ROL-01')")
 await shot('P07')
 await click('晚到例外队列')
 await wait("has('无样本')||has('晚到例外')")
 await click('返回全部明细')
 await wait("!!btn('2')")
 await js(`var real=window.fetch,release;window.fetch=async (u,opt)=>{
    const res=await real(u,opt)
    if(!String(u).includes('reports/02')||new URL(u,location.href).searchParams.get('stage')!=='销售申报')return res
    return new Promise(ok=>release=()=>ok(res))
 };set('筛选环节','销售申报')`)
 await wait("typeof release==='function'")
 await js("set('筛选环节','其他')")
 await wait("has('无样本')")
 await js('release()')
 await sleep(250)
 assert(await js("has('无样本')&&!btn('2')"))
 await user('auditor')
 await wait("has('无周期指标')")
 assert(!await js("has('S01')||has('2027-04-01')||has('逾期节点数')"))
 await js("window.fetch=real")
 await user('editor')
 await click('P02 输入参数')
 await js("fill('申报截止','2027-04-15T23:00:00-11:00')")
 await click('预览缓冲天数')
 await wait("has('缓冲天数 2')&&has('2027-04-16 10:00:00Z')")
 await shot('zone')
 console.log('PASS DP-01-007 Chrome AC04 AC18 AC19 AC32 AC33 AC35 IT01 IT03 IT04 rollover, stale filter, UTC, draft, declaration and drilldown')
 ws.close()
}finally{chrome.kill()}
