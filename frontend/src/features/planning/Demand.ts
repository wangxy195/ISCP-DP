import {h} from 'vue'

export const demandDemo:Record<string,string>={
 source_ref:'S01',business_date:'2027-04-01',origin:'PLAN',demand_type:'INC',
 unit:'箱',quantity:'2',units_per_box:'12',measure_kind:'增量',parent_ref:''
}
const codes:Record<string,string>={'总量':'TOTAL','增量':'INC','已含增量':'INC','参考':'REF','订单':'ORDER'}
export type DemandProof={
 origin:string;demand_type:string;unit:string;quantity:string;factor:string;measure_kind:string;
 converted?:string;conversion?:string[];included:boolean;parent_ref?:string;parent?:{quantity:string};
 contribution?:string;order_quantity?:string;source_ref:string;day:string;rule:string;reason:string;
 source_id:string;snapshot:string;raw:Record<string,string>;matches?:string[][]
}
export function demandInputs(line:Record<string,string>,update:(key:string,x:string)=>void,disabled:boolean){
 const field=(label:string,key:string,type='text')=>h('label',[label,h('input',{type,'aria-label':label,
  value:line[key]??'',onInput:(e:Event)=>update(key,(e.target as HTMLInputElement).value)})])
 const kind=line.included?'已含增量':line.measure_kind
 return h('fieldset',{disabled},[
  h('legend','按业务日折算为件，再判断是否计入需求'),
  field('来源引用','source_ref'),field('业务日','business_date','date'),field('来源','origin'),
  field('需求类型','demand_type'),
  h('label',['计量属性',h('select',{'aria-label':'计量属性',value:kind,onChange:(e:Event)=>{
   const x=(e.target as HTMLSelectElement).value
   update('measure_kind',x);update('demand_type',codes[x]);update('parent_ref','')
  }},[...new Set([kind,...Object.keys(codes)])].map(x=>h('option',{value:x},x)))]),
  field('原量','quantity'),field('原单位','unit'),field('换算系数','units_per_box'),
  kind==='已含增量'?field('上层总量引用','parent_ref'):null,
  h('p','演示来源 PLAN、PROMO、ERP。箱在 4 月 1 日由 10 件调整为 12 件。PLAN 当日上层总量引用为 TOTAL-01。')
 ])
}
export function demandProof(r:DemandProof){
 const periods=r.conversion?[r.conversion]:r.matches
 return h('article',{class:'proof'},[
  h('header',r.rule+' · '+r.source_ref+'　'+r.origin+' / '+r.demand_type+'　'+(r.included?'已含增量':r.measure_kind||r.raw.measure_kind)),
  h('p','业务日 '+r.day+'　字典 '+r.source_id+'　导入截面 '+r.snapshot),
  h('p','原量 '+r.raw.quantity+' '+r.unit+'　折算件数 '+(r.converted??'未核实')+
    '　需求贡献 '+(r.contribution??'未核实')+'　订单量 '+(r.order_quantity??'未核实')),
  periods?.map(([start,end,factor])=>h('p','生效系数 '+factor+'　'+start+' 至 '+end+'（止日不含）')),
  r.parent?h('p','上层总量 '+r.parent_ref+'　'+r.parent.quantity+' 件'):null,
  r.reason?h('p',r.reason):null,
  h('details',[h('summary','来源原值'),h('pre',JSON.stringify(r.raw,null,2))])
 ])
}
