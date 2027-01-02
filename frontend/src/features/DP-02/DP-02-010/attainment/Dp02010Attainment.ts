import {h} from 'vue'

export const attainmentDemo:Record<string,string>={
 source_ref:'S01',business_date:'2027-04-01',customer_code:'C01',sku_code:'K01',target_period:'2027-03',lead_time:'L1',
 due_qty:'120',shipped_qty:'90',next_qty:'100',source_line:'',change_seq:'1',event_type:'REVISION',reversal_ref:'',
 updated_at:'2027-04-01T10:00:00+08:00',received_at:'2027-04-01T10:05:00+08:00'
}
export const attainmentHeader=Object.keys(attainmentDemo).join(',')
export type AttainmentProof={
 source_ref:string;customer_code:string;sku_code:string;target_period:string;lead_time:string
 due_qty:string;shipped_qty:string;next_qty:string;attainment?:string;decision?:string;source_line:string
 due_date?:string;closed_at?:string;due_total?:string;shipped_total?:string;sample_count?:number
 change_seq:string;upstream:string
 result_value:string;source_id:string;snapshot:string;cutoff:string;rule:string;reason:string;raw:Record<string,string>
 events?:Record<string,string>[]
}
export function attainmentInputs(line:Record<string,string>,update:(k:string,v:string)=>void,disabled:boolean){
 const labels=['来源引用','业务日','客户','SKU','目标期','提前期','到期原报','对应出货','下期原报','稳定来源行','修订序号','事件类型','冲销引用','来源更新时间','接收时间']
 return h('fieldset',{disabled},[
  h('legend','客户原报与关账出货（件） · 目标期示例 2027-03'),
  ...Object.keys(attainmentDemo).map((k,i)=>{
   const label=labels[i]
   const choices=k==='event_type'?['REVISION','REVERSAL']:null
   const attrs={'aria-label':label,value:line[k],onInput:(e:Event)=>update(k,(e.target as HTMLInputElement).value)}
   return h('label',[label,choices?h('select',attrs,choices.map(x=>h('option',{value:x},x))):
    h('input',{...attrs,type:k.endsWith('_date')?'date':'text',size:k.endsWith('_at')?27:12})])
  }),
  h('details',[h('summary','修订与冲销 CSV 字段'),h('code',{style:'overflow-wrap:anywhere'},attainmentHeader),
   h('p','同一来源行取最高修订，稳定来源行留空时使用来源引用。冲销须引用原修订。同一客户、SKU 和提前期汇总到期关账样本。')])
 ])
}
export function attainmentProof(r:AttainmentProof){
 return h('article',{class:'proof'},[
  h('header',r.rule+' · '+r.source_ref+'　'+[r.customer_code,r.sku_code,r.target_period,r.lead_time].join(' / ')),
  h('p','来源 '+r.source_id+'　订单截面 '+r.upstream+' / '+r.snapshot+'　修订 '+r.change_seq+'　截止 '+r.cutoff),
  h('table',[
   h('thead',h('tr',['到期原报','对应出货','下期原报','客户兑现率','校准建议'].map(x=>h('th',x)))),
   h('tbody',h('tr',[r.due_qty,r.shipped_qty,r.next_qty,r.attainment??r.decision,r.result_value].map(x=>h('td',x??'—'))))
  ]),
  h('p','到期日 '+(r.due_date??'—')+' · 关账时间 '+(r.closed_at??'—')+' · 来源行 '+r.source_line),
  r.sample_count?h('p','有效样本 '+r.sample_count+' · 出货合计 '+r.shipped_total+' ÷ 原报合计 '+r.due_total+' · 兑现率 '+r.attainment+' · 校准建议 '+r.result_value):null,
  r.reason?h('p',{class:'warning'},r.reason):null,
  h('details',[h('summary','来源修订与时间记录'),h('pre',JSON.stringify(r.events??[r.raw],null,2))])
 ])
}
