import {h} from 'vue'

export const templateDemo:Record<string,string>={
 source_ref:'S01',business_date:'2027-04-01',bu:'MBG',template_id:'STANDARD',rule_item:'WINDOW',
 default_window:'4周',bu_window:'2周',category_window:'空',valid_from:'',valid_to:''
}
export type TemplateProof={
 template_id:string;rule_item:string;bu:string;mode:string;product_line:string;source_ref:string;
 override_ref:string;requires_mbg:boolean;rule:string;reason:string;result_value:string;
 valid_from:string;valid_to:string;source_id:string;snapshot:string;segment:string;conflict?:number[];
 trail:{level:string;value:string;outcome:string}[];raw:Record<string,string>
}

export function templateInputs(line:Record<string,string>,update:(key:string,x:string)=>void,disabled:boolean){
 const field=(label:string,k:string,type='text')=>h('label',[label,h('input',{type,size:12,'aria-label':label,
  readonly:k==='source_ref'||k==='bu',value:line[k]||'',onInput:(e:Event)=>update(k,(e.target as HTMLInputElement).value)})])
 return h('fieldset',{disabled},[
  h('legend','模板范围与生效期'),
  field('来源引用','source_ref'),field('业务日','business_date','date'),field('BU','bu'),
  h('label',['模板',h('select',{'aria-label':'模板',value:line.template_id,onChange:(e:Event)=>update('template_id',(e.target as HTMLSelectElement).value)},
   [h('option',{value:'STANDARD'},'STANDARD · 常规'),h('option',{value:'PCG'},'PCG · 专属')])]),
  field('规则项','rule_item'),
  h('div',[field('生效起日','valid_from','date'),field('失效日','valid_to','date')]),
  h('p','起日含当日，失效日不含当日。留空时从业务日起到冻结截面结束。'),
  h('fieldset',[h('legend','生效窗按品类、BU、公共模板的顺序查找'),
   field('品类覆盖','category_window'),field('BU覆盖','bu_window'),field('默认窗','default_window'),
   h('p','填写周数（如 2周）、未配置、明确禁用或清空继承。覆盖留空或填“空”表示未配置，继续查找上一层。')
  ])
 ])
}
export function templateProof(r:TemplateProof){
 return h('article',{class:'proof'},[
  h('header',r.rule+' · '+(r.source_ref||'缺失')+'　'+r.bu+' / '+r.template_id+' / '+r.rule_item+
    '　覆写来源 '+(r.override_ref||'—')+'　生效窗 '+r.result_value),
  r.mode?h('p',r.product_line+' · '+r.mode+'　'+r.valid_from+' 至 '+r.valid_to+'（不含）'):null,
  h('p','模板截面 '+r.source_id+'　冻结截面 '+r.snapshot+'　'+(r.segment||'')),
  r.requires_mbg?h('strong','PCG 专属规则须经 MBG 确认'):null,
  r.trail?.length?h('ol',r.trail.map(x=>h('li',[x.level+' · '+x.value+'　',h('strong',x.outcome)]))):null,
  r.reason?h('p',{class:'warning'},r.reason+(r.conflict?'　关联行 '+r.conflict.join('、'):'')):null,
  h('details',[h('summary','来源原值'),h('pre',JSON.stringify(r.raw,null,2))])
 ])
}
