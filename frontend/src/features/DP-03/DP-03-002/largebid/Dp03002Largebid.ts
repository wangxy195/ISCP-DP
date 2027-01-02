import {h} from 'vue'

export const largebidDemo:Record<string,string>={
 source_ref:'S01',business_date:'2027-04-01',bid_id:'B01',project_id:'P01',conversion_line:'L01',
 forecast_qty:'300',converted_qty:'120',cancel_qty:'30',change_seq:'1',event_type:'REVISION',reversal_ref:'',
 updated_at:'2027-04-01T10:00:00+08:00',received_at:'2027-04-01T10:05:00+08:00'
}
export const largebidHeader=Object.keys(largebidDemo).join(',')
export type LargebidProof={
 source_ref:string;bid_id:string;project_id:string;conversion_line:string
 forecast_qty:string;converted_qty:string;cancel_qty:string;balance_qty?:string;decision?:string
 opportunity_id?:string;delivery_batch?:string;win_rate?:string;withheld_qty?:string
 conversions?:{conversion_ref:string;order_ref:string;share_qty:number;order_qty:number;state:string;owner_ref?:string;consumption_ref?:string}[]
 change_seq:string;upstream:string
 result_value:string;source_id:string;snapshot:string;cutoff:string;rule:string;reason:string;raw:Record<string,string>
 events?:Record<string,string>[]
}
export function largebidInputs(line:Record<string,string>,update:(k:string,v:string)=>void,disabled:boolean){
 const labels=['来源引用','业务日','标段','项目','转单行','项目预测','已转订单','取消项目量','修订序号','事件类型','冲销引用','来源更新时间','接收时间']
 return h('fieldset',{disabled},[
  h('legend','大单转化链（件） · 按交付批次核对项目预测与转单'),
  ...Object.keys(largebidDemo).map((k,i)=>{
   const label=labels[i]
   const choices=k==='event_type'?['REVISION','REVERSAL']:null
   const attrs={'aria-label':label,value:line[k],onInput:(e:Event)=>update(k,(e.target as HTMLInputElement).value)}
   return h('label',[label,choices?h('select',attrs,choices.map(x=>h('option',{value:x},x))):
    h('input',{...attrs,type:k.endsWith('_date')?'date':'text',readonly:k==='source_ref',size:k.endsWith('_at')?27:12})])
  }),
  h('details',[h('summary','修订与冲销 CSV 字段'),h('code',{style:'overflow-wrap:anywhere'},largebidHeader),
   h('p','CRM 提供项目状态和撤单决定。已发布预测由订单消耗，同一笔成交只扣一次。')])
 ])
}
export function largebidProof(r:LargebidProof){
 return h('article',{class:'proof'},[
  h('header',r.rule+' · '+r.source_ref+'　'+[r.bid_id,r.project_id,r.conversion_line].join(' / ')),
  h('p','来源 '+r.source_id+'　项目截面 '+r.upstream+' / '+r.snapshot+'　修订 '+r.change_seq+'　截止 '+r.cutoff),
  h('p','商机 '+(r.opportunity_id??'—')+' · 交付批次 '+(r.delivery_batch??'—')+' · '+(r.decision??'未核实')),
  h('p','项目预测 '+(r.forecast_qty??'—')+' · 已转订单 '+(r.converted_qty??'—')+' · 取消 '+(r.cancel_qty??'—')+' · 不恢复 '+(r.withheld_qty??'—')),
  h('p','未转余额 '+(r.balance_qty??'—')+' · 赢率 '+(r.win_rate==null?'—':Number(r.win_rate)*100+'%')+' · 未转候选 '+r.result_value),
  r.conversions?.length?h('table',[
   h('thead',h('tr',['转换引用','订单','分配量','订单量','状态','负责人确认','订单消耗引用'].map(x=>h('th',x)))),
   h('tbody',r.conversions.map(x=>h('tr',[x.conversion_ref,x.order_ref,x.share_qty,x.order_qty,
    ({ACTIVE:'已转',RESTORE:'撤单恢复',PENDING:'待确认',WITHHOLD:'撤单不恢复'} as Record<string,string>)[x.state],
    x.owner_ref,x.consumption_ref].map(y=>h('td',y??'—')))))
  ]):null,
  r.reason?h('p',{class:'warning'},r.reason):null,
  h('details',[h('summary','来源修订与时间记录'),h('pre',JSON.stringify(r.events??[r.raw],null,2))])
 ])
}
