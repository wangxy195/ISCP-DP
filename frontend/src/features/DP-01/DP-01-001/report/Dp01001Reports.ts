import {defineComponent,h,onMounted,onUnmounted,ref,type VNodeChild} from 'vue'
import './Dp01001Reports.css'

type Version={id:number;version_code:string;snapshot_id:string;is_current:boolean;event_id?:string;
 generation:number;published_at:string;digest:string;actions:{actor:string;action:string;request_id:string;created_at:string}[]}
type Batch={id:string;filename:string;base_rev:number;metrics?:{duplicate:number}}
type Index={versions:Version[];batches:Batch[];publisher:boolean}
type Target={target:string;status:string;seq:number;attempts:number;ack_ref:string;seconds:number;last_error:string;
 sent_at:string;acked_at:string;anomaly:boolean}
type Delivery={acked:number;total:number;rows:Target[];log:{actor:string;observed_at:string;target:string;status:string}[]}
type Quality={metrics:{unique:number;total:number;duplicate:number;missing:number};coverage:number|null;stale:boolean;
 file_access:boolean;rows:{sku:string;code:string;rows:number[];start:string;end:string;advice:string;raw:string}[]}
type Flow={original:number;incoming:number;outgoing:number;current:number;net:number}
type Movement={flows?:Record<string,Flow>;original:number;current:number;moved:number;net:number;failures:number;
 rows:{sku:string;old_path:string[];new_path:string[];qty?:number;id:string;day:string;status:string}[]}
type Report=(Delivery|Quality|Movement)&{report_id:string}
const pages=['P05 版本追溯','P06 预检质量','P07 结构迁移','P08 签收监控']
const states:Record<string,string>={pending:'待发送',queued:'已排队',failed:'待重试',suspended:'挂起',acked:'已签收'}
const time=(v:string)=>v?new Date(v).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai'}):'—'
const table=(heads:string[],rows:VNodeChild[][])=>h('div',{class:'table'},h('table',[
 h('thead',h('tr',heads.map(s=>h('th',s)))),h('tbody',rows.map(r=>h('tr',r.map(x=>h('td',[x])))))
]))
const cards=(items:Record<string,string|number>)=>h('div',{class:'cards'},Object.entries(items).map(([k,v])=>h('div',[k,h('strong',v)])))
const val=(e:Event)=>(e.target as HTMLInputElement).value
export const Reports=defineComponent({
 emits:['inspect'],
 setup(_,ctx){
  const page=ref(0),user=ref('editor'),index=ref<Index>(),busy=ref(false),error=ref(''),data=ref<Report>()
  const version=ref(''),base=ref(''),candidate=ref(''),batch=ref(''),family=ref(''),sku=ref(''),code=ref('')
  const asAt=ref(''),failed=ref(false),paused=ref(false)
  const selected=()=>index.value?.versions.find(x=>String(x.id)===version.value)
  async function request(path:string,body?:unknown){
   const res=await fetch('/api/dp/v1/'+path+(path.includes('?')?'&':'?')+'scope_id=MBG-DEMO',{
    method:body?'POST':'GET',cache:'no-store',signal:AbortSignal.timeout(12000),
    headers:{'X-Demo-Actor':user.value,'Content-Type':'application/json'},body:JSON.stringify(body)})
   if(!res.ok)throw Error(res.status===404?'当前范围或时点没有记录':res.status===403?'操作未授权':'请求失败，请刷新核对状态')
   return res
  }
  async function load(){
   data.value=undefined
   if(page.value===1){
    if(batch.value)data.value=await (await request('reports/quality?'+new URLSearchParams({report_id:batch.value,sku:sku.value,code:code.value}))).json()
   }else if(page.value===2){
    if(base.value&&candidate.value)data.value=await (await request('reports/movement',{base_id:+base.value,candidate_id:+candidate.value,
     facts_ref:'D04',unit:'台',family:family.value,start:'2027-04-01',end:'2027-05-01'})).json()
   }else{
    const id=selected()?.event_id
    if(id)data.value=await (await request('reports/delivery?event_id='+id+(page.value===3&&asAt.value?'&as_at='+encodeURIComponent(asAt.value+':00+08:00'):''))).json()
   }
  }
  async function run(fn:()=>Promise<void>){
   if(busy.value)return
   busy.value=true;error.value=''
   try{await fn()}catch(e){error.value=String(e)}finally{busy.value=false}
  }
  async function init(){
   index.value=undefined;data.value=undefined
   const x:Index=await (await request('reports/history')).json()
   index.value=x
   const find=(v:string)=>String(x.versions.find(i=>i.version_code===v)?.id??'')
   base.value ||= find('V07');candidate.value ||= find('V08')
   if(!x.versions.some(v=>String(v.id)===version.value))version.value=String(x.versions[0]?.id??'')
   if(!x.batches.some(b=>b.id===batch.value))batch.value=(x.batches.find(b=>b.metrics?.duplicate===1)??x.batches[0])?.id??''
   await load()
  }
  async function download(){
   const x=await (await request('exports',{report_id:data.value?.report_id})).json()
   const blob=await (await request('exports/'+x.id+'/download')).blob()
   const a=document.createElement('a')
   a.href=URL.createObjectURL(blob);a.download=pages[page.value]+'.csv';a.click()
   setTimeout(()=>URL.revokeObjectURL(a.href),1000)
  }
  let timer=0
  onMounted(()=>{
   run(init)
   timer=window.setInterval(()=>{if(page.value===3&&!paused.value&&!asAt.value)run(load)},60000)
  })
  onUnmounted(()=>clearInterval(timer))
  const button=(title:string,go:()=>void,active?:boolean)=>h('button',{disabled:busy.value,onClick:go,'aria-pressed':active},title)
  function select(label:string,current:string,opts:string[][],change:(s:string)=>void){
   return h('label',[label,h('select',{'aria-label':label,value:current,disabled:busy.value,onChange:(e:Event)=>change(val(e))},
    opts.map(([value,title])=>h('option',{value},title)))])
  }
  function switchPage(i:number){
   page.value=i;failed.value=false;asAt.value='';run(load)
  }
  function send(r:Target,op:string){
   run(async()=>{await request('events/'+selected()?.event_id+'/'+r.target+'/'+op+'?seq='+r.seq,{});await load()})
  }
  function delivery(d:Delivery){
   const trace=page.value===0
   const failures=d.rows.filter(r=>['failed','suspended'].includes(r.status))
   return [
    cards({'签收目标':d.acked+' / '+d.total,'签收率':d.total?(100*d.acked/d.total).toFixed(0)+'%':'不适用','异常目标':failures.length}),
    !trace?button(failed.value?'查看全部':'仅看异常 '+failures.length,()=>failed.value=!failed.value):null,
    table(['目标','状态','尝试','末次发送','首次签收','耗时 / 秒','末次异常','操作'],(failed.value?failures:d.rows).map(r=>[
     r.target,r.anomaly?'时序异常':states[r.status],r.attempts,time(r.sent_at),time(r.acked_at),r.seconds,r.last_error||'—',
     !trace?button('查看追溯',()=>switchPage(0)):!index.value?.publisher||r.status==='acked'?'—':
     failures.includes(r)?button('重投 '+r.target,()=>send(r,'retry')):h('div',[
      button('模拟签收 '+r.target,()=>send(r,'simulate-ack')),button('模拟超时 '+r.target,()=>send(r,'simulate-timeout'))])
    ])),
    ...d.rows.filter(r=>r.ack_ref).map(r=>h('p',r.target+' 回执　'+r.ack_ref)),
    trace?h('details',[h('summary','投递记录 · '+d.log.length),...d.log.map(l=>h('p',[time(l.observed_at),l.actor,l.target,states[l.status]].join('　')))]):null
   ]
  }
  function quality(q:Quality){
   const m=q.metrics
   return [
    h('p',(q.stale?'历史预检 · 已失效':'固定预检')+'　'+(sku.value||'全范围')+'汇总，业务码仅筛选问题'),
    cards({'唯一 SKU 日':m.unique+' / '+m.total,'覆盖率':q.coverage==null?'无样本':q.coverage.toFixed(2)+'%','重复日':m.duplicate,'缺失日':m.missing}),
    ...q.rows.map(r=>h('details',[h('summary',[r.sku,r.code,r.start,r.end?'至 '+r.end+'（不含）':'',r.rows.length?'第 '+r.rows.join('、')+' 行':''].join('　')),
     h('p',r.advice),r.raw?h('pre',r.raw):null,q.file_access&&r.rows.length?button('定位 P03 原始行',()=>{
      sessionStorage.setItem('dp.issue',JSON.stringify({id:batch.value,row:r.rows[0],code:r.code}));ctx.emit('inspect')
     }):null]))
   ]
  }
  function movement(m:Movement){
   return [
    m.failures?h('p','解析失败 '+m.failures+' 行，完整总量不可用'):!m.rows.length?h('p','无样本'):!m.flows?h('p','仅显示结构差异'):
     cards({'原量 / 台':m.original,'新量 / 台':m.current,'跨系列迁移':m.moved,'净变化':m.net}),
    m.flows?table(['系列','原量','转入','转出','新量','净变化'],Object.entries(m.flows).map(([k,v])=>[
     button(k,()=>{family.value=k;run(load)}),v.original,v.incoming,v.outgoing,v.current,v.net])):null,
    ...m.rows.map(r=>h('details',[h('summary',[r.sku,r.old_path?.join(' / '),'→',r.new_path?.join(' / '),r.status].join('　')),
     h('p',[r.id,r.day,r.qty==null?'':r.qty+' 台'].join('　'))]))
   ]
  }
  function body(x:Index){
   const opts=x.versions.map(v=>[String(v.id),v.version_code+' · '+v.snapshot_id+(v.is_current?' · 当前':'')])
   const v=selected(),d=data.value
   if(page.value===1)return [
    select('批次',batch.value,x.batches.map(b=>[b.id,b.filename+' · r'+b.base_rev+' · '+b.id.slice(0,8)]),s=>{batch.value=s;run(load)}),
    select('SKU',sku.value,[['','全部'],['K01','K01'],['K02','K02']],s=>{sku.value=s;run(load)}),
    select('业务码',code.value,[['','全部'],['E103','E103'],['E104','E104'],['E101','E101']],s=>{code.value=s;run(load)}),
    ...(d?quality(d as Quality):[h('p','暂无预检结果')])]
   if(page.value===2)return [
    select('基版',base.value,opts,s=>{if(candidate.value===s)candidate.value=base.value;base.value=s;run(load)}),
    select('对照版',candidate.value,opts.filter(o=>o[0]!==base.value),s=>{candidate.value=s;run(load)}),
    button('全部系列',()=>{family.value='';run(load)}),
    h('p','D04　·　2027 年 4 月　·　台　·　'+(family.value||'全范围')),...(d?movement(d as Movement):[])]
   return [
    select('版本',version.value,opts,s=>{version.value=s;failed.value=false;run(load)}),
    page.value===3?h('label',['上海时点',h('input',{type:'datetime-local',value:asAt.value,disabled:busy.value,
     onChange:(e:Event)=>{asAt.value=val(e);run(load)}})]):null,
    page.value===3?(asAt.value?button('返回实时',()=>{asAt.value='';run(load)}):button(paused.value?'恢复刷新':'暂停刷新',()=>paused.value=!paused.value)):null,
    v?.event_id?h('p','第 '+v.generation+' 代　·　'+time(v.published_at)+'　·　事件 '+v.event_id):h('p','历史基版，无投递事件'),
    page.value===0&&v?.actions.length?h('details',[h('summary','操作链 · '+v.actions.length),h('p','摘要 '+v.digest),
     ...v.actions.map(a=>h('p',[time(a.created_at),a.actor,a.action,a.request_id].join('　')))]):null,
    ...(d?delivery(d as Delivery):[])]
  }
  return ()=>h('section',{class:'reports'},[
   h('header','DP-01-001　/　MBG-DEMO　/　模拟投递 · 上海时间'),
   h('h1','追溯与报表'),
   select('演示身份',user.value,[['editor','计划管理员'],['reviewer','复核人'],['publisher','发布岗'],['auditor','审计岗']],s=>{user.value=s;run(init)}),
   button('刷新',()=>run(init)),
   h('nav',pages.map((p,i)=>button(p,()=>switchPage(i),i===page.value))),
   h('p',{role:'status'},busy.value?'加载中…':error.value),
   ...(index.value?body(index.value):[]),
   data.value&&(page.value!==1||(data.value as Quality).file_access)?button('导出 CSV',()=>run(download)):null
  ])
 }
})
