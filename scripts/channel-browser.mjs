// Run against a disposable local Chrome profile with the isolated test database.
import {spawn} from 'node:child_process'
import {mkdtemp,readFile,writeFile} from 'node:fs/promises'
import {setTimeout as sleep} from 'node:timers/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import assert from 'node:assert/strict'
const dir=await mkdtemp(join(tmpdir(),'dp-channel-'))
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
  if(!process.env.DP_CHANNEL_EVIDENCE)return
  const image=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:true})
  await writeFile(join(process.env.DP_CHANNEL_EVIDENCE,name+'.png'),Buffer.from(image.data,'base64'))
 }
 await send('Emulation.setDeviceMetricsOverride',{width:1360,height:900,deviceScaleFactor:1,mobile:false})
 await send('Page.navigate',{url:(process.env.DP_TEST_CLUSTER?'http://127.0.0.1:15174':'http://127.0.0.1:15173')+'/#channels'})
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
 await js("set('交易渠道','');set('门店','S02')")
 await js("btn('预览归属').click()")
 await wait("has('同级渠道多重命中')&&btn('保存候选').disabled")
 await shot('manual')
 await js("set('门店','S01')")
 assert(!await js("document.querySelector('.proof')"))
 await click('预览归属')
 await wait("has('DS / 分销')")
 await js("set('交易渠道','EC')")
 await click('预览归属')
 await wait("has('EC / 电商')")
 await shot('P02')
 await click('保存候选')
 await click('开始核验')
 await wait("!!btn('提交复核')")
 await click('提交复核')
 await user('reviewer')
 await click('认领复核')
 await click('电商')
 await wait("has('R03 · S01')")
 await shot('P04')
 await click('确认生效')
 await user('publisher')
 await click('签收 TASK-CACHE')
 await click('模拟失败 DP-13-001')
 await click('重试 DP-13-001')
 await click('P08 配置生效')
 await wait("has('完成率 50%')")
 await shot('P08')
 await click('待处理 1')
 await click('签收 DP-13-001')
 await user('editor')
 await click('P07 配置差异')
 await click('电商')
 await wait("has('R03 · S01')")
 await shot('P07')
 await js(`var real=window.fetch,release;window.fetch=async (u,opt)=>{
    const res=await real(u,opt)
    if(!String(u).includes('reports/02')||!String(u).includes('channel_id=EC'))return res
    return new Promise(ok=>release=()=>ok(res))
 };set('筛选渠道','EC')`)
 await wait("typeof release==='function'")
 await js("set('筛选渠道','DS')")
 await wait("has('无样本')")
 await js('release()')
 await sleep(250)
 assert(await js("has('无样本')&&!btn('电商')"))
 await user('auditor')
 await wait("has('无渠道指标')")
 assert(!await js("has('S01')||has('2027-04-01')||has('小票数')"))
 await user('editor')
 await click('P02 输入参数')
 await js(`set('交易类型','退货')`)
 await wait("!!document.querySelector('[aria-label=原交易版本]')")
 await js(`set('原交易版本',document.querySelector('[aria-label=原交易版本]').options[1].value)
 const fill=(name,v)=>{const el=document.querySelector('[aria-label="'+name+'"]');el.value=v;el.dispatchEvent(new Event('input'))}
 fill('原交易行','DEMO1');fill('交易行','RET-01');fill('业务日','2027-05-02')`)
 await click('预览归属')
 await wait("has('原交易 DEMO1')&&has('EC / 电商')")
 await shot('return')
 await click('派生新候选')
 await click('开始核验')
 await wait("!!btn('提交复核')")
 await click('提交复核')
 await user('reviewer')
 await click('认领复核')
 await click('电商')
 await wait("has('原交易 DEMO1')&&has('EC / 电商')")
 await shot('return-review')
 await click('确认生效')
 await user('editor')
 await click('P02 输入参数')
 await js(`const transfer=new DataTransfer()
 transfer.items.add(new File(['source_ref,business_date,k01,k02,k03,x01,x02,x03\\nT1,2027-04-01,L01,DEMO2,DEMO3,S02,线上,\\nT2,2027-04-01,L02,DEMO2,DEMO3,S01,线上,EC'], 'channels.csv'))
 const file=document.querySelector('input[type=file]');file.files=transfer.files;file.dispatchEvent(new Event('change'))`)
 await wait("has('待保存 2 行')")
 await click('派生新候选')
 await click('开始核验')
 await wait("has('异常 1')")
 await click('P07 配置差异')
 await js("set('筛选渠道','')")
 await wait("has('未归属小票数 1')")
 await click('仅看未归属')
 await click('未核实')
 await wait("has('同级渠道多重命中')&&has('交易行 L01')&&!has('L02')")
 await shot('drill')
 console.log('PASS DP-01-003 Chrome AC18 AC19 AC32 AC33 AC35 IT03 IT04 stale filter ignored, restricted metrics, R04, EC, approval, retry, return and ticket drilldown')
 ws.close()
}finally{chrome.kill()}
