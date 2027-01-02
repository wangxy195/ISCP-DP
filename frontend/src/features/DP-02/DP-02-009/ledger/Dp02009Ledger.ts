import {h} from 'vue'

export const ledgerDemo:Record<string,string>={
 source_ref:'S01',business_date:'2027-04-01',channel_code:'DIRECT',sku_code:'K01',feed_code:'ERP',signal_day:'2027-04-01',
 shipped_qty:'80',sold_qty:'65',activated_qty:'50',ordered_qty:'',inventory_qty:'',inventory_at:'',source_line:'',change_seq:'1',event_type:'REVISION',reversal_ref:'',
 updated_at:'2027-04-01T10:00:00+08:00',received_at:'2027-04-01T10:05:00+08:00'
}
export const ledgerHeader=Object.keys(ledgerDemo).join(',')
export type LedgerProof={
 source_ref:string;channel_code:string;sku_code:string;feed_code:string;signal_day:string
 shipped_qty:string;sold_qty?:string;activated_qty?:string;ordered_qty?:string;inventory_qty?:string;inventory_at?:string
 signal_basis:string;decision?:string;source_line:string
 change_seq:string;upstream:string
 result_value:string;source_id:string;snapshot:string;cutoff:string;rule:string;reason:string;raw:Record<string,string>
 events?:Record<string,string>[]
}
export function ledgerInputs(line:Record<string,string>,update:(k:string,v:string)=>void,disabled:boolean){
 const labels=['来源引用','业务日','渠道','SKU','来源','信号日期','发运量','售出量','激活量','订单量','库存量','库存时点','稳定来源行','修订序号','事件类型','冲销引用','来源更新时间','接收时间']
 return h('fieldset',{disabled},[
  h('legend','信号数量（件） · 空白表示未报，零表示已报'),
  ...Object.keys(ledgerDemo).map((k,i)=>{
   const label=labels[i]
   const choices=k==='event_type'?['REVISION','REVERSAL']:null
   const attrs={'aria-label':label,value:line[k],onInput:(e:Event)=>update(k,(e.target as HTMLInputElement).value)}
   return h('label',[label,choices?h('select',attrs,choices.map(x=>h('option',{value:x},x))):
    h('input',{...attrs,type:k.endsWith('_date')||k==='signal_day'?'date':'text',size:k.endsWith('_at')?27:12})])
  }),
  h('details',[h('summary','修订与冲销 CSV 字段'),h('code',{style:'overflow-wrap:anywhere'},ledgerHeader),
   h('p','同一来源行取最高修订，稳定来源行留空时使用来源引用。冲销须引用原修订。库存时点须带时区。')])
 ])
}
export function ledgerProof(r:LedgerProof){
 return h('article',{class:'proof'},[
  h('header',r.rule+' · '+r.source_ref+'　'+[r.channel_code,r.sku_code,r.feed_code,r.signal_day].join(' / ')),
  h('p','来源 '+r.source_id+'　关联截面 '+r.upstream+' / '+r.snapshot+'　修订 '+r.change_seq+'　截止 '+r.cutoff),
  h('table',[
   h('thead',h('tr',['信号口径','发运口径','售出','激活','订单','库存','库存时点'].map(x=>h('th',x)))),
   h('tbody',h('tr',[r.signal_basis,r.result_value,r.sold_qty,r.activated_qty,r.ordered_qty,r.inventory_qty,r.inventory_at].map(x=>h('td',x??'—'))))
  ]),
  h('p','发运口径 '+r.result_value+' · 售出和激活单独保留 · '+r.decision+' · 来源行 '+r.source_line),
  r.reason?h('p',{class:'warning'},r.reason):null,
  h('details',[h('summary','来源修订与时间记录'),h('pre',JSON.stringify(r.events??[r.raw],null,2))])
 ])
}
