import {h} from 'vue'

export const sourcingDemo:Record<string,string>={
 source_ref:'S01',business_date:'2027-04-01',source_code:'EXT01',product_code:'K01',candidate_plant:'A01',supply_period:'2027-W13',
 plant:'A01',source_hint:'70%',available_qty:'90',change_seq:'1',event_type:'REVISION',reversal_ref:'',
 updated_at:'2027-04-01T10:00:00+08:00',received_at:'2027-04-01T10:05:00+08:00'
}
export const sourcingHeader=Object.keys(sourcingDemo).join(',')
export type SourcingProof={
 source_ref:string;source_code:string;product_code:string;candidate_plant:string;supply_period:string
 plant:string;hint_display?:string;available_qty:string;change_seq:string;path_status:string;product_version:string
 valid_from?:string;valid_to?:string;previous_hint?:string
 result_value:string;source_id:string;snapshot:string;cutoff:string;rule:string;reason:string;raw:Record<string,string>
 events?:Record<string,string>[]
}
export function sourcingInputs(line:Record<string,string>,update:(k:string,v:string)=>void,disabled:boolean){
 const labels=['来源引用','业务日','来源编码','产品','候选厂','供源期间','工厂','供源建议','外部可供','修订序号','事件类型','冲销引用','来源更新时间','接收时间']
 return h('fieldset',{disabled},[
  h('legend','外部建议 · 可供量单位为件 · 资格及分配由 DP-16 确认'),
  ...Object.keys(sourcingDemo).map((k,i)=>{
   const label=labels[i]
   const choices=k==='event_type'?['REVISION','REVERSAL']:null
   const attrs={'aria-label':label,value:line[k],onInput:(e:Event)=>update(k,(e.target as HTMLInputElement).value)}
   return h('label',[label,choices?h('select',attrs,choices.map(x=>h('option',{value:x},x))):
    h('input',{...attrs,type:k==='business_date'?'date':'text',readonly:k==='source_ref',size:k.endsWith('_at')?27:12})])
  }),
  h('details',[h('summary','修订与冲销 CSV 字段'),h('code',{style:'overflow-wrap:anywhere'},sourcingHeader),
   h('p','建议比例可填 0.7 或 70%。REVISION 取同键最高序号。REVERSAL 引用当前修订，比例与可供量均填 0。')])
 ])
}
export function sourcingProof(r:SourcingProof){
 return h('article',{class:'proof'},[
  h('header',r.rule+' · '+r.source_ref+'　'+[r.source_code,r.product_code,r.candidate_plant,r.supply_period].join(' / ')),
  h('p','来源 '+r.source_id+'　产品版本 '+r.product_version+' / '+r.snapshot+'　修订 '+r.change_seq+'　截止 '+r.cutoff),
  h('p','工厂 '+r.plant+'　供源建议 '+(r.hint_display??'未核实')+'　外部可供 '+(r.available_qty??'—')+'　新增需求 '+r.result_value),
  r.path_status?h('p',r.path_status+(r.valid_from?'　路径有效期 '+r.valid_from+' 至 '+r.valid_to+'（不含）':'')):null,
  r.reason?h('p',{class:'warning'},r.reason):null,
  h('details',[h('summary','来源修订与时间记录'),h('pre',JSON.stringify(r.events??[r.raw],null,2))])
 ])
}
