import {Sales,Channels,Customers,Demand,Handover,Calendar,Cycle,Freeze,Templates,Submission,Comparison,BusinessAudit,MasterQuality} from '../modules/sales'
import {Reports} from '../modules/reports'
import {Approval} from '../modules/approval'
import {Imports} from '../modules/imports'
import {review, type Action} from './api'
import {createApp,defineComponent,h,onMounted,ref} from 'vue'
import './style.css'
type Row={id:string;rev:number;state:string;editor:string}
const actors=['editor','reviewer','publisher','auditor']
const labels=['计划管理员','独立复核人','发布岗','审计岗']
const actions:Record<string,string>={submit:'提交演示任务',approve:'批准',publish:'发布到模拟目标'}
const states:Record<string,string>={submitted:'待复核',approved:'已批准',published:'已发布'}
import {Products} from '../modules/products'
const Reviews=defineComponent({
 setup(){
  const actor=ref(actors.includes(location.hash.slice(1))?location.hash.slice(1):'editor')
  const msg=ref('正在检查'),busy=ref(false),rows=ref<Row[]>([]),ready=ref(false)
  async function load(action:Action='list',row?:Row){
   busy.value=true
   ready.value=false
   rows.value=[]
   msg.value='正在加载'
   try{
    for(const op of (action==='list'?['list']:[action,'list']) as Action[]){
     const res=await review(actor.value,op,'MBG-DEMO',row)
     if(!res.ok){
      msg.value=({403:'无操作权限',404:'演示范围不可用',409:'版本已变化，请刷新'} as Record<number,string>)[res.status]||'演示服务暂不可用'
      return
     }
     if(op==='list') rows.value=(await res.json()).items
    }
    ready.value=true
    msg.value=rows.value.length?'已加载 '+rows.value.length+' 项，最多显示 50 项':'暂无任务'
   }catch{msg.value='连接失败，请刷新确认状态'}finally{busy.value=false}
  }
  onMounted(()=>load())
  const button=(title:string,op:Action,row?:Row)=>h('button',{disabled:busy.value,onClick:()=>load(op,row)},title)
  return ()=>h('main',[
   h('header','ISCP   /   DP      ·      本地模拟环境'),
   h('h1','配置中心'),
   h('section',[
    h('h2','MBG-DEMO · 审批工作台'),
    h('nav',labels.map((label,i)=>h('button',{'aria-pressed':actor.value===actors[i],disabled:busy.value,onClick:()=>{
     location.hash=actor.value=actors[i];load()
    }},label))),
    h('p',{role:'status'},msg.value),button('刷新','list'),
    ready.value&&actor.value==='editor'?button(actions.submit,'submit'):null,
    h('div',{class:'table'},[h('table',[
      h('thead',[h('tr',['任务','提交人','修订','状态','操作'].map(x=>h('th',x)))]),
      h('tbody',rows.value.map(r=>{
       const op=actor.value==='reviewer'&&r.state==='submitted'?'approve':actor.value==='publisher'&&r.state==='approved'?'publish':''
       return h('tr',{key:r.id},[h('td',{title:r.id},r.id.slice(0,8)),h('td',r.editor),h('td',r.rev),h('td',states[r.state]),h('td',op?button(actions[op],op,r):'只读')])
      }))
    ])])
   ])
  ])
 }
})
import {Mapping} from '../modules/mapping'
createApp({
 setup(){
  const tabs=['products','mapping','imports','approval','reports','sales','channels','customers','demand','handover','calendar','cycle','freeze','templates','submission','comparison','audit','quality','editor']
  const page=ref(tabs.includes(location.hash.slice(1))?location.hash.slice(1):'editor')
  const editor=ref<{leave:()=>boolean}>()
  function change(v:string){
   if(v===page.value||editor.value&&!editor.value.leave())return
   page.value=v
   location.hash=v
  }
  return ()=>h('div',[
   h('nav',{'aria-label':'模块切换',style:'text-align:center'},tabs.map((v,i)=>
    h('button',{'aria-pressed':page.value===v,onClick:()=>change(v)},['产品查询','路径与替代','文件预检','复核与发布','追溯与报表','区域与可售','渠道归属','客户层级','需求计量','岗位交接','BU 日历','周月节奏','版本冻结','BU 模板','提报层级','版本比较','业务审计','主数据校验','演示审批'][i]))),
   ['sales','channels','customers','demand','handover','calendar','cycle','freeze','templates','submission','comparison','audit','quality'].includes(page.value)?h('main',{style:'max-width:1160px;margin-top:24px'},[h(page.value==='sales'?Sales:page.value==='channels'?Channels:page.value==='quality'?MasterQuality:page.value==='audit'?BusinessAudit:page.value==='comparison'?Comparison:page.value==='submission'?Submission:page.value==='templates'?Templates:page.value==='freeze'?Freeze:page.value==='cycle'?Cycle:page.value==='calendar'?Calendar:page.value==='handover'?Handover:page.value==='demand'?Demand:Customers,{ref:editor})]):page.value==='reports'?h('main',{style:'max-width:1150px;margin-top:24px'},[h(Reports,{onInspect:()=>change('imports')})]):page.value==='products'?h('main',[h(Products)]):page.value==='mapping'?h('main',[h(Mapping,{ref:editor})]):page.value==='imports'?h('main',[h(Imports)]):page.value==='approval'?h('main',[h(Approval)]):h(Reviews)
  ])
 }
}).mount('#app')
