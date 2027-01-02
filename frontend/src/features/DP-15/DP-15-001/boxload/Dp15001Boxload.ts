import {h} from 'vue'
export const boxloadDemo:Record<string,string>={source_ref:'S01',business_date:'2027-04-01',subgeo:'CN-E',object_code:'MA',forecast_period:'2027-04',cto_qty:'100',mtm_qty:'60',product_level:'CTO'}
export const boxloadHeader=Object.keys(boxloadDemo).join(',')
export type BoxloadProof={source_ref:string;subgeo:string;object_code:string;forecast_period:string;cto_qty:string;mtm_qty:string;product_level:string;box_total?:string;result_value:string;cross_level?:boolean;decision?:string;included_ref?:string;load_id?:string;load_mode?:string;family?:string;model_code?:string;mtm?:string;upstream:string;snapshot:string;cutoff:string;rule:string;reason:string;code?:string;raw:Record<string,string>}
export function boxloadInputs(line:Record<string,string>,update:(k:string,v:string)=>void,disabled:boolean){
 const labels=['来源引用','业务日','SUBGEO','CTO或MTM编码','预测期间','CTO总量','下属MTM构成量','计量层']
 return h('fieldset',{disabled},[
  h('legend','Box Forecast · 选择一项声明计量层 · 父总量和已含配置不可叠加'),
  ...Object.keys(boxloadDemo).map((k,i)=>h('label',[labels[i],h('input',{'aria-label':labels[i],value:line[k],onInput:(e:Event)=>update(k,(e.target as HTMLInputElement).value),readonly:k==='source_ref',type:k==='business_date'?'date':'text'})])),
  h('details',[h('summary','八列 CSV 键映射'),h('code',boxloadHeader),h('p','k01 SUBGEO、k02 对象编码、k03 预测期间，x01 CTO总量、x02 MTM构成量、x03 声明计量层。')])
 ])
}
export function boxloadProof(r:BoxloadProof){
 return h('article',{class:'proof'},[
  h('header',r.rule+' · '+[r.subgeo,r.object_code,r.forecast_period].join(' / ')),
  h('p','来源 '+r.source_ref+' · 产品层级截面 '+r.upstream+' / '+r.snapshot+' · 截止 '+r.cutoff),
  h('p','装载 '+(r.load_id??'—')+' · 模式 '+(r.load_mode??'—')+' · 已含引用 '+(r.included_ref??'—')),
  h('table',[h('thead',h('tr',['计量层','family','CTO总量','MTM构成','MTM映射','暂存计量','处理'].map(x=>h('th',x)))),h('tbody',h('tr',[r.product_level,r.family,r.cto_qty,r.mtm_qty,r.mtm,r.box_total??r.result_value,r.decision].map(x=>h('td',x??'—'))))]),
  r.reason?h('p',{class:'warning'},r.reason):null,
  h('details',[h('summary','来源字段与转换依据'),h('pre',JSON.stringify(r.raw,null,2))])
 ])
}
