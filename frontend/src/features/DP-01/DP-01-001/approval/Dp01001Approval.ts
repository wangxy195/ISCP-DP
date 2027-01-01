import {defineComponent,h,ref,onMounted} from 'vue'
import './Dp01001Approval.css'
type Task={id:string;round_no:number;task_rev:number;status:string;owner_name:string|null;due_at:string;decision:string;issue:string;submitter:string}
type Proof={metrics:{unique:number;total:number};warnings:{code:string;skus:string[]}[];total:number;moved:number;
 facts:{id:string;sku:string;before:string;after:string;qty:number;day:string}[]}
type View={draft:{id:number;code:string;rev:number;state:string;base_id:number;base_code:string;source_ref:string};
 roles:string[];generation:number;candidates:string[];history:Task[];task:Task|null;
 report:{id:string;content_hash:string;evidence:Proof}|null;publication:{generation:number;event_id:string}|null}
const people:Record<string,string>={editor:'计划管理员',reviewer:'复核人 A',reviewer2:'复核人 B',publisher:'发布岗',auditor:'审计岗'}
const states:Record<string,string>={draft:'草稿',in_review:'复核中',approved:'待发布',returned:'已退回',published:'已发布',waiting:'待认领',claimed:'已认领',withdrawn:'已撤回'}
const errors:Record<string,string>={E107:'修订、任务或基版有变化，请刷新后核对',E108:'无权处理或不满足职责分离要求',
 E109:'相同请求键的内容已变化',E110:'来源已撤销，请核对来源快照',E114:'缺少独立复核人或工作日历',
 E104:'整版预检失败，请核对覆盖及来源',E112:'试算事实无法唯一解析',W201:'请确认同配置料号',REASON:'请填写原因和问题项'}
const value=(e:Event)=>(e.target as HTMLInputElement).value
const root='/api/dp/v1/'
const scope='MBG-DEMO'
export const Approval=defineComponent({
 setup(){
  const user=ref('editor'),view=ref<View>(),busy=ref(false),message=ref(''),failure=ref(false)
  const note=ref(''),issue=ref(''),ack=ref(false),recipient=ref(''),confirm=ref(false)
  let last='',key=crypto.randomUUID()
  function clear(){note.value=issue.value=recipient.value='';ack.value=confirm.value=false}
  async function load(){
   const r=await fetch(root+'mapping-review?scope_id='+scope,{cache:'no-store',headers:{'X-Demo-Actor':user.value},signal:AbortSignal.timeout(6000)})
   if(!r.ok)throw Error('无法加载送审版本，请核对权限和服务状态')
   view.value=await r.json()
  }
  async function refresh(actor:string){
   if(busy.value)return
   busy.value=true;view.value=undefined;user.value=actor;message.value='';clear()
   try{await load()}catch(e){message.value=String(e);failure.value=true}finally{busy.value=false}
  }
  onMounted(()=>refresh(user.value))
  async function act(op:string){
   const v=view.value
   if(!v||busy.value)return
   const {draft:d,report:r,task:t}=v
   let action=op
   if(['approve','return'].includes(op))action='review'
   if(['withdraw','reopen','revoke'].includes(op))action='transition'
   const url=['claim','transfer'].includes(op)?'tasks/'+t?.id+'/'+op+'?version_id='+d.id+'&':'versions/'+d.id+'/'+action+'?'
   const body=JSON.stringify({report_id:r?.id,content_hash:r?.content_hash,base_id:d.base_id,generation:v.generation,
     task_id:t?.id,task_rev:t?.task_rev,round_no:t?.round_no,decision:action!==op?op:undefined,
     acknowledge:ack.value,note:note.value,issue:issue.value,recipient:recipient.value})
   const fingerprint=[user.value,d.rev,url,body].join('|')
   if(fingerprint!==last){key=crypto.randomUUID();last=fingerprint}
   busy.value=true;failure.value=false;message.value=''
   try{
    const res=await fetch(root+url+'scope_id='+scope,{method:'POST',signal:AbortSignal.timeout(12000),
     headers:{'Content-Type':'application/json','X-Demo-Actor':user.value,'If-Match':String(d.rev),'Idempotency-Key':key},body})
    const data=await res.json()
    if(!res.ok){
     const code=data.detail?.code||data.detail
     failure.value=true;message.value=errors[code]?code+' · '+errors[code]:'操作未完成，请刷新核对任务状态'
     return
    }
    last='';clear();await load()
    message.value=op==='checks'?'整版预检通过，已固定试算证据':'操作成功 · '+data.request_id
   }catch{failure.value=true;message.value='未取得结果，请刷新核对状态。相同操作可原样重试。'}
   finally{busy.value=false}
  }
  const button=(label:string,op:string,disabled=false)=>h('button',{disabled:disabled||busy.value,onClick:()=>act(op)},label)
  function panel(v:View){
   const {draft:d,task:t,report:r}=v
   const editor=v.roles.includes('editor'),reviewer=v.candidates.includes(user.value)
   const owned=t?.owner_name===user.value
   const e=r?.evidence
   const warning=!!e?.warnings.length
   const other=v.candidates.filter(a=>a!==user.value)
   return [
    h('div',{class:'version'},[h('strong',d.code+' · 修订 '+d.rev),h('span',states[d.state])]),
    h('p','基版 '+d.base_code+'　/　来源 '+d.source_ref+'　/　当前代次 '+v.generation),
    t&&d.state!=='draft'?h('div',{class:'task'},[
     h('strong','第 '+t.round_no+' 轮　'+states[t.status]),
     h('p','提交人 '+people[t.submitter]+'　·　认领人 '+(people[t.owner_name||'']||'待认领')+'　·　复核期限 '+new Date(t.due_at).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai'})+' 上海时间'),
     t.issue?h('p','问题项　'+t.issue):null,t.decision?h('p','复核意见　'+t.decision):null
    ]):null,
    e?h('article',[
      h('h2','送审证据 · D04'),
      h('p','唯一覆盖 '+e.metrics.unique+' / '+e.metrics.total+' SKU 日'+(e.total==null?'　·　仅显示结构':'　·　总量 '+e.total+' 台　·　跨系列迁移 '+e.moved+' 台')),
      h('div',{class:'table'},h('table',[h('thead',h('tr',['事实','业务日','SKU','基版','候选版','数量'].map(s=>h('th',s)))),
       h('tbody',e.facts.map(f=>h('tr',[f.id,f.day,f.sku,f.before,f.after,f.qty??'—'].map(x=>h('td',String(x))))))])),
      ...e.warnings.map(w=>h('p',w.code+' · '+w.skus.join('、')+' 配置相同，独立保留')),
      h('small','内容摘要　'+r?.content_hash)
    ]):h('p','本修订尚未生成有效报告，请先执行整版预检。'),
    h('fieldset',{disabled:busy.value},[
     (editor&&['draft','returned','in_review'].includes(d.state))||(owned&&['in_review','approved'].includes(d.state))?
       h('label',['处理意见或原因',h('input',{id:'review-note',maxlength:500,value:note.value,onInput:(ev:Event)=>note.value=value(ev)})]):null,
     d.state==='draft'&&editor?h('div',[
       warning?h('label',[h('input',{type:'checkbox',checked:ack.value,onChange:(ev:Event)=>ack.value=(ev.target as HTMLInputElement).checked}),'确认同配置 SKU 分别保留']):null,
       button('整版预检','checks'),button('提交审核','submit',!r||warning&&!ack.value)]):null,
     d.state==='returned'&&editor?button('重开草稿','reopen',!note.value.trim()):null,
     d.state==='in_review'&&t?.submitter===user.value?button('撤回送审','withdraw',!note.value.trim()):null,
     t?.status==='waiting'&&reviewer?button('认领任务','claim'):null,
     t?.status==='claimed'&&owned&&reviewer?h('div',[
       h('label',['退回问题项',h('input',{id:'review-issue',maxlength:300,value:issue.value,onInput:(ev:Event)=>issue.value=value(ev)})]),
       button('退回修改','return',!note.value.trim()||!issue.value.trim()),button('批准','approve'),
       other.length?h('div',[h('select',{'aria-label':'转派给',value:recipient.value,onChange:(ev:Event)=>recipient.value=value(ev)},
          [h('option',{value:''},'选择转派人'),...other.map(a=>h('option',{value:a},people[a]))]),
          button('转派','transfer',!recipient.value||!note.value.trim())]):null
     ]):null,
     d.state==='approved'&&owned?button('撤销批准','revoke',!note.value.trim()):null,
     d.state==='approved'&&v.roles.includes('publisher')?(confirm.value?h('div',[
        h('p','确认将当前版本从 '+d.base_code+' 切换至 '+d.code+'？'),button('确认发布','publish'),
        h('button',{onClick:()=>confirm.value=false},'取消')]):h('button',{onClick:()=>confirm.value=true},'发布版本')):null
    ]),
    v.publication?h('p',{class:'task'},'已发布 · 第 '+v.publication.generation+' 代 · 事件 '+v.publication.event_id+' · 等待下游回执'):null,
    v.history.length?h('details',[h('summary','复核历史（'+v.history.length+'）'),...v.history.map(x=>h('p',
     ['第 '+x.round_no+' 轮',states[x.status],people[x.owner_name||''],x.issue,x.decision].filter(Boolean).join(' · ')))]):null
   ]
  }
  return ()=>h('section',{class:'approval'},[
   h('header','DP-01-001　/　P04　/　MBG-DEMO'),h('h1','复核与发布'),
   h('label',['本机模拟身份　',h('select',{id:'review-person',disabled:busy.value,value:user.value,onChange:(ev:Event)=>refresh(value(ev))},
    Object.entries(people).map(([a,name])=>h('option',{value:a},name)))]),
   h('button',{disabled:busy.value,onClick:()=>refresh(user.value)},'刷新'),
   ...(view.value?panel(view.value):[]),
   h('p',{role:'status',class:failure.value?'failure':''},busy.value?'处理中…':message.value)
  ])
 }
})
