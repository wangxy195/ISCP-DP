// Run against a disposable local Chrome profile with the isolated test database.
import {spawn} from 'node:child_process'
import {mkdtemp,readFile,writeFile} from 'node:fs/promises'
import {setTimeout as sleep} from 'node:timers/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import assert from 'node:assert/strict'
const dir=await mkdtemp(join(tmpdir(),'dp-freeze-'))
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
  if(!process.env.DP_FREEZE_EVIDENCE)return
  const image=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:true})
  await writeFile(join(process.env.DP_FREEZE_EVIDENCE,name+'.png'),Buffer.from(image.data,'base64'))
 }
 await send('Emulation.setDeviceMetricsOverride',{width:1360,height:900,deviceScaleFactor:1,mobile:false})
 await send('Page.navigate',{url:(process.env.DP_TEST_CLUSTER?'http://127.0.0.1:15174':'http://127.0.0.1:15173')+'/#freeze'})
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
 fill('冻结桶数','1');fill('数量上限','5')`)
 await js("btn('预览编辑权').click()")
 await wait("has('例外对象必须')&&btn('保存候选').disabled&&!btn('刷新').disabled")
 await js("fill('提报单元','MBG-E');fill('到期时间',new Date(Date.now()+86400000).toISOString())")
 await click('预览编辑权')
 await wait("has('冻结层级 半冻结')&&has('编辑权 限额编辑')")
 await shot('limit')
 await js("fill('冻结桶数','2');fill('数量上限','');fill('提报单元','');fill('到期时间','')")
 assert(!await js("document.querySelector('.proof')"))
 await click('预览编辑权')
 await wait("has('冻结层级 冻结')&&has('编辑权 只读')&&has('首开放桶 B02')")
 await shot('P02')
 await click('保存候选')
 const review=async(label='只读')=>{
  await click('开始核验')
  await wait("!!btn('提交复核')")
  await click('提交复核')
  await user('reviewer')
  await click('认领复核')
  await click(label)
  await wait("has('周期截面 SOP-01')&&has('MBG-E / FB-04')")
 }
 await review()
 await wait("has('R03 · S01')&&has('冻结层级 冻结')")
 await shot('P04')
 await click('确认生效')
 await user('publisher')
 await click('签收 TASK-CACHE')
 await click('模拟失败 DP-05-004')
 await click('重试 DP-05-004')
 await click('P08 配置生效')
 await wait("has('完成率 50%')")
 await shot('P08')
 await click('待处理 1')
 await click('签收 DP-05-004')
 await user('editor')
 await click('P01 查询明细')
 await click('只读')
 await wait("has('当前仅可查看')&&!btn('保存预测')")
 await click('P07 配置差异')
 await wait("has('跨窗受限格数 1')")
 await click('仅看受限格')
 await click('只读')
 await wait("has('R03 · S01')&&has('目标桶位于冻结窗口内')&&has('周期截面 SOP-01')")
 await shot('P07')
 await click('返回全部明细')
 await js(`var real=window.fetch,release;window.fetch=async (u,opt)=>{
    const res=await real(u,opt)
    if(!String(u).includes('reports/02')||new URL(u,location.href).searchParams.get('bucket')!=='B03')return res
    return new Promise(ok=>release=()=>ok(res))
 };set('筛选目标桶','B03')`)
 await wait("typeof release==='function'")
 await js("set('筛选目标桶','B04')")
 await wait("has('无样本')")
 await js('release()')
 await sleep(250)
 assert(await js("has('无样本')&&!btn('只读')"))
 await user('auditor')
 await wait("has('无冻结指标')")
 assert(!await js("has('S01')||has('2027-04-01')||has('跨窗受限格数')"))
 await js("window.fetch=real")
 await user('editor')
 await click('P02 输入参数')
 await js("set('版本类型','发布版');fill('冻结桶数','0')")
 await click('预览编辑权')
 await wait("has('R04 · S01')&&has('冻结层级 自由')&&has('编辑权 只读')")
 await shot('published')
 await click('派生新候选')
 await review()
 await click('确认生效')
 await user('editor')
 await click('P01 查询明细')
 await click('只读')
 await wait("!!btn('派生工作版')&&!btn('保存预测')")
 await click('派生工作版')
 await wait("has('派生自发布版')&&!!btn('保存预测')")
 await js("fill('预测数量','12')")
 await click('保存预测')
 await wait("has('当前数量 12')")
 await shot('derived')
 await click('刷新')
 await click('只读')
 await wait("has('当前数量 12')&&has('派生自发布版')")
 await click('P02 输入参数')
 await js("set('版本类型','工作版');fill('冻结桶数','1');fill('提报单元','MBG-E');fill('数量上限','5');fill('到期时间',new Date(Date.now()+86400000).toISOString())")
 await click('预览编辑权')
 await click('派生新候选')
 await review('限额编辑')
 await wait("has('冻结层级 半冻结')&&has('数量上限 5')")
 await shot('review-limit')
 await click('确认生效')
 await user('editor')
 await click('P01 查询明细')
 await click('限额编辑')
 await wait("!!btn('保存预测')&&!btn('刷新').disabled")
 await js("fill('预测数量','6');btn('保存预测').click()")
 await wait("has('E109')&&!btn('刷新').disabled")
 await js("fill('预测数量','5')")
 await click('保存预测')
 await wait("has('当前数量 5')")
 console.log('PASS DP-01-008 Chrome AC04 AC18 AC19 AC32 AC33 AC35 IT01 IT03 IT04 frozen, limited, published, derived child, stale filter, restricted drilldown')
 ws.close()
}finally{chrome.kill()}
