import {h,ref} from 'vue'

export const freezeDemo:Record<string,string>={
 source_ref:'S01',business_date:'2027-04-01',version_type:'工作版',bucket:'B03',role:'销售',
 ordinal:'2',frozen:'2',applicant:'销售',object_id:'',quantity:'',expires_at:''
}
type Limit={object_id:string;quantity:number;expires_at:string}
export type FreezeProof={
 version_type:string;bucket:string;role:string;first_open:string;freeze_band:string;ordinal:number;frozen:number;
 source_ref:string;result_value:string;reason:string;rule:string;raw:Record<string,string>;snapshot:string;
 segment:string;unit:string;batch:string;exception:Limit|null;actions:string[]
}
export function freezeInputs(line:Record<string,string>,update:(k:string,v:string)=>void,disabled:boolean){
 function field(label:string,key:string,type='text',size=10){
  return h('label',[label,h('input',{'aria-label':label,type,size,readonly:key==='source_ref',value:line[key],
   onInput:(e:Event)=>update(key,(e.target as HTMLInputElement).value)})])
 }
 function choose(label:string,k:string,options:string[]){
  return h('label',[label,h('select',{'aria-label':label,value:line[k],onChange:(e:Event)=>{
   const v=(e.target as HTMLSelectElement).value
   update(k,v)
   if(k==='role')update('applicant',v)
  }},options.map(x=>h('option',{value:x},x)))])
 }
 return h('fieldset',{disabled},[
  h('legend','版本状态与冻结窗口'),
  field('来源引用','source_ref'),field('业务日','business_date','date'),
  choose('版本类型','version_type',['工作版','已确认','发布版']),choose('角色','role',['销售','观察员']),
  h('div',[field('目标桶','bucket'),field('桶序','ordinal'),field('冻结桶数','frozen'),field('申请人','applicant')]),
  h('p','演示周期从 4 月 1 日起以 B02 为首开放桶，桶序从 1 开始。冻结区之后一个桶为半冻结，其余为自由桶。'),
  h('fieldset',[
   h('legend','半冻结申请（可选）'),
   field('提报单元','object_id'),field('数量上限','quantity'),field('到期时间','expires_at','text',26),
   h('p','三项同时填写并经独立复核后生效。演示单元 MBG-E，到期时间需带时区偏移且在来源有效期内。')
  ])
 ])
}
export function freezeProof(r:FreezeProof){
 return h('article',{class:'proof'},[
  h('header',r.rule+' · '+(r.source_ref||'缺失')+'　'+r.version_type+' / '+r.bucket+' / '+r.role+
    '　冻结层级 '+(r.freeze_band||'未核实')+'　编辑权 '+r.result_value),
  h('p',r.reason),
  r.segment?h('p','周期截面 '+r.snapshot+' · '+r.segment+'　首开放桶 '+r.first_open+'　桶序 '+r.raw.ordinal+'　冻结桶数 '+r.raw.frozen):null,
  r.unit?h('p','提报单元 '+r.unit+'　冻结批次 '+r.batch):null,
  r.exception?h('p','限定 '+r.exception.object_id+'　数量上限 '+r.exception.quantity+'　到期 '+r.exception.expires_at):null,
  h('details',[h('summary','来源原值'),h('pre',JSON.stringify(r.raw,null,2))])
 ])
}
type Forecast={version_id:string;source_ref:string;object_id:string;forecast_id:string|null;version_type:string;
 parent?:{version_type:string};quantity:number;revision:number;actions:string[]}
export function forecastPanel(request:(path:string,body?:unknown,rev?:number)=>Promise<Response>,run:(fn:()=>Promise<void>)=>void){
 const data=ref<Forecast>(),amount=ref('')
 let epoch=0
 function clear(){epoch++;data.value=undefined;amount.value=''}
 async function read(version_id:string,source_ref:string){
  clear()
  const current=epoch
  const state=await (await request('forecast?'+new URLSearchParams({version_id,source_ref}))).json()
  if(current===epoch){data.value=state;amount.value=String(state.quantity)}
 }
 function panel(disabled:boolean){
  const v=data.value
  if(!v)return null
  function write(action:string){
   const {version_id,source_ref,object_id,forecast_id,revision}=v!
   const current=epoch
   run(async()=>{
    await request('forecast',{version_id,source_ref,object_id,forecast_id,action,
      quantity:action==='edit'?Number(amount.value):null},revision+1)
    if(current===epoch)await read(version_id,source_ref)
   })
  }
  return h('fieldset',{disabled},[
   h('legend','预测单元 '+v.object_id+'　'+v.version_type+' · r'+v.revision+'　当前数量 '+v.quantity),
   v.parent?h('p','派生自'+v.parent.version_type+' · '+v.source_ref+'　新工作版 '+v.forecast_id):null,
   v.actions.includes('derive')?h('button',{onClick:()=>write('derive')},'派生工作版'):
    v.actions.length?h('div',[
     h('label',['预测数量',h('input',{'aria-label':'预测数量',value:amount.value,onInput:(e:Event)=>amount.value=(e.target as HTMLInputElement).value})]),
     h('button',{disabled:!/^\d{1,9}$/.test(amount.value),onClick:()=>write('edit')},'保存预测')
    ]):h('p','当前仅可查看')
  ])
 }
 return {read,panel,clear}
}
