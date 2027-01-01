import {review, type Action} from '../../app/api'
import {createApp,defineComponent,h,onMounted,ref} from 'vue'

type Row={id:string;rev:number;state:string;editor:string}
const actors=['editor','reviewer','publisher','auditor']
const labels=['计划管理员','独立复核人','发布岗','审计岗']
const actions:Record<string,string>={submit:'提交演示任务',approve:'批准',publish:'发布到模拟目标'}
const states:Record<string,string>={submitted:'待复核',approved:'已批准',published:'已发布'}

export const Reviews=defineComponent({
 setup(){
  const actor=ref(actors.includes(location.hash.replace(/^#\/?/,''))?location.hash.replace(/^#\/?/,''):'editor')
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
     actor.value=actors[i];location.hash='/'+actors[i];load()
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
