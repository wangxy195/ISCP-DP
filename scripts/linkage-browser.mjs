// Run against a disposable local Chrome profile with the isolated test database.
import {spawn} from 'node:child_process'
import {mkdtemp,readFile,writeFile} from 'node:fs/promises'
import {setTimeout as sleep} from 'node:timers/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import assert from 'node:assert/strict'
const dir=await mkdtemp(join(tmpdir(),'dp-linkage-'))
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
  if(!process.env.DP_LINKAGE_EVIDENCE)return
  const image=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:true})
  await writeFile(join(process.env.DP_LINKAGE_EVIDENCE,name+'.png'),Buffer.from(image.data,'base64'))
 }
 await send('Emulation.setDeviceMetricsOverride',{width:1360,height:900,deviceScaleFactor:1,mobile:false})
 await send('Page.navigate',{url:(process.env.DP_TEST_CLUSTER?'http://127.0.0.1:15174':'http://127.0.0.1:15173')+'/#linkage'})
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
 fill('POS量','-1')`)
 await js("btn('预览在途链差额').click()")
 await wait("has('阶段数量不得为负')&&btn('保存候选').disabled")
 await js("fill('POS量','35')")
 await click('预览在途链差额')
 await wait("has('在途链差额 25')&&has('关联份额 1')")
 await shot('P02')
 await js("fill('订单行','O02');fill('发运行','H02');fill('零售流水','P02')")
 await click('预览在途链差额')
 await wait("has('关联份额 0.6')&&has('未解释 POS 14')")
 await js("fill('订单行','O01');fill('发运行','H01');fill('零售流水','P01')")
 await click('预览在途链差额')
 await click('保存候选')
 await click('开始核验')
 await wait("!!btn('提交复核')")
 await click('提交复核')
 await user('reviewer')
 await click('认领复核')
 await click('25')
 await wait("has('R03 · S01')&&has('在途链差额 25')&&has('关联份额 1')")
 await shot('P04')
 await click('确认生效')
 await user('publisher')
 await click('签收 TASK-CACHE')
 const eventId=await js("document.body.innerText.match(/事件 ([a-f0-9-]{36})/)[1]")
 await click('模拟失败 DP-02-009')
 await click('重试 DP-02-009')
 assert(await js("has('事件 "+eventId+"')"))
 await click('P08 入账追踪')
 await wait("has('完成率 50%')")
 await shot('P08')
 await click('待处理 1')
 await click('签收 DP-02-009')
 await user('editor')
 await click('P07 信号差异')
 await click('25')
 await wait("has('R03 · S01')&&has('在途链差额 25')&&has('关联份额 1')")
 await shot('P07')
 await js(`var real=window.fetch,release;window.fetch=async (u,opt)=>{
    const res=await real(u,opt)
    if(!String(u).includes('reports/02')||!decodeURIComponent(String(u)).includes('order_line=O01'))return res
    return new Promise(ok=>release=()=>ok(res))
 };set('筛选订单行','O01')`)
 await wait("typeof release==='function'")
 await js("set('筛选订单行','OTHER')")
 await wait("has('无样本')")
 await js('release()')
 await sleep(250)
 assert(await js("has('无样本')&&!btn('25')"))
 await user('auditor')
 await wait("has('无交易关联')")
 assert(!await js("has('S01')||has('2027-04-01')||has('未关联流水数')"))
 await js("window.fetch=real")
 await user('editor')
 await click('P02 输入参数')
 await js(String.raw`const transfer=new DataTransfer()
 transfer.items.add(new File(['source_ref,business_date,k01,k02,k03,x01,x02,x03\nM1,2027-04-01,O02,H02,P02,100,60,35\nM2,2027-04-01,O01,H01,P01,100,60,35'], 'linkage.csv'))
 const file=document.querySelector('input[type=file]');file.files=transfer.files;file.dispatchEvent(new Event('change'))`)
 await wait("has('待保存 2 行')")
 await click('派生新候选')
 await click('开始核验')
 await wait("!!btn('提交复核')")
 await click('P07 信号差异')
 await wait("has('未关联流水数 1')")
 await click('仅看未关联')
 await click('15')
 await wait("has('未解释发运 24')&&has('未解释 POS 14')&&has('O02 / H02 / P02')&&!has('M2')")
 await shot('drill')
 console.log('PASS DP-02-007 Chrome preview, review, retry, delayed filters, restricted metrics and partial link drilldown')
 ws.close()
}finally{chrome.kill()}
