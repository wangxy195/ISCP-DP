import {h,ref} from 'vue'

export const cycleDemo:Record<string,string>={
 source_ref:'S01',business_date:'2027-04-01',bu:'MBG',cycle_id:'2027-04',stage:'销售申报',cutoff:'16日',lock:'18日',review:'20日'
}
export type CycleProof={
 bu:string;cycle_id:string;stage:string;zone:string;segment:string;source_ref:string;source_id:string;snapshot:string;
 cutoff_at:string;lock_at:string;review_at:string;shifted_days:number;result_value:string;rule:string;reason:string;
 raw:Record<string,string>;status?:string;recorded_at?:string
}
const labels=['来源引用','业务日','BU','周期','环节','申报截止','锁版日','评审日']
export function cycleInputs(line:Record<string,string>,update:(k:string,x:string)=>void,disabled:boolean){
 return h('fieldset',{disabled},[
  h('legend','销售申报 → 共识锁版 → 评审'),
  ...Object.keys(cycleDemo).map((k,i)=>h('label',[labels[i],h('input',{type:i===1?'date':'text','aria-label':labels[i],
   readonly:i===0||i===2,value:line[k],size:i>4?24:12,onInput:(e:Event)=>update(k,(e.target as HTMLInputElement).value)})])),
  h('p','演示按上海时间 18:00 解析日号或日期。也可填带偏移的时间，如 2027-04-16T10:00Z。仅申报截止遇休息日顺延。')
 ])
}
export function cycleTime(x:string){return x?x.replace('T',' ').replace('+00:00','Z'):'—'}
export const entryLabels:Record<string,string>={unverified:'未核实',draft:'草稿',submitted:'准时提交',late:'晚到例外',pending:'待申报'}
export function cycleProof(r:CycleProof){
 return h('article',{class:'proof'},[
  h('header',r.rule+' · '+r.source_ref+'　'+r.bu+' / '+r.cycle_id+' / '+r.stage+'　缓冲天数 '+r.result_value),
  h('p','截止策略 '+r.source_id+'　适用段 '+(r.segment||'—')+'　财历截面 '+r.snapshot+'　'+(r.zone||'')),
  h('p','申报截止 '+r.raw.cutoff+' → '+cycleTime(r.cutoff_at)+'　顺延 '+(r.shifted_days??0)+' 天'),
  h('p','锁版 '+r.raw.lock+' → '+cycleTime(r.lock_at)+'　评审 '+r.raw.review+' → '+cycleTime(r.review_at)),
  r.recorded_at?h('p','服务端记录 '+r.recorded_at):null,
  r.reason?h('p',{class:'warning'},r.reason):null,
  h('details',[h('summary','来源原值'),h('pre',JSON.stringify(r.raw,null,2))])
 ])
}

type Entry={revision:number;note:string;status:string;recorded_at:string}
export function declarationPanel(request:(path:string,body?:unknown,rev?:number)=>Promise<Response>,run:(fn:()=>Promise<void>)=>void){
 const entries=ref<Entry[]>([]),note=ref('')
 let generation=0
 function clear(){generation++;entries.value=[];note.value=''}
 async function read(version_id:string,source_ref:string){
  clear()
  const current=generation
  const data=await (await request('declarations?'+new URLSearchParams({version_id,source_ref}))).json()
  if(current===generation){entries.value=data;note.value=data[0]?.note||''}
 }
 function panel(version_id:string,r:CycleProof,editable:boolean,disabled:boolean){
  const last=entries.value[0]
  function send(action:string){
   const current=generation
   run(async()=>{
    await request('declarations',{version_id,source_ref:r.source_ref,note:note.value,action},(last?.revision??0)+1)
    if(current===generation)await read(version_id,r.source_ref)
   })
  }
  return h('fieldset',{disabled},[
   h('legend','业务申报 · '+r.source_ref+'　截止 '+cycleTime(r.cutoff_at)),
   h('p','服务端以收到申报的时点判定，超过截止时点进入例外队列。'),
   editable&&(!last||last.status==='draft')?h('div',[
    h('label',['申报内容',h('input',{'aria-label':'申报内容',value:note.value,maxlength:500,onInput:(e:Event)=>note.value=(e.target as HTMLInputElement).value})]),
    ...[['draft','保存申报草稿'],['submit','提交申报']].map(([action,label])=>h('button',{disabled:!note.value.trim(),onClick:()=>send(action)},label))
   ]):null,
   ...entries.value.map(x=>h('p',entryLabels[x.status]+'　'+x.recorded_at+'　'+x.note))
  ])
 }
 return {clear,read,panel}
}
