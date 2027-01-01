import {h} from 'vue'

export const qualityDemo:Record<string,string>={
 source_ref:'S01',business_date:'2027-04-01',master_version:'V08',object_id:'PLAN',validity:'APR',
 expected:'100',unique_valid:'98',missing:'2'
}
export type QualityProof={
 master_version:string;object_id:string;validity:string;expected_count:number;validity_count:number;
 missing_count:number;multiple_count:number;blocked:boolean;owner:string;source_id:string;master_snapshot:string;
 cutoff:string;source_ref:string;rule:string;result_value:string|null;reason:string;code:string;field:string;
 paths:Record<string,string[]>;missing_keys:string[];multiple_keys:Record<string,string[]>;raw:Record<string,string>;
 conflict?:number[];tickets:{id:string;prior_id:string|null;kind:string;keys:string[];status:string;observations:number}[]
}
export const percent=(v:string|null)=>v==null?'未检查':Number((Number(v)*100).toFixed(6))+'%'
export function qualityInputs(line:Record<string,string>,update:(key:string,v:string)=>void,disabled:boolean){
 const fields=['来源引用','业务日','主数据版','对象','有效期','应覆盖键','唯一有效','缺失']
 return h('fieldset',{disabled},[h('legend','独立应计划清单与有效路径'),
  ...Object.keys(qualityDemo).map((k,i)=>h('label',[fields[i],h('input',{'aria-label':fields[i],size:11,
   value:line[k],onInput:(e:Event)=>update(k,(e.target as HTMLInputElement).value)})])),
  h('p','输入数量仅用于核对。系统按清单逐键查找有效路径，预览不产生工单。')
 ])
}
export function qualityProof(r:QualityProof){
 return h('article',{class:'proof'},[
  h('header',r.rule+' · '+(r.source_ref||'缺失来源')+'　'+r.master_version+' / '+r.object_id+' / '+r.validity),
  r.code?h('p',r.code+' · '+r.field+'　'+r.reason+(r.conflict?'　冲突行 '+r.conflict.join('、'):'')):h('div',[
   h('h2','覆盖率 '+percent(r.result_value)+'　有效映射数 '+r.validity_count),
   h('p','缺失 '+(r.missing_keys.join('、')||'无')+'　多归属 '+(Object.entries(r.multiple_keys).map(([k,v])=>k+' → '+v.join('、')).join('，')||'无')),
   h('p','责任方 '+r.owner+'　来源截面 '+r.source_id+'　主数据快照 '+r.master_snapshot+'　截止 '+r.cutoff),
   h('p',r.reason||'当前范围映射唯一有效'),
   ...r.tickets.map(t=>h('p',(t.status==='OPEN'?'未结工单 ':'复测通过，已关单 ')+t.id+'　观察 '+t.observations+' 次'+(t.prior_id?'　复发关联 '+t.prior_id:''))),
   h('details',[h('summary','原值与匹配路径'),h('p',Object.values(r.raw).join(' / ')),
    h('p','唯一有效键数 ÷ 应覆盖键数。有效期含起日、不含止日。'),
    h('p',Object.entries(r.paths).map(([k,v])=>k+' → '+v.join('、')).join('，'))])
  ])
 ])
}
