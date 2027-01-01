import {h} from 'vue'

export const orderDemo:Record<string,string>={
 source_ref:'S01',business_date:'2027-04-01',order_no:'SO01',line_no:'001',delivery_batch:'B01',
 ordered_qty:'100',shipped_qty:'30',cancelled_qty:'10',change_seq:'1',event_type:'SNAPSHOT',
 shipment_id:'',reversal_ref:'',updated_at:'2027-04-01T10:00:00+08:00',received_at:'2027-04-01T10:05:00+08:00',source_system:'ERP-DEMO'
}
export type OrderProof={
 order_no:string;line_no:string;delivery_batch:string;change_seq:string;ordered_qty:string;shipped_qty:string;cancelled_qty:string
 cutoff:string;open_qty?:string;actual_qty?:string;source_ref:string;rule:string;reason:string;snapshot:string;source_id:string
 raw:Record<string,string>;events?:Record<string,string>[]
}
export const orderHeader=Object.keys(orderDemo).join(',')
export function orderInputs(line:Record<string,string>,update:(k:string,v:string)=>void,disabled:boolean){
 const labels=['来源引用','业务日','订单号','订单行','交付批次','订购量','累计发运','取消量','变更序号','事件类型','发运行','冲销引用','来源更新时间','接收时间','来源系统']
 return h('fieldset',{disabled},[
  h('legend','模拟 ERP · 单位为件'),
  ...Object.keys(orderDemo).filter(k=>!['shipment_id','reversal_ref','event_type'].includes(k)).map(k=>{
   const label=labels[Object.keys(orderDemo).indexOf(k)]
   return h('label',[label,h('input',{'aria-label':label,type:k==='business_date'?'date':'text',readonly:k==='source_system'||k==='source_ref',
    size:k.endsWith('_at')?27:12,value:line[k],onInput:(e:Event)=>update(k,(e.target as HTMLInputElement).value)})])
  }),
  h('details',[h('summary','批量发运与冲销 CSV 字段'),h('code',{style:'overflow-wrap:anywhere'},orderHeader),
   h('p','SNAPSHOT 为累计快照。SHIPMENT 为独立发运行，REVERSAL 须引用原发运行。增量只填本次发运量，订购和取消留空。')])
 ])
}
export function orderProof(r:OrderProof){
 return h('article',{class:'proof'},[
  h('header',r.rule+' · '+r.source_ref+'　'+[r.order_no,r.line_no,r.delivery_batch].join(' / ')),
  h('p','来源 '+r.source_id+'　计量字典 '+r.snapshot+'　快照序号 '+r.change_seq+'　截止 '+r.cutoff),
  r.open_qty!=null?h('p','未交量 '+r.open_qty+' 件 = 订购 '+r.ordered_qty+' − 发运 '+r.shipped_qty+' − 取消 '+r.cancelled_qty):null,
  r.reason?h('p',{class:'warning'},r.reason):null,
  h('details',[h('summary','来源行与时间记录'),h('pre',JSON.stringify(r.events??[r.raw],null,2))])
 ])
}
