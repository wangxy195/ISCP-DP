import {h} from 'vue'
export const largebidloadDemo:Record<string,string>={source_ref:'S01',business_date:'2027-04-01',project_id:'P200',plant_code:'PLANT-A',delivery_batch:'D03',largebid_total:'200',plant_name:'A厂',included_consensus:'是'}
export const largebidloadHeader=Object.keys(largebidloadDemo).join(',')
export type LargebidloadProof={source_ref:string;project_id:string;plant_code:string;delivery_batch:string;largebid_total:string;plant_name:string;included_consensus:string;reserved_qty?:string;ordinary_base_qty?:string;increment_qty?:string;disposition?:string;result_value?:string;upstream_source:string;unit:string;cutoff:string;rule:string;reason:string;code?:string;raw:Record<string,string>}
export function largebidloadInputs(line:Record<string,string>,update:(k:string,v:string)=>void,disabled:boolean){
 const labels=['来源引用','业务日','项目','指定厂编码','交付批次','大单总量','指定厂名称','已含共识']
 return h('fieldset',{disabled},[
  h('legend','Large-Bid 指定厂装载 · 核对项目、制造资格和已含口径'),
  ...Object.keys(largebidloadDemo).map((k,i)=>h('label',[labels[i],h('input',{'aria-label':labels[i],value:line[k],onInput:(e:Event)=>update(k,(e.target as HTMLInputElement).value),readonly:k==='source_ref',type:k==='business_date'?'date':'text'})])),
  h('details',[h('summary','八列 CSV 键映射'),h('code',largebidloadHeader),h('p','项目/指定厂/交付批次组成业务键。已含共识为是时从普通分厂基数扣除，否时作为独立增量保留。')])
 ])
}
export function largebidloadProof(r:LargebidloadProof){
 return h('article',{class:'proof'},[
  h('header',r.rule+' · '+[r.project_id,r.plant_code,r.delivery_batch].join(' / ')),
  h('p','DP-03-002 来源 '+r.upstream_source+' · 单位 '+r.unit+' · 截止 '+r.cutoff),
  h('table',[h('thead',h('tr',['大单总量','指定厂','已含共识','指定保留','普通分厂基数','独立增量','判定'].map(x=>h('th',x)))),h('tbody',h('tr',[r.largebid_total,r.plant_name,r.included_consensus,r.reserved_qty??r.result_value,r.ordinary_base_qty??'—',r.increment_qty??'—',r.disposition??'挂起'].map(x=>h('td',x??'—'))))]),
  r.reason?h('p',{class:'warning'},r.reason):null,
  h('details',[h('summary','来源字段与制造资格证据'),h('pre',JSON.stringify(r.raw,null,2))])
 ])
}
