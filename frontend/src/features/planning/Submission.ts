import {h} from 'vue'

export const submissionDemo:Record<string,string>={
 source_ref:'S01',business_date:'2027-04-01',cycle_id:'2027-04',level_id:'MODEL',responsibility:'E1',
 plan_level:'SKU',submit_level:'机型',child_count:'3',submitter:'SALES-A',auditor:'LEAD-A',mode:'计量'
}
export type SubmissionProof={
 cycle_id:string;responsibility:string;level_id:string;submit_level:string;plan_level:string;child_count:string;
 source_ref:string;source_id:string;snapshot:string;segment:string;rule:string;reason:string;result_value:string;
 mode:string;submitter:string;auditor:string;configs?:string[];unit:string;customer:string;machine:string;
 merged_into?:string;escalate_to?:string;conflict?:number[];raw:Record<string,string>
}

export function submissionInputs(line:Record<string,string>,update:(key:string,x:string)=>void,disabled:boolean){
 const field=(label:string,k:string,type='text')=>h('label',[label,h('input',{type,size:12,'aria-label':label,
  readonly:k==='source_ref'||k==='plan_level',value:line[k]||'',onInput:(e:Event)=>update(k,(e.target as HTMLInputElement).value)})])
 const select=(label:string,k:string,options:string[])=>h('label',[label,h('select',{'aria-label':label,
  value:line[k]??submissionDemo[k],onChange:(e:Event)=>{
   const v=(e.target as HTMLSelectElement).value
   update(k,v)
   if(k==='submit_level')update('level_id',v==='客户'?'CUSTOMER':'MODEL')
  }},options.map(v=>h('option',{value:v},v||'空缺')))])
 return h('fieldset',{disabled},[
  h('legend','周期与责任范围'),field('来源引用','source_ref'),field('业务日','business_date','date'),
  field('周期','cycle_id','month'),field('责任范围','responsibility'),
  h('fieldset',[h('legend','任务粒度'),field('计划层','plan_level'),
   select('提报层级','submit_level',['机型','客户']),field('下属配置数','child_count'),
   select('计量方式','mode',['计量','只读汇总']),
   h('p','同客户、同机型、同周期只生成一个主报单元。父子层不能同时计量，只读汇总不生成待办。')]),
  h('fieldset',[h('legend','提报职责'),select('主报人','submitter',['SALES-A','SALES-B','']),
   select('审核人','auditor',['LEAD-A','SALES-A','']),
   h('p','角色空缺或同人兼岗时，可保存候选并执行核验，系统将升级至计划负责人 A，修正后才能提交。')])
 ])
}
export function submissionProof(r:SubmissionProof){
 return h('article',{class:'proof'},[
  h('header',r.rule+' · '+(r.source_ref||'缺失')+'　'+r.cycle_id+' / '+r.responsibility+
    '　提报层级 '+r.submit_level+'　任务数 '+r.result_value),
  h('p','责任截面 '+r.source_id+'　周期截面 '+r.snapshot+'　'+(r.segment||'')),
  r.unit?h('p','主报单元 '+r.unit+'　主报人 '+(r.submitter||'空缺')+'　审核人 '+(r.auditor||'空缺')):null,
  r.configs?h('p','分解引用 '+r.configs.join('、')):null,
  r.reason?h('p',{class:'warning'},r.reason+(r.conflict?'　关联行 '+r.conflict.join('、'):'')+
   (r.escalate_to?'　升级责任人 '+(r.escalate_to==='reviewer'?'计划负责人 A':r.escalate_to):'')):
   h('p',r.mode==='只读汇总'?'只读汇总，不生成待办':r.merged_into?'合并至 '+r.merged_into:'配置仅用于分解，不重复下发'),
  h('details',[h('summary','来源原值'),h('pre',JSON.stringify(r.raw,null,2))])
 ])
}
