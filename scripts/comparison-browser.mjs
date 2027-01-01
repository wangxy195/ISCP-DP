// Run against a disposable local Chrome profile with the isolated test database.
import {spawn} from 'node:child_process'
import {mkdtemp,readFile,writeFile} from 'node:fs/promises'
import {setTimeout as sleep} from 'node:timers/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import assert from 'node:assert/strict'
const dir=await mkdtemp(join(tmpdir(),'dp-comparison-'))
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
  if(!process.env.DP_COMPARISON_EVIDENCE)return
  const image=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:true})
  await writeFile(join(process.env.DP_COMPARISON_EVIDENCE,name+'.png'),Buffer.from(image.data,'base64'))
 }
 await send('Emulation.setDeviceMetricsOverride',{width:1360,height:900,deviceScaleFactor:1,mobile:false})
 await send('Page.navigate',{url:(process.env.DP_TEST_CLUSTER?'http://127.0.0.1:15174':'http://127.0.0.1:15173')+'/#comparison'})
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
   transfer.items.add(new File([${JSON.stringify(csv)}],'comparison.csv'))
   const file=document.querySelector('input[type=file]')
   file.files=transfer.files
   file.dispatchEvent(new Event('change'))})()`)
  await wait("has('待保存 "+rows.length+" 行')&&!btn('刷新').disabled")
 }


 await js(`var fill=(name,v)=>{const el=document.querySelector('[aria-label="'+name+'"]');el.value=v;el.dispatchEvent(new Event('input'))}`)
 await click('预览版本差')
 await wait("has('父版编号 V01')&&has('版本差 20')&&has('冻结截面 WIN-01')&&has('F-100')&&!has('F-LATE')")
 await shot('P02')
 await js("fill('派生量','0')")
 assert(!await js("document.querySelector('.proof')"))
 await click('预览版本差')
 await wait("has('版本差 -100')")
 await shot('zero')
 await js("set('比较方式','删除')")
 await click('预览版本差')
 await wait("has('R04 · S01')&&has('派生版移除此叶键')&&has('版本差 —')")
 await shot('delete')
 await js("fill('叶键','K02')")
 await js("fill('派生量','0')")
 await click('预览版本差')
 await wait("has('基版无该叶键')&&has('派生量 0')&&has('版本差 —')")
 await shot('add')
 await js("set('基版截面','BASE-02')")
 await click('原样复制基版')
 await wait("has('COPY-K03')")
 await click('P02 输入参数')
 await js("fill('派生量','120')")
 await click('预览版本差')
 await wait("has('父版编号 V02')&&has('版本差 20')")
 await click('保存候选')
 await click('开始核验')
 await wait("has('合格 3')&&has('COPY-K03')")
 await click('提交复核')
 await user('reviewer')
 await click('认领复核')
 await click('20')
 await wait("has('父版编号 V02')&&has('版本差 20')&&has('主数据快照')")
 await shot('P04')
 await click('确认生效')
 await user('publisher')
 await click('签收 TASK-CACHE')
 await click('模拟失败 DP-07-001')
 await click('重试 DP-07-001')
 await js("document.querySelector('.sales details').open=true")
 await wait("has('载荷摘要')&&has('重试 1 次')")
 await shot('P05')
 await click('P08 执行跟踪')
 await wait("has('完成率 50%')")
 await shot('P08')
 await click('待处理 1')
 await click('签收 DP-07-001')
 await user('editor')
 await click('P07 版本差异')
 await wait("has('继承行数 3')")
 await click('仅看继承行')
 await click('20')
 await wait("has('事实引用 F-101')&&has('父版编号 V02')")
 await shot('P07')
 await click('返回全部明细')
 await js(`var real=window.fetch,release;window.fetch=async (u,opt)=>{
    const res=await real(u,opt)
    if(!String(u).includes('reports/02')||new URL(u,location.href).searchParams.get('leaf_key')!=='K01')return res
    return new Promise(ok=>release=()=>ok(res))
 };set('筛选叶键','K01')`)
 await wait("typeof release==='function'")
 await js("set('筛选叶键','OTHER')")
 await wait("has('无样本')")
 await js('release()')
 await sleep(250)
 assert(await js("has('无样本')&&!btn('20')"))
 await user('auditor')
 await wait("has('无版本指标')")
 assert(!await js("has('COPY-K01')||has('2027-04-01')||has('继承行数')"))
 await js("window.fetch=real")
 await user('editor')
 await click('P02 输入参数')



 await upload(['D1,2027-04-01,V02,EAST,K01,100,120,同一叶键',
               'D2,2027-04-01,V02,EAST,K02,0,,删除',
               'D3,2027-04-01,V02,EAST,K04,,0,新增'])
 await click('派生新候选')
 await click('开始核验')
 await wait("has('合格 4')&&has('COPY-K03')")
 await click('P07 版本差异')
 await wait("has('继承行数 2')&&has('不变')&&has('变化')&&has('新增')&&has('删除')")
 await click('删除')
 await wait("has('派生版移除此叶键')&&has('R04 · D2')")
 await shot('outer')
 await click('仅看继承行')
 await wait("!has('D2')&&!has('D3')&&has('D1')&&has('COPY-K03')")
 console.log('PASS DP-09-001 Chrome AC04 AC18 AC19 AC32 AC33 AC35 IT03 IT04 copy, edit, cutoff, full outer comparison, scoped history and delivery')
 ws.close()
}finally{chrome.kill()}
