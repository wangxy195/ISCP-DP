import {h} from 'vue'

export const opportunityDemo:Record<string,string>={
 source_ref:'S01',business_date:'2027-04-01',opportunity_id:'O01',product_code:'K01',delivery_week:'2027-W14',
 remaining_qty:'200',win_rate:'0.6',week_count:'3',change_seq:'1',event_type:'REVISION',reversal_ref:'',
 updated_at:'2027-04-01T10:00:00+08:00',received_at:'2027-04-01T10:05:00+08:00'
}
export const opportunityHeader=Object.keys(opportunityDemo).join(',')
export type OpportunityProof={
 source_ref:string;opportunity_id:string;product_code:string;delivery_week:string
 remaining_qty:string;win_rate:string;week_count:string;weighted_qty?:string;decision?:string
 total_qty?:string;converted_qty?:string;project_ref?:string;stage_code?:string;order_ref?:string;large_order_ref?:string
 close_date?:string;offset_days?:number;delivery_date?:string;unphased_qty?:string
 schedule?:{week:string;date:string;share:string;qty:string}[]
 change_seq:string;upstream:string
 result_value:string;source_id:string;snapshot:string;cutoff:string;rule:string;reason:string;raw:Record<string,string>
 events?:Record<string,string>[]
}
export function opportunityInputs(line:Record<string,string>,update:(k:string,v:string)=>void,disabled:boolean){
 const labels=['来源引用','业务日','商机','产品','首交付周','商机余量','赢率','交付周数','修订序号','事件类型','冲销引用','来源更新时间','接收时间']
 return h('fieldset',{disabled},[
  h('legend','商机余量（件） · 赢率填 0 至 1 的小数 · 交付周示例 2027-W14'),
  ...Object.keys(opportunityDemo).map((k,i)=>{
   const label=labels[i]
   const choices=k==='event_type'?['REVISION','REVERSAL']:null
   const attrs={'aria-label':label,value:line[k],onInput:(e:Event)=>update(k,(e.target as HTMLInputElement).value)}
   return h('label',[label,choices?h('select',attrs,choices.map(x=>h('option',{value:x},x))):
    h('input',{...attrs,type:k.endsWith('_date')?'date':'text',readonly:k==='source_ref',size:k.endsWith('_at')?27:12})])
  }),
  h('details',[h('summary','修订与冲销 CSV 字段'),h('code',{style:'overflow-wrap:anywhere'},opportunityHeader),
   h('p','CRM 截面决定阶段、转单量、大单和批准比例。同一商机、产品和首交付周取最高修订。')])
 ])
}
export function opportunityProof(r:OpportunityProof){
 return h('article',{class:'proof'},[
  h('header',r.rule+' · '+r.source_ref+'　'+[r.opportunity_id,r.product_code,r.delivery_week].join(' / ')),
  h('p','来源 '+r.source_id+'　项目截面 '+r.upstream+' / '+r.snapshot+'　修订 '+r.change_seq+'　截止 '+r.cutoff),
  h('table',[
   h('thead',h('tr',['原始量','已转订单','未转余额','阶段','赢率','加权商机','每周候选（首周）','未分期余额'].map(x=>h('th',x)))),
   h('tbody',h('tr',[r.total_qty,r.converted_qty,r.remaining_qty,r.stage_code,r.win_rate==null?'—':(Number(r.win_rate)*100).toFixed(2)+'%',r.weighted_qty,r.result_value,r.unphased_qty].map(x=>h('td',x??'—'))))
  ]),
  h('p','项目 '+(r.project_ref??'—')+' · 已转订单 '+(r.order_ref??'—')+' · 预计成交 '+(r.close_date??'—')+' + '+(r.offset_days??'—')+' 天 · 预计交付 '+(r.delivery_date??'—')),
  h('p','加权商机 '+(r.weighted_qty??'—')+' · 首周候选 '+r.result_value+' · '+(r.decision??'未核实')),
  r.schedule?.length?h('table',[
   h('thead',h('tr',['交付周','交付日','批准比例','候选量'].map(x=>h('th',x)))),
   h('tbody',r.schedule.map(x=>h('tr',[x.week,x.date,x.share,x.qty].map(y=>h('td',y)))))
  ]):null,
  r.reason?h('p',{class:'warning'},r.reason):null,
  h('details',[h('summary','来源修订与时间记录'),h('pre',JSON.stringify(r.events??[r.raw],null,2))])
 ])
}
