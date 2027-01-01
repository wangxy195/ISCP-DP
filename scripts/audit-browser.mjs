// Run against a disposable local Chrome profile with the isolated test database.
import {spawn} from 'node:child_process'
import {mkdtemp,readFile,writeFile} from 'node:fs/promises'
import {setTimeout as sleep} from 'node:timers/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import assert from 'node:assert/strict'
const dir=await mkdtemp(join(tmpdir(),'dp-audit-'))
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
  if(!process.env.DP_AUDIT_EVIDENCE)return
  const image=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:true})
  await writeFile(join(process.env.DP_AUDIT_EVIDENCE,name+'.png'),Buffer.from(image.data,'base64'))
 }
 await send('Emulation.setDeviceMetricsOverride',{width:1360,height:900,deviceScaleFactor:1,mobile:false})
 await send('Page.navigate',{url:(process.env.DP_TEST_CLUSTER?'http://127.0.0.1:15174':'http://127.0.0.1:15173')+'/#audit'})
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
   transfer.items.add(new File([${JSON.stringify(csv)}],'audit.csv'))
   const file=document.querySelector('input[type=file]')
   file.files=transfer.files
   file.dispatchEvent(new Event('change'))})()`)
  await wait("has('待保存 "+rows.length+" 行')&&!btn('刷新').disabled")
 }


 await click('预览审计差量')
 await wait("has('审计动作 编辑')&&has('审计差量 30')&&has('操作者 OP-A')&&has('被代理人 OWNER-B')&&has('DIFF-9')")
 await shot('P02')
 await upload(['S01,2027-04-01,PLAN,R1,Q9,100,130,Q9','S10,2027-04-01,PLAN,R1,Q10,,130,Q10',
               'S11,2027-04-01,PLAN,R1,Q11,0,130,Q11'])
 assert(!await js("document.querySelector('.proof')"))
 await click('保存候选')
 await click('开始核验')
 await wait("has('合格 3')&&has('S10')")
 await shot('P03')
 await click('提交复核')
 await user('reviewer')
 await click('认领复核')
 await click('30')
 await wait("has('审计动作 编辑')&&has('审计差量 30')&&has('差异引用 DIFF-9')&&has('主数据快照')")
 await shot('P04')
 await click('确认生效')
 await user('publisher')
 await click('签收 TASK-CACHE')
 await click('模拟失败 DP-10-006')
 await click('重试 DP-10-006')
 await js("set('业务请求号','Q9')")
 await wait("has('失败尝试 1')&&has('DIFF-9')&&!has('DIFF-10')")
 await js("document.querySelector('.sales details').open=true")
 await wait("has('载荷摘要')&&has('重试 1 次')")
 await shot('P05')
 await click('P08 执行跟踪')
 await wait("has('完成率 50%')")
 await shot('P08')
 await click('待处理 1')
 await click('签收 DP-10-006')
 await user('editor')
 await click('P07 版本差异')
 await wait("has('缺少前值记录数 1')&&has('Q11')")
 await shot('P07')
 await click('仅看缺少前值')
 await click('未核实')
 await wait("has('来源未记录修改前值')&&has('DIFF-10')&&!has('Q11')")
 await shot('missing')
 await click('返回全部明细')
 await js(`var real=window.fetch,release;window.fetch=async (u,opt)=>{
    const res=await real(u,opt)
    if(!String(u).includes('reports/02')||new URL(u,location.href).searchParams.get('request_no')!=='Q9')return res
    return new Promise(ok=>release=()=>ok(res))
 };set('筛选请求号','Q9')`)
 await wait("typeof release==='function'")
 await js("set('筛选请求号','OTHER')")
 await wait("has('无样本')")
 await js('release()')
 await sleep(250)
 assert(await js("has('无样本')&&!btn('30')"))
 await user('auditor')
 await wait("has('无审计指标')")
 assert(!await js("has('DIFF-9')||has('2027-04-01')||has('缺少前值记录数')"))
 await js("window.fetch=real")
 await shot('restricted')
 console.log('PASS DP-09-005 Chrome AC02 AC18 AC19 AC32 AC33 AC35 IT03 IT04 identities, request timeline, separate attempts, missing before drilldown, stale response and restricted view')
 ws.close()
}finally{chrome.kill()}
