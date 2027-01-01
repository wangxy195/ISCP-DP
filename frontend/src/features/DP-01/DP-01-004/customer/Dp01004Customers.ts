import {h} from 'vue'

export const customerDemo:Record<string,string>={
 source_ref:'S01',business_date:'2027-04-01',sold_to_id:'001',group_key:'DEMO2',
 period:'DEMO3',group_id:'G1',child_a:'60',child_b:'40',group_target:'',unit:'台'
}

export type CustomerProof={
 sold_to_id:string;group_id:string;period:string;day:string;unit:string;group_target?:string;
 coverage:number;partial?:boolean;children:{id:string;quantity:string}[];result_value:string;
 rule:string;source_ref:string;source_id:string;snapshot:string;upstream:string;reason:string;
 raw?:Record<string,string>;matches?:string[][];groups?:string[]
}

export function customerInputs(line:Record<string,string>,update:(key:string,x:string)=>void,disabled:boolean){
 const field=(label:string,key:string,type='text')=>h('label',[label,h('input',{type,'aria-label':label,
  value:line[key]??'',onInput:(e:Event)=>update(key,(e.target as HTMLInputElement).value)})])
 return h('fieldset',{disabled},[
  h('legend','来源 '+(line.source_ref||'缺失')+'　按目标日解析集团，期间取目标月份'),
  field('售达方','sold_to_id'),field('目标日','business_date','date'),field('集团','group_id'),
  field('子户甲（台）','child_a'),field('子户乙（台）','child_b'),field('集团目标（仅对照）','group_target')
 ])
}

export function customerProof(r:CustomerProof){
 return h('article',{class:'proof'},[
  h('header',r.rule+' · '+r.source_ref+'　售达方 '+r.sold_to_id+'　'+r.group_id+'　'+
   (r.partial?'授权子户量 ':'集团量 ')+r.result_value+(r.coverage?' '+r.unit:'')),
  h('p','目标日 '+r.day+'　期间 '+r.period+'　主档 '+r.source_id+' / '+r.snapshot+(r.upstream?'　渠道 '+r.upstream:'')),
  r.coverage?h('p','覆盖 '+r.coverage+' 户　'+r.children.map(c=>c.id+' '+c.quantity).join(' + ')):null,
  r.group_target?h('p','集团目标 '+r.group_target+' '+r.unit+'，仅作对照'):null,
  r.reason?h('p',r.reason):null,
  r.matches?.map(([start,end,group])=>h('p',group+'　'+start+' 至 '+end+'（止日不含）')),
  r.groups?h('p','涉及集团 '+r.groups.join(' / ')):null,
  r.raw?h('details',[h('summary','来源原值'),h('pre',JSON.stringify(r.raw,null,2))]):null
 ])
}
