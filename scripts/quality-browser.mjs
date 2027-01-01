// Run against a disposable local Chrome profile with the isolated test database.
import {spawn} from 'node:child_process'
import {mkdtemp,readFile,writeFile} from 'node:fs/promises'
import {setTimeout as sleep} from 'node:timers/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import assert from 'node:assert/strict'
const dir=await mkdtemp(join(tmpdir(),'dp-quality-'))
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
  if(!process.env.DP_QUALITY_EVIDENCE)return
  const image=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:true})
  await writeFile(join(process.env.DP_QUALITY_EVIDENCE,name+'.png'),Buffer.from(image.data,'base64'))
 }
 await send('Emulation.setDeviceMetricsOverride',{width:1360,height:900,deviceScaleFactor:1,mobile:false})
 await send('Page.navigate',{url:(process.env.DP_TEST_CLUSTER?'http://127.0.0.1:15174':'http://127.0.0.1:15173')+'/#quality'})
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
 const upload=async rows=>{
  const csv=['source_ref,business_date,k01,k02,k03,x01,x02,x03',...rows].join('\n')
  await js(`(()=>{const transfer=new DataTransfer()
   transfer.items.add(new File([${JSON.stringify(csv)}],'quality.csv'))
   const file=document.querySelector('input[type=file]')
   file.files=transfer.files
   file.dispatchEvent(new Event('change'))})()`)
  await wait("has('待保存 "+rows.length+" 行')&&!btn('刷新').disabled")
 }


 await click('预览覆盖率')
 await wait("has('覆盖率 98%')&&has('有效映射数 98')&&has('K99、K100')&&has('MDM-DEMO')")
 await shot('P02')
 await upload(['S01,2027-04-01,V08,PLAN,APR,100,98,2','S02,2027-04-01,V08,MULTI,APR,2,1,0'])
 assert(!await js("document.querySelector('.proof')"))
 await click('保存候选')
 await click('开始核验')
 await wait("has('合格 2')&&has('阻断发布')")
 await click('50%')
 await wait("has('M2 → A、B')&&has('未结工单')")
 await shot('P03')
 await click('提交复核')
 await user('reviewer')
 await click('认领复核')
 await click('98%')
 await wait("has('覆盖率 98%')&&has('有效映射数 98')&&has('观察 1 次')&&has('主数据快照')")
 await shot('P04')
 await click('确认生效')
 await user('publisher')
 await click('签收 TASK-CACHE')
 await click('模拟失败 DP-09-002')
 await click('重试 DP-09-002')
 await js("document.querySelector('.sales details').open=true")
 await wait("has('载荷摘要')&&has('重试 1 次')")
 await shot('P05')
 await click('P08 处置时效')
 await wait("has('完成率 50%')")
 await shot('P08')
 await click('待处理 1')
 await click('签收 DP-09-002')
 await user('editor')
 await click('P07 风险变化')
 await wait("has('缺失映射键数 2')&&has('MULTI')")
 await shot('P07')
 await click('仅看缺失映射')
 await click('98%')
 await wait("has('退交共享主数据责任方')&&has('K99、K100')&&!has('MULTI')")
 await shot('missing')
 await click('返回全部明细')
 await js(`var real=window.fetch,release;window.fetch=async (u,opt)=>{
    const res=await real(u,opt)
    if(!String(u).includes('reports/02')||new URL(u,location.href).searchParams.get('object_id')!=='PLAN')return res
    return new Promise(ok=>release=()=>ok(res))
 };set('筛选对象','PLAN')`)
 await wait("typeof release==='function'")
 await js("set('筛选对象','OTHER')")
 await wait("has('无样本')")
 await js('release()')
 await sleep(250)
 assert(await js("has('无样本')&&!btn('98%')"))
 await user('auditor')
 await wait("has('无主数据校验指标')")
 assert(!await js("has('MDM-DEMO')||has('2027-04-01')||has('缺失映射键数')"))
 await js("window.fetch=real")
 await shot('restricted')
 console.log('PASS DP-10-005 Chrome AC02 AC18 AC19 AC32 AC33 AC35 IT03 IT04 98%, missing and multiple mappings, blocked release, stale response and restricted view')
 ws.close()
}finally{chrome.kill()}
