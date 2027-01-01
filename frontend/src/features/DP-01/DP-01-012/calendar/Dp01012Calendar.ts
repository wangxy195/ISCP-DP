import {h} from 'vue'
import './Dp01012Calendar.css'

export const calendarDemo:Record<string,string>={
 source_ref:'S01',business_date:'2027-04-01',bu:'MBG',location:'DC-CN',mfg_week:'2027-W13',
 fiscal_month:'2027-03',days_a:'2',days_b:'3',week_qty:'50'
}
export type CalendarProof={
 bu:string;location:string;zone:string;mfg_week:string;fiscal_month:string;week_qty:string;
 previous_source?:string;previous?:string;source_ref:string;source_id:string;snapshot:string;
 result_value:string;manual?:boolean;rule:string;reason:string;raw:Record<string,string>;unassigned?:string[];
 days?:{date:string;month:string;quarter:string;work:boolean}[];
 fiscal_slice?:{month:string;quarter:string;workdays:number;quantity:string}[]
}
export function slices(row:CalendarProof){
 return row.fiscal_slice?.map(x=>x.month+' · '+x.quantity).join(' / ')||'—'
}
export function calendarInputs(line:Record<string,string>,update:(key:string,x:string)=>void,disabled:boolean){
 const field=(label:string,key:string,type='text')=>h('label',[label,h('input',{type,readonly:key==='source_ref'||key==='bu','aria-label':label,
  value:line[key]??'',onInput:(e:Event)=>update(key,(e.target as HTMLInputElement).value)})])
 return h('fieldset',{disabled,class:'cal-input'},[
  h('legend','按地点工作日分配周量，首财月对应制造周第一天'),
  field('来源引用','source_ref'),field('业务日','business_date','date'),field('BU','bu'),
  h('label',['地点',h('select',{'aria-label':'地点',value:line.location,onChange:(e:Event)=>update('location',(e.target as HTMLSelectElement).value)},
    ['DC-CN','DC-SG'].map(x=>h('option',{value:x},x)))]),
  field('制造周','mfg_week'),field('首财月','fiscal_month','month'),field('甲月工作日','days_a'),
  field('乙月工作日','days_b'),field('周量','week_qty'),
  h('p','演示周 2027-W13 在 DC-CN 按 ROL-01 计 2 和 3 天，ROL-02 计 3 和 2 天。DC-SG 当周停工。')
 ])
}
export function calendarProof(r:CalendarProof){
 const days=[...(r.days||[]),...(r.unassigned||[]).map(date=>({date,month:'未分配',quarter:'',work:false}))]
 days.sort((a,b)=>a.date.localeCompare(b.date))
 return h('article',{class:'proof'},[
  h('header',r.rule+' · '+r.source_ref+'　原制造周 '+r.mfg_week+'　月切片 '+r.result_value),
  h('p',r.bu+' / '+r.location+'　'+(r.zone||'')+'　财历 '+r.source_id+'　区域截面 '+r.snapshot+'　周量 '+r.raw.week_qty),
  days.length?h('div',{class:'cal-week'},days.map(d=>h('div',{class:!d.quarter?'gap':d.work?'work':''},[
   h('strong',d.date),h('span',d.month+' '+d.quarter),h('span',!d.quarter?'待核对':d.work?'工作日':'休息日')
  ]))):null,
  r.fiscal_slice?.map(x=>h('p',x.month+'　'+x.workdays+' 个工作日　分配量 '+x.quantity)),
  r.previous?h('p','原财历 '+r.previous_source+'　原月切片 '+r.previous):null,
  r.reason?h('p',r.reason):null,
  h('details',[h('summary','来源原值'),h('pre',JSON.stringify(r.raw,null,2))])
 ])
}
