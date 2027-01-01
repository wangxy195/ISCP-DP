import {h} from 'vue'

export const independentDemo:Record<string,string>={
 source_ref:'S01',business_date:'2027-04-01',source_line:'0001',product_code:'P01',customer_code:'C01',demand_week:'2027-W13',
 old_qty:'80',new_qty:'90',derived:'否',parent_ref:'',change_seq:'1',event_type:'REVISION',reversal_ref:'',
 updated_at:'2027-04-01T10:00:00+08:00',received_at:'2027-04-01T10:05:00+08:00'
}
export const independentHeader=Object.keys(independentDemo).join(',')
export type IndependentProof={
 source_ref:string;source_line:string;product_code:string;customer_code:string;demand_week:string
 old_qty:string;new_qty:string;derived:string;change_seq:string;independent_qty?:string;delta?:string
 result_value:string;source_id:string;snapshot:string;cutoff:string;rule:string;reason:string;raw:Record<string,string>
 events?:Record<string,string>[]
}
export function independentInputs(line:Record<string,string>,update:(k:string,v:string)=>void,disabled:boolean){
 const labels=['来源引用','业务日','来源行','产品','客户','需求周','原版量','新版量','派生标志','派生父项','修订序号','事件类型','冲销引用','来源更新时间','接收时间']
 return h('fieldset',{disabled},[
  h('legend','独立需求 · 单位为件'),
  ...Object.keys(independentDemo).map((k,i)=>{
   const label=labels[i]
   const choices=k==='derived'?['否','是']:k==='event_type'?['REVISION','REVERSAL']:null
   const attrs={'aria-label':label,value:line[k],onInput:(e:Event)=>update(k,(e.target as HTMLInputElement).value)}
   return h('label',[label,choices?h('select',attrs,choices.map(x=>h('option',{value:x},x))):
    h('input',{...attrs,type:k==='business_date'?'date':'text',readonly:k==='source_ref',size:k.endsWith('_at')?27:12})])
  }),
  h('details',[h('summary','修订与冲销 CSV 字段'),h('code',{style:'overflow-wrap:anywhere'},independentHeader),
   h('p','REVISION 取同一来源行、产品、客户和周的最高序号。REVERSAL 需引用当前修订，原版量填被冲销量，新版量填 0。')])
 ])
}
export function independentProof(r:IndependentProof){
 return h('article',{class:'proof'},[
  h('header',r.rule+' · '+r.source_ref+'　'+[r.source_line,r.product_code,r.customer_code,r.demand_week].join(' / ')),
  h('p','来源 '+r.source_id+'　计量字典 '+r.snapshot+'　修订 '+r.change_seq+'　截止 '+r.cutoff),
  r.independent_qty!=null?h('p','有效数量 '+r.result_value+' 件　独立数量 '+r.independent_qty+' 件　原版 '+r.old_qty+' → 新版 '+r.new_qty+'　差异 '+r.delta):null,
  r.reason?h('p',{class:'warning'},r.reason):null,
  h('details',[h('summary','来源修订与时间记录'),h('pre',JSON.stringify(r.events??[r.raw],null,2))])
 ])
}
