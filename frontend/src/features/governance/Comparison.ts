import {h} from 'vue'

export const comparisonDemo:Record<string,string>={
 source_ref:'S01',business_date:'2027-04-01',parent_version:'V01',range_id:'EAST',leaf_key:'K01',
 base_qty:'100',derived_qty:'120',relation:'同一叶键'
}
export type ComparisonConfig={parent_version:string;scope:string;day:string;cutoff:string;
 facts:{leaf:string;quantity:string;ref:string}[]}
export type ComparisonProof={
 source_ref:string;parent_version:string;range_id:string;leaf_key:string;base_qty:string|null;derived_qty:string|null;
 rule:string;reason:string;result_value:string;change_type:string;master_snapshot:string;fact_ref:string;
 source_id:string;snapshot:string;cutoff:string;parameters:{unit:string;bucket:string};inherited:boolean;
 conflict?:number[];raw:Record<string,string>
}
export function selectLeaf(cfg:ComparisonConfig,leaf:string,update:(key:string,x:string)=>void){
 const fact=cfg.facts.find(x=>x.leaf===leaf)
 for(const [k,v] of Object.entries({leaf_key:leaf,source_ref:'EDIT-'+leaf,parent_version:cfg.parent_version,
  range_id:cfg.scope,business_date:cfg.day,base_qty:fact?.quantity??'',derived_qty:fact?.quantity??'',
  relation:fact?'同一叶键':'新增'}))update(k,v)
}
export function comparisonInputs(line:Record<string,string>,cfg:ComparisonConfig,update:(key:string,x:string)=>void,disabled:boolean){
 const field=(label:string,k:string)=>h('label',[label,h('input',{size:11,'aria-label':label,
  readonly:k!=='derived_qty'||line.relation==='删除',value:line[k]??'',placeholder:'无记录',
  onInput:(e:Event)=>update(k,(e.target as HTMLInputElement).value)})])
 const leaf=line.leaf_key==='DEMO3'?'K01':line.leaf_key
 return h('fieldset',{disabled},[
  h('legend','基版与独立工作版'),
  h('p','父版编号 '+cfg.parent_version+'　截止时点 '+cfg.cutoff+'　范围 '+cfg.scope),
  field('来源引用','source_ref'),field('业务日','business_date'),
  h('label',['叶键',h('input',{'aria-label':'叶键',size:10,value:leaf,
   onInput:(e:Event)=>selectLeaf(cfg,(e.target as HTMLInputElement).value,update)})]),
  h('fieldset',[h('legend','按叶键比较'),field('基版量','base_qty'),
   h('label',['比较方式',h('select',{'aria-label':'比较方式',value:line.relation,
    onChange:(e:Event)=>{
     const mode=(e.target as HTMLSelectElement).value
     update('relation',mode)
     update('derived_qty',mode==='删除'?'':line.base_qty)
    }},(line.base_qty!==''?['同一叶键','删除']:['新增']).map(v=>h('option',{value:v},v)))]),
   field('派生量','derived_qty'),
   h('p','新增或删除只显示变化类型。填入 0 表示实际数量为零。未编辑的叶键保留截止时点的数量。')
  ])
 ])
}
export function comparisonProof(r:ComparisonProof){
 return h('article',{class:'proof'},[
  h('header',r.rule+' · '+(r.source_ref||'缺失')+'　父版编号 '+r.parent_version+'　'+r.range_id+' / '+r.leaf_key+
   '　'+r.change_type+'　版本差 '+(r.result_value??'—')),
  h('p','基版量 '+(r.base_qty??'—')+'　派生量 '+(r.derived_qty??'—')+'　'+(r.parameters?.unit||'')),
  h('p','截止时点 '+r.cutoff+'　冻结截面 '+r.snapshot+'　主数据快照 '+r.master_snapshot),
  h('p','来源截面 '+r.source_id+'　事实引用 '+(r.fact_ref||'—')+'　期间 '+r.parameters?.bucket),
  r.reason?h('p',{class:r.change_type==='未核实'?'warning':''},r.reason+(r.conflict?'　关联行 '+r.conflict.join('、'):'')):null,
  h('details',[h('summary','来源原值与复制参数'),h('pre',JSON.stringify({raw:r.raw,parameters:r.parameters},null,2))])
 ])
}
