import {defineComponent,h,onMounted,onUnmounted,ref} from 'vue'
import './Dp01001Mapping.css'
type Path={path_id:string;sku:string;mtm:string;valid_from:string;valid_to:string}
type Edge={from_sku:string;to_sku:string;valid_from:string;valid_to:string;approval_ref:string}
type Draft={code:string;source_ref:string;id:number;state:string;rev:number;paths:Path[];substitutions:Edge[];
 catalog:{parents:Record<string,{family:string;model_code:string}>;skus:Record<string,string[]>}}
type Plan={preview_token:string;after:Path[];unchanged?:boolean}
const interval=(p:Path)=>p.valid_from+' → '+p.valid_to
const text=(e:Event)=>(e.target as HTMLInputElement).value
const blank=():Edge=>({from_sku:'K01',to_sku:'K03',valid_from:'2027-01-01',valid_to:'2027-07-01',approval_ref:''})
export const Mapping=defineComponent({
 setup(_, {expose}){
  const draft=ref<Draft>(),current=ref<Draft>(),plan=ref<Plan>()
  const path=ref('P1'),target=ref('TB'),day=ref('2027-04-01'),reason=ref('')
  const busy=ref(false),dirty=ref(false),mode=ref('path'),notice=ref(''),failed=ref(false)
  const links=ref<Edge[]>([]),form=ref(blank()),editing=ref(-1),pending=ref(false)
  let key=crypto.randomUUID()
  const leave=()=>!busy.value&&(!dirty.value||confirm('放弃尚未保存的修改？'))
  expose({leave})
  function guard(e:BeforeUnloadEvent){if(dirty.value||busy.value){e.preventDefault();e.returnValue=true}}
  onMounted(()=>{window.addEventListener('beforeunload',guard);load()})
  onUnmounted(()=>window.removeEventListener('beforeunload',guard))
  function change(){
   dirty.value=true;plan.value=undefined;key=crypto.randomUUID();notice.value=''
  }
  function resetEdge(){form.value=blank();editing.value=-1;pending.value=false}
  function adopt(d:Draft){
   draft.value=d;current.value=undefined;plan.value=undefined;links.value=d.substitutions.map(e=>({...e}))
   resetEdge();dirty.value=false;reason.value='';key=crypto.randomUUID()
   if(!d.paths.some(p=>p.path_id===path.value))path.value=d.paths[0].path_id
  }
  async function read(){
   const r=await fetch('/api/dp/v1/mapping-draft?scope_id=MBG-DEMO',{cache:'no-store',signal:AbortSignal.timeout(6000)})
   if(!r.ok)throw Error('草稿不可用或没有编辑权限')
   return await r.json() as Draft
  }
  async function load(){
   busy.value=true
   try{adopt(await read());failed.value=false;notice.value=''}
   catch{failed.value=true;notice.value='未能加载演示草稿，请确认编辑权限并重试'}
   finally{busy.value=false}
  }
  async function submit(op:string){
   const d=draft.value!
   if(busy.value||current.value)return
   busy.value=true;failed.value=false;notice.value=''
   const preview=op==='paths/preview'
   const body=op==='substitutions'?{substitutions:links.value}:{
     path_id:path.value,target_mtm:target.value,effective_date:day.value,reason:reason.value,
     ...(preview?{}:{preview_token:plan.value?.preview_token})}
   try{
    const r=await fetch('/api/dp/v1/versions/'+d.id+'/'+op+'?scope_id=MBG-DEMO',{
     method:op==='substitutions'?'PUT':'POST',signal:AbortSignal.timeout(8000),
     headers:{'Content-Type':'application/json','Idempotency-Key':key,'If-Match':String(d.rev)},body:JSON.stringify(body)})
    const data=await r.json()
    if(!r.ok){
     const e=data.detail
     if(e.current)current.value=e.current
     plan.value=undefined;failed.value=true
     const messages:Record<string,string>={E101:'来源或父级失效',E102:'日期超出原段或区间为空，请检查起止日',
      E106:e.kind==='duplicate'?'有效期重复':'同日循环',E107:'修订冲突，已保留输入，请比较最新草稿',
      E109:'请求键冲突',E110:'预览已失效，请重新预览'}
     notice.value=[e.code,messages[e.code]||'未能保存，请检查权限及输入',e.mtm,e.sku,e.day,e.chain?.join(' → '),e.start,e.end?'至 '+e.end+'（不含）':''].filter(Boolean).join(' · ')
    }else if(preview){
     plan.value=data.unchanged?undefined:data
     notice.value=data.unchanged?'父级无变化，未创建修订':'请核对拆段结果，预览 5 分钟内有效'
    }else{
     adopt(await read());notice.value=data.unchanged?'内容未变化':'已保存至修订 '+data.rev
    }
   }catch{failed.value=true;notice.value='连接异常，输入已保留。可原样重试或重新加载确认。'}
   finally{busy.value=false}
  }
  function rebase(c:Draft){
   // Never merge substitutions or apply a stale preview to the changed path.
   const previous=draft.value?.paths.find(x=>x.path_id===path.value)
   if(!previous)return
   const match=c.paths.find(x=>x.sku===previous.sku&&x.valid_from<=day.value&&day.value<x.valid_to)
   if(!match){notice.value='最新草稿缺少该日有效段，请重新选择';return}
   const savedReason=reason.value
   adopt(c);path.value=match.path_id;reason.value=savedReason
   change();failed.value=false;notice.value='已定位最新路径，请核对原输入并重新预览'
  }
  function tab(v:string){if(v!==mode.value&&leave()){mode.value=v;adopt(draft.value!);notice.value=''}}
  const button=(label:string,click:()=>void,disabled=false)=>h('button',{type:'button',disabled:disabled||busy.value,onClick:click},label)
  const field=(name:string,control:ReturnType<typeof h>)=>h('label',[name,control])
  const input=(name:string,v:string,fn:(s:string)=>void,type='text')=>field(name,h('input',{type,value:v,maxlength:128,onInput:(e:Event)=>{change();fn(text(e))}}))
  const select=(name:string,v:string,opts:string[],fn:(s:string)=>void)=>field(name,h('select',{value:v,onChange:(e:Event)=>{change();fn(text(e))}},opts.map(x=>h('option',{value:x},x))))
  function pathPanel(d:Draft){
   const p=d.paths.find(x=>x.path_id===path.value)!
   const parents=d.catalog.parents
   const chain=(mtm:string)=>[parents[mtm]?.family,parents[mtm]?.model_code,mtm].join(' › ')
   return [
    h('h2','选择原路径'),
    h('div',{class:'segments'},d.paths.map(x=>h('button',{'aria-pressed':x.path_id===path.value,onClick:()=>{
     if(x.path_id!==path.value&&leave()){
      path.value=x.path_id;day.value=x.valid_from;reason.value='';plan.value=undefined;dirty.value=false;notice.value='';key=crypto.randomUUID()
     }
    }},[h('strong',x.sku+' · '+chain(x.mtm)),h('small',interval(x))]))),
    h('div',{class:'controls'},[select('目标 MTM',target.value,Object.keys(parents),s=>target.value=s),
     input('改挂日',day.value,s=>day.value=s,'date'),input('变更原因',reason.value,s=>reason.value=s)]),
    h('p','目标父链　'+chain(target.value)+' › '+p.sku),
    ...(plan.value?.after||[]).map(x=>h('p',{class:'slice'},interval(x)+'　'+chain(x.mtm))),
    button('预览改挂',()=>submit('paths/preview'),!reason.value.trim()||!day.value),
    button('保存改挂',()=>submit('paths/split'),!plan.value)
   ]
  }
  function edgePanel(d:Draft){
   const f=form.value,skus=Object.keys(d.catalog.skus)
   function edit<K extends keyof Edge>(k:K,v:string){f[k]=v;pending.value=true}
   return [
    h('h2','有向替代关系'),
    h('p','仅维护候选关系，不转移预测量。先将变更加入列表，再保存整组。'),
    ...links.value.map((e,i)=>h('div',{class:'edge'},[
      h('span',e.from_sku+' → '+e.to_sku+'　'+e.valid_from+' 至 '+e.valid_to+'　'+e.approval_ref),
      button('编辑',()=>{editing.value=i;form.value={...e};pending.value=true;dirty.value=true},pending.value),
      button('移除',()=>{change();links.value.splice(i,1)},pending.value)
    ])),
    h('div',{class:'controls'},[
     select('原 SKU',f.from_sku,skus,s=>edit('from_sku',s)),select('替代 SKU',f.to_sku,skus,s=>edit('to_sku',s)),
     input('起日',f.valid_from,s=>edit('valid_from',s),'date'),input('止日',f.valid_to,s=>edit('valid_to',s),'date'),
     input('审批依据',f.approval_ref,s=>edit('approval_ref',s))
    ]),
    button(editing.value<0?'加入列表':'更新列表',()=>{
     change();links.value[editing.value<0?links.value.length:editing.value]={...f};resetEdge()
    },!f.approval_ref.trim()||!f.valid_from||!f.valid_to||f.from_sku===f.to_sku),
    pending.value?button('取消录入',resetEdge):null,
    button('保存替代关系',()=>submit('substitutions'),pending.value||!dirty.value)
   ]
  }
  return ()=>{
   const d=draft.value,c=current.value
   return h('section',{class:'mapping'},[
    h('header','DP-01-001　/　MBG-DEMO　/　本地演示'),
    h('h1','路径与替代'),
    d?h('p',{class:'meta'},d.code+' · '+d.source_ref+' · 修订 '+d.rev+'　｜　所有区间含起日、不含止日'):null,
    d?h('nav',['path','links'].map((v,i)=>h('button',{'aria-pressed':mode.value===v,disabled:busy.value,onClick:()=>tab(v)},i?'替代关系':'路径改挂'))):null,
    d?h('fieldset',{disabled:busy.value||!!c||d.state!=='draft'},mode.value==='path'?pathPanel(d):edgePanel(d)):null,
    h('p',{role:'status',class:failed.value?'problem':'notice'},busy.value?'处理中…':notice.value),
    c?h('div',[h('strong','最新修订 '+c.rev),...c.paths.map(x=>h('p',x.sku+' · '+x.mtm+' · '+interval(x))),
      ...c.substitutions.map(x=>h('p',x.from_sku+' → '+x.to_sku+' · '+x.valid_from+' 至 '+x.valid_to+' · '+x.approval_ref)),
      mode.value==='path'&&c.state==='draft'?button('保留输入并重新比对',()=>rebase(c)):null,
      button('加载最新修订',()=>{if(leave())load()})]):null,
    !d?button('重试',load):null
   ])
  }
 }
})
