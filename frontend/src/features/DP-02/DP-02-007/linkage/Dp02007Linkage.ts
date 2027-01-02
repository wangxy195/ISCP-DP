import {h} from 'vue'

export const linkageDemo:Record<string,string>={
 source_ref:'S01',business_date:'2027-04-01',order_line:'O01',shipment_line:'H01',pos_ref:'P01',
 ordered_qty:'100',shipped_qty:'60',pos_qty:'35',change_seq:'1',event_type:'REVISION',reversal_ref:'',
 updated_at:'2027-04-01T10:00:00+08:00',received_at:'2027-04-01T10:05:00+08:00'
}
export const linkageHeader=Object.keys(linkageDemo).join(',')
export type LinkageProof={
 source_ref:string;order_line:string;shipment_line:string;pos_ref:string;
 ordered_qty:string;shipped_qty:string;pos_qty:string;link_share?:string;link_status?:string
 linked_shipped?:string;linked_pos?:string;unexplained_shipped?:string;unexplained_pos?:string
 change_seq:string;upstream:string
 result_value:string;source_id:string;snapshot:string;cutoff:string;rule:string;reason:string;raw:Record<string,string>
 events?:Record<string,string>[]
}
export function linkageInputs(line:Record<string,string>,update:(k:string,v:string)=>void,disabled:boolean){
 const labels=['来源引用','业务日','订单行','发运行','零售流水','接单量','发运量','POS量','修订序号','事件类型','冲销引用','来源更新时间','接收时间']
 return h('fieldset',{disabled},[
  h('legend','交易关联 · 数量单位为件 · 份额由截面授权'),
  ...Object.keys(linkageDemo).map((k,i)=>{
   const label=labels[i]
   const choices=k==='event_type'?['REVISION','REVERSAL']:null
   const attrs={'aria-label':label,value:line[k],onInput:(e:Event)=>update(k,(e.target as HTMLInputElement).value)}
   return h('label',[label,choices?h('select',attrs,choices.map(x=>h('option',{value:x},x))):
    h('input',{...attrs,type:k.endsWith('_date')?'date':'text',readonly:k==='source_ref',size:k.endsWith('_at')?27:12})])
  }),
  h('details',[h('summary','修订与冲销 CSV 字段'),h('code',{style:'overflow-wrap:anywhere'},linkageHeader),
   h('p','按订单行、发运行、零售流水取最新修订。冲销引用原修订。多单分摊请整批核验。')])
 ])
}
export function linkageProof(r:LinkageProof){
 return h('article',{class:'proof'},[
  h('header',r.rule+' · '+r.source_ref+'　'+[r.order_line,r.shipment_line,r.pos_ref].join(' / ')),
  h('p','来源 '+r.source_id+'　订单截面 '+r.upstream+' / '+r.snapshot+'　修订 '+r.change_seq+'　截止 '+r.cutoff),
  h('p','接单 '+(r.ordered_qty??'—')+'　发运 '+(r.shipped_qty??'—')+'　POS '+(r.pos_qty??'—')+'　关联份额 '+(r.link_share??'—')+'　'+(r.link_status||'')),
  h('p','关联发运 '+(r.linked_shipped??'—')+' − 关联 POS '+(r.linked_pos??'—')+'　在途链差额 '+r.result_value+'（仅表示流量差）'),
  h('p','未解释发运 '+(r.unexplained_shipped??'—')+'　未解释 POS '+(r.unexplained_pos??'—')+'　同票余量仅在首行列示'),
  r.reason?h('p',{class:'warning'},r.reason):null,
  h('details',[h('summary','来源修订与时间记录'),h('pre',JSON.stringify(r.events??[r.raw],null,2))])
 ])
}
