import {h} from 'vue'

export const auditDemo:Record<string,string>={
 source_ref:'S01',business_date:'2027-04-01',object_id:'PLAN',revision:'R1',request_no:'Q9',
 before_value:'100',after_value:'130',request_ref:'Q9'
}
export type AuditProof={
 object_id:string;revision:string;request_no:string;operator:string;principal:string;change_reason:string;
 audit_action:string;occurred_at:string;diff_ref:string;before_value:string|null;after_value:string|null;
 cutoff:string;snapshot:string;master_snapshot:string;source_ref:string;rule:string;result_value:string|null;
 reason:string;raw:Record<string,string>;conflict?:number[];code:string;field:string
}
type Action={actor:string;created:string;request_id:string;op:string;target:string;status:string;receipt:string}
export type AuditHistory={changes:AuditProof[];timeline:Action[];attempts:Action[]}

export function auditInputs(line:Record<string,string>,update:(key:string,v:string)=>void,disabled:boolean){
 const fields=['来源引用','业务日','对象','修订','请求号','修改前','修改后','来源请求号']
 return h('fieldset',{disabled},[h('legend','核对来源动作'),
  ...Object.keys(auditDemo).map((k,i)=>h('label',[fields[i],h('input',{'aria-label':fields[i],size:12,
   value:line[k],onInput:(e:Event)=>update(k,(e.target as HTMLInputElement).value)})])),
  h('p','操作者、被代理人和原因取自来源截面。仅成功动作进入变更链，历史记录只读。')
 ])
}

export function auditProof(r:AuditProof){
 return h('article',{class:'proof'},[
  h('header',r.rule+' · '+(r.source_ref||'缺失来源')+'　'+r.object_id+' / '+r.revision+' / '+r.request_no),
  r.code?h('p',r.code+' · '+r.field+'　'+r.reason+(r.conflict?'　冲突行 '+r.conflict.join('、'):'')):h('div',[
   h('h2','审计动作 '+r.audit_action+'　审计差量 '+(r.result_value??'未核实')),
   h('p','修改前 '+(r.before_value??'缺失')+'　修改后 '+r.after_value+'　'+r.reason),
   h('p','操作者 '+r.operator+'　被代理人 '+(r.principal||'无')+'　原因 '+r.change_reason+'　操作时间 '+r.occurred_at),
   h('p','差异引用 '+r.diff_ref+'　来源截面 '+r.snapshot+'　主数据快照 '+r.master_snapshot+'　截止 '+r.cutoff),
   h('details',[h('summary','输入原值与计算依据'),h('p',Object.values(r.raw).join(' / ')),
    h('p','按对象、修订、请求号匹配成功动作，核对来源值后以修改后减修改前。缺少前值时不补零。')])
  ])
 ])
}

export function auditChain(data:AuditHistory,filter:string,search:(v:string)=>void){
 const labels:Record<string,string>={save:'保存',checks:'核验',submit:'提交',decision:'审批','tasks/claim':'认领',
  'tasks/transfer':'转派','demo/receipt':'回执',retry:'重试',DRAFT:'草稿',CHECKING:'核验中',REVIEW:'复核中',
  CONFIRMED:'已确认',RETURNED:'已退回',pending:'待签收',acked:'已签收',failed:'失败',
  editor:'发布专员',reviewer:'发布负责人 A',reviewer2:'发布负责人 B',publisher:'交付岗'}
 const action=(x:Action)=>h('p',{style:'overflow-wrap:anywhere'},[
  new Date(x.created).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai'})+'　'+(labels[x.actor]||x.actor)+'　'+(labels[x.op]||x.op)+'　'+
  (x.target||'')+'　'+(labels[x.status]||x.status)+'　请求 '+x.request_id+(x.receipt?'　回执 '+x.receipt:'')])
 return h('section',[
  h('h2','按请求号追溯'),
  h('label',['业务请求号',h('input',{'aria-label':'业务请求号',placeholder:'全部请求',value:filter,
   onChange:(e:Event)=>search((e.target as HTMLInputElement).value)})]),
  ...data.changes.map(r=>h('p',r.object_id+' / '+r.revision+' / '+r.request_no+'　'+r.audit_action+
    '　操作者 '+r.operator+'　被代理人 '+(r.principal||'无')+'　'+r.change_reason+'　差异引用 '+r.diff_ref)),
  data.changes.length?h('h3','审批与交付'):h('p','无匹配的已核验动作'),
  ...data.timeline.map(action),h('h3','失败尝试 '+data.attempts.length),...data.attempts.map(action)
 ])
}
