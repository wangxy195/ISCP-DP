import {h} from 'vue'

export const lifecycleDemo:Record<string,string>={
 source_ref:'S01',business_date:'2027-04-01',product_code:'K01',region_code:'CN-E',lifecycle_node:'W01',
 launch_date:'2027-04-01',end_date:'2027-06-30',evaluation_date:'2027-05-10',approval_status:'APPROVED',
 replacement_product:'',change_seq:'1',event_type:'REVISION',reversal_ref:'',
 updated_at:'2027-04-01T10:00:00+08:00',received_at:'2027-04-01T10:05:00+08:00'
}
export const lifecycleHeader=Object.keys(lifecycleDemo).join(',')
export type LifecycleProof={
 source_ref:string;product_code:string;region_code:string;lifecycle_node:string;phase_code?:string
 launch_date:string;end_date:string;evaluation_date:string;approval_status:string;replacement_product?:string
 change_seq:string;product_version:string
 result_value:string;source_id:string;snapshot:string;cutoff:string;rule:string;reason:string;raw:Record<string,string>
 events?:Record<string,string>[]
}
export function lifecycleInputs(line:Record<string,string>,update:(k:string,v:string)=>void,disabled:boolean){
 const labels=['来源引用','业务日','产品','区域','生命周期节点','上市日','截止日','判定日','批准状态','替代产品','修订序号','事件类型','冲销引用','来源更新时间','接收时间']
 return h('fieldset',{disabled},[
  h('legend','PLM 区域波次 · 截止日含当日'),
  ...Object.keys(lifecycleDemo).map((k,i)=>{
   const label=labels[i]
   const choices=k==='approval_status'?['APPROVED','PENDING','REJECTED']:k==='event_type'?['REVISION','REVERSAL']:null
   const attrs={'aria-label':label,value:line[k],onInput:(e:Event)=>update(k,(e.target as HTMLInputElement).value)}
   return h('label',[label,choices?h('select',attrs,choices.map(x=>h('option',{value:x},x))):
    h('input',{...attrs,type:k.endsWith('_date')?'date':'text',readonly:k==='source_ref',size:k.endsWith('_at')?27:12})])
  }),
  h('details',[h('summary','修订与冲销 CSV 字段'),h('code',{style:'overflow-wrap:anywhere'},lifecycleHeader),
   h('p','取最新批准修订。冲销需引用原修订。八列示例默认已批准，接收时间与阶段判定日分开。')])
 ])
}
export function lifecycleProof(r:LifecycleProof){
 return h('article',{class:'proof'},[
  h('header',r.rule+' · '+r.source_ref+'　'+[r.product_code,r.region_code,r.lifecycle_node].join(' / ')),
  h('p','来源 '+r.source_id+'　产品版本 '+r.product_version+' / '+r.snapshot+'　修订 '+r.change_seq+'　截止 '+r.cutoff),
  h('p','生命周期 '+(r.phase_code||'—')+'　阶段 '+r.result_value+'　'+r.approval_status),
  h('p','上市 '+r.launch_date+'　截止 '+r.end_date+'（含）　判定 '+r.evaluation_date+'　替代产品 '+(r.replacement_product||'—')),
  r.reason?h('p',{class:'warning'},r.reason):null,
  h('details',[h('summary','来源修订与时间记录'),h('pre',JSON.stringify(r.events??[r.raw],null,2))])
 ])
}
