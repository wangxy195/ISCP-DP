// Run against a disposable local Chrome profile with the isolated test database.
import {spawn} from 'node:child_process'
import {mkdtemp,readFile,writeFile} from 'node:fs/promises'
import {setTimeout as sleep} from 'node:timers/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import assert from 'node:assert/strict'
const dir=await mkdtemp(join(tmpdir(),'dp-template-'))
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
  if(!process.env.DP_TEMPLATE_EVIDENCE)return
  const image=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:true})
  await writeFile(join(process.env.DP_TEMPLATE_EVIDENCE,name+'.png'),Buffer.from(image.data,'base64'))
 }
 await send('Emulation.setDeviceMetricsOverride',{width:1360,height:900,deviceScaleFactor:1,mobile:false})
 await send('Page.navigate',{url:(process.env.DP_TEST_CLUSTER?'http://127.0.0.1:15174':'http://127.0.0.1:15173')+'/#templates'})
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

 `)
 for(const [value,result] of [['明确禁用','明确禁用'],['清空继承','清空继承'],['未配置','2周']]){
  await js("fill('品类覆盖','"+value+"')")
  assert(!await js("document.querySelector('.proof')"))
  await click('预览生效窗')
  await wait("has('生效窗 "+result+"')&&has('冻结截面 WIN-01')&&has('R03 · S01')")
  await shot(value==='未配置'?'P02':value==='明确禁用'?'disabled':'clear')
 }
 await wait("has('覆写来源 BU')")
 await js("set('模板','PCG')")
 await click('预览生效窗')
 await wait("has('PCG 专属规则须经 MBG 确认')")
 const upload=async rows=>{
  const csv=['source_ref,business_date,k01,k02,k03,x01,x02,x03',...rows].join('\n')
  await js(`(()=>{const transfer=new DataTransfer()
   transfer.items.add(new File([${JSON.stringify(csv)}],'templates.csv'))
   const file=document.querySelector('input[type=file]')
   file.files=transfer.files
   file.dispatchEvent(new Event('change'))})()`)
  await wait("has('待保存 "+rows.length+" 行')&&!btn('刷新').disabled")
 }
 await upload(['S01,2027-04-01,MBG,PCG,WINDOW,4周,2周,未配置',
               'S02,2027-04-01,MBG,PCG,RULE-1,4周,2周,明确禁用',
               'S03,2027-04-01,MBG,PCG,RULE-2,4周,2周,清空继承'])
 await click('保存候选')
 await click('开始核验')
 await click('提交复核')
 await user('reviewer')
 await click('认领复核')
 await click('明确禁用')
 await wait("has('覆写来源 品类')&&has('生效窗 明确禁用')")
 await click('清空继承')
 await wait("has('覆写来源 品类')&&has('生效窗 清空继承')")
 await click('2周')
 await wait("has('R03 · S01')&&btn('确认生效').disabled")
 await js(`document.querySelector('[aria-label="MBG 确认"]').click()`)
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

 await click('2周')
 await wait("has('冻结截面 WIN-01')")
 await click('P07 配置差异')
 await wait("has('覆写冲突数 0')")
 await click('2周')
 await wait("has('覆写来源 BU')")
 await shot('P07')
 await js(`var real=window.fetch,release;window.fetch=async (u,opt)=>{
    const res=await real(u,opt)
    if(!String(u).includes('reports/02')||new URL(u,location.href).searchParams.get('rule_item')!=='WINDOW')return res
    return new Promise(ok=>release=()=>ok(res))
 };set('筛选规则项','WINDOW')`)
 await wait("typeof release==='function'")
 await js("set('筛选规则项','OTHER')")
 await wait("has('无样本')")
 await js('release()')
 await sleep(250)
 assert(await js("has('无样本')&&!btn('2周')"))
 await user('auditor')
 await wait("has('无模板指标')")
 assert(!await js("has('S01')||has('2027-04-01')||has('覆写冲突数')"))
 await js("window.fetch=real")
 await user('editor')
 await click('P02 输入参数')

 await upload(['M1,2027-04-01,MBG,STANDARD,WINDOW,4周,2周,空',
               'M2,2027-04-01,MBG,STANDARD,WINDOW,4周,3周,空',
               'M3,2027-04-01,MBG,STANDARD,RULE-1,4周,2周,空'])
 await click('派生新候选')
 await click('开始核验')
 await wait("has('异常 2')")
 await click('P07 配置差异')
 await wait("has('覆写冲突数 1')")
 await click('仅看覆写冲突')
 await click('未核实')
 await wait("has('BU层有效期重叠')&&has('冻结截面 WIN-01')&&has('R04')&&has('关联行')&&!has('M3')")
 await shot('drill')
 console.log('PASS DP-01-013 Chrome AC04 AC18 AC19 AC32 AC33 AC35 IT01 IT03 IT04 inheritance, MBG, stale filter, restricted view and conflicts')
 ws.close()
}finally{chrome.kill()}
