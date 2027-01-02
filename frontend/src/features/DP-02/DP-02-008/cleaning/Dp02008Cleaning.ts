import {h} from 'vue'

export const cleaningDemo:Record<string,string>={
 source_ref:'S01',business_date:'2027-04-01',sku_code:'K01',site_code:'DC01',history_day:'2027-04-01',
 raw_qty:'0',stockout_flag:'是',median_qty:'20',change_seq:'1',event_type:'REVISION',reversal_ref:'',
 updated_at:'2027-04-01T10:00:00+08:00',received_at:'2027-04-01T10:05:00+08:00'
}
export const cleaningHeader=Object.keys(cleaningDemo).join(',')
export type CleaningProof={
 source_ref:string;sku_code:string;site_code:string;history_day:string;
 raw_qty:string;stockout_flag:string;median_qty:string;clean_value?:string;decision?:string
 actual_ref?:string;evidence_ref?:string;sample_refs?:string[];excluded?:{ref:string;reason:string}[];computed_median?:string
 channel:string;phase_code?:string
 change_seq:string;upstream:string
 result_value:string;source_id:string;snapshot:string;cutoff:string;rule:string;reason:string;raw:Record<string,string>
 events?:Record<string,string>[]
}
export function cleaningInputs(line:Record<string,string>,update:(k:string,v:string)=>void,disabled:boolean){
 const labels=['来源引用','业务日','SKU','地点','历史日','原始量','缺货标志','同类日中位数','修订序号','事件类型','冲销引用','来源更新时间','接收时间']
 return h('fieldset',{disabled},[
  h('legend','关账实绩 · 数量单位为件 · 中位数留空时由系统复算'),
  ...Object.keys(cleaningDemo).map((k,i)=>{
   const label=labels[i]
   const choices=k==='stockout_flag'?['是','否']:k==='event_type'?['REVISION','REVERSAL']:null
   const attrs={'aria-label':label,value:line[k],onInput:(e:Event)=>update(k,(e.target as HTMLInputElement).value)}
   return h('label',[label,choices?h('select',attrs,choices.map(x=>h('option',{value:x},x))):
    h('input',{...attrs,type:k.endsWith('_date')||k==='history_day'?'date':'text',readonly:k==='source_ref',size:k.endsWith('_at')?27:12})])
  }),
  h('details',[h('summary','修订与冲销 CSV 字段'),h('code',{style:'overflow-wrap:anywhere'},cleaningHeader),
   h('p','同一 SKU、地点和历史日取最新修订。冲销引用原修订。缺货证据来自锁定截面。')])
 ])
}
export function cleaningProof(r:CleaningProof){
 return h('article',{class:'proof'},[
  h('header',r.rule+' · '+r.source_ref+'　'+[r.sku_code,r.site_code,r.history_day].join(' / ')),
  h('p','来源 '+r.source_id+'　关联截面 '+r.upstream+' / '+r.snapshot+'　修订 '+r.change_seq+'　截止 '+r.cutoff),
  h('table',[
   h('thead',h('tr',['原始量','修补值','缺货证据','采用决定','训练值'].map(x=>h('th',x)))),
   h('tbody',h('tr',[r.raw_qty,r.clean_value,r.evidence_ref,r.decision,r.result_value].map(x=>h('td',x??'—'))))
  ]),
  h('p','关账引用 '+(r.actual_ref??'—')+'　渠道 '+(r.channel??'—')+'　阶段 '+(r.phase_code??'—')+'　精度评估使用原始量'),
  r.sample_refs?h('p','复算中位数 '+(r.computed_median??'未核实')+'　样本 '+r.sample_refs.join('、')):null,
  r.excluded?.length?h('details',[h('summary','排除的样本'),...r.excluded.map(x=>h('p',x.ref+' · '+x.reason))]):null,
  r.reason?h('p',{class:'warning'},r.reason):null,
  h('details',[h('summary','来源修订与时间记录'),h('pre',JSON.stringify(r.events??[r.raw],null,2))])
 ])
}
