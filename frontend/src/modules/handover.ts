import {h} from 'vue'

export const handoverDemo:Record<string,string>={
 source_ref:'S01',business_date:'2027-04-01',person:'U1',post:'PLAN',
 data_scope:'001',outgoing:'U1',successor:'U2',handover_at:'2027-04-01'
}

export type HandoverProof={
 source_ref:string;day:string;person:string;post:string;data_scope:string;group:string;
 outgoing:string;successor:string;handover_at:string;result_value:string;signed_by:string;
 source_id:string;snapshot:string;rule:string;reason:string;raw:Record<string,string>;
 grants?:string[][];tasks?:{id:string;kind:string;owner:string|null;due:string;status:string}[]
}

export function handoverInputs(line:Record<string,string>,update:(key:string,x:string)=>void,disabled:boolean){
 const field=(label:string,key:string,type='text')=>h('label',[label,h('input',{type,'aria-label':label,
  value:line[key]??'',onInput:(e:Event)=>update(key,(e.target as HTMLInputElement).value)})])
 return h('fieldset',{disabled},[
  h('legend','交接按上海当地日生效，切换日归接任人'),
  field('来源引用','source_ref'),field('查询日','business_date','date'),field('人员','person'),
  field('岗位','post'),field('客户范围','data_scope'),field('原岗','outgoing'),
  field('接任','successor'),field('交接时间','handover_at','date'),
  h('p','演示截面为 2027-04-01。U2 可正常接任。U3 是审批申请人，PLAN 改派 U4，PLAN-2 暂无独立审批人。')
 ])
}

export function handoverProof(r:HandoverProof){
 return h('article',{class:'proof'},[
  h('header',r.rule+' · '+r.source_ref+'　'+r.post+' / '+r.data_scope+'　当前主责 '+r.result_value),
  h('p','查询日 '+r.day+'　交接时间 '+r.handover_at+'　'+r.outgoing+' → '+r.successor),
  h('p','授权截面 '+r.source_id+'　客户截面 '+r.snapshot+(r.group?'　集团 '+r.group:'')+
   (r.signed_by?'　历史签审人 '+r.signed_by:'')),
  r.grants?.map(([from,to,user])=>h('p',user+'　'+from+' 至 '+to+'（止日不含）')),
  r.tasks?.map(t=>h('p',t.kind+' → '+(t.owner??'未分派')+'　'+t.status+'　'+t.id+'　截止 '+t.due)),
  r.reason?h('p',r.reason):null,
  h('details',[h('summary','来源原值'),h('pre',JSON.stringify(r.raw,null,2))])
 ])
}
