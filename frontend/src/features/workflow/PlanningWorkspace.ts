import {boxloadDemo,boxloadHeader,boxloadInputs,boxloadProof,type BoxloadProof} from '../DP-15/DP-15-001/boxload/Dp15001Boxload'
import {largebidloadDemo,largebidloadHeader,largebidloadInputs,largebidloadProof,type LargebidloadProof} from '../DP-15/DP-15-002/largebidload/Dp15002Largebidload'
import {largebidDemo,largebidHeader,largebidInputs,largebidProof,type LargebidProof} from '../DP-03/DP-03-002/largebid/Dp03002Largebid'
import {opportunityDemo,opportunityHeader,opportunityInputs,opportunityProof,type OpportunityProof} from '../DP-03/DP-03-001/opportunity/Dp03001Opportunity'
import {attainmentDemo,attainmentHeader,attainmentInputs,attainmentProof,type AttainmentProof} from '../DP-02/DP-02-010/attainment/Dp02010Attainment'
import {ledgerDemo,ledgerHeader,ledgerInputs,ledgerProof,type LedgerProof} from '../DP-02/DP-02-009/ledger/Dp02009Ledger'
import {cleaningDemo,cleaningHeader,cleaningInputs,cleaningProof,type CleaningProof} from '../DP-02/DP-02-008/cleaning/Dp02008Cleaning'
import {linkageDemo,linkageHeader,linkageInputs,linkageProof,type LinkageProof} from '../DP-02/DP-02-007/linkage/Dp02007Linkage'
import {lifecycleDemo,lifecycleHeader,lifecycleInputs,lifecycleProof,type LifecycleProof} from '../DP-02/DP-02-006/lifecycle/Dp02006Lifecycle'
import {sourcingDemo,sourcingHeader,sourcingInputs,sourcingProof,type SourcingProof} from '../DP-02/DP-02-005/sourcing/Dp02005Sourcing'
import {independentDemo,independentHeader,independentInputs,independentProof,type IndependentProof} from '../DP-02/DP-02-004/independent/Dp02004Independent'
import {orderDemo,orderHeader,orderInputs,orderProof,type OrderProof} from '../DP-02/DP-02-001/orders/Dp02001Orders'
import {channelDemo,type ChannelProof} from '../DP-01/DP-01-003/channel/Dp01003Channels'
import {saleDemo} from '../DP-01/DP-01-002/salesregion/Dp01002Sales'
import {qualityDemo,qualityProof,qualityInputs,percent,type QualityProof} from '../DP-10/DP-10-005/masterquality/Dp10005MasterQuality'
import {auditDemo,auditProof,auditInputs,auditChain,type AuditProof,type AuditHistory} from '../DP-09/DP-09-005/businessaudit/Dp09005BusinessAudit'
import {comparisonDemo,comparisonInputs,comparisonProof,selectLeaf,type ComparisonProof,type ComparisonConfig} from '../DP-09/DP-09-001/comparison/Dp09001Comparison'
import {submissionDemo,submissionInputs,submissionProof,type SubmissionProof} from '../DP-01/DP-01-011/submission/Dp01011Submission'
import {templateDemo,templateInputs,templateProof,type TemplateProof} from '../DP-01/DP-01-013/template/Dp01013Templates'
import {freezeDemo,freezeInputs,freezeProof,forecastPanel,type FreezeProof} from '../DP-01/DP-01-008/freeze/Dp01008Freeze'
import {cycleDemo,cycleInputs,cycleProof,cycleTime,entryLabels,declarationPanel,type CycleProof} from '../DP-01/DP-01-007/cycle/Dp01007Cycle'
import {calendarDemo,calendarInputs,calendarProof,slices,type CalendarProof} from '../DP-01/DP-01-012/calendar/Dp01012Calendar'
import {handoverDemo,handoverInputs,handoverProof,type HandoverProof} from '../DP-01/DP-01-009/handover/Dp01009Handover'
import {demandDemo,demandInputs,demandProof,type DemandProof} from '../DP-01/DP-01-005/demand/Dp01005Demand'
import {customerDemo,customerInputs,customerProof,type CustomerProof} from '../DP-01/DP-01-004/customer/Dp01004Customers'
import {defineComponent,h,onMounted,onUnmounted,ref,type VNodeChild} from 'vue'
import './PlanningWorkspace.css'

type Line=Record<string,string>
type Row=BoxloadProof&LargebidloadProof&LargebidProof&OpportunityProof&AttainmentProof&LedgerProof&CleaningProof&LinkageProof&LifecycleProof&SourcingProof&IndependentProof&OrderProof&QualityProof&AuditProof&ComparisonProof&SubmissionProof&TemplateProof&FreezeProof&CycleProof&CalendarProof&HandoverProof&DemandProof&CustomerProof&ChannelProof&{country:string;row:number;sku:string;region:string;day:string;first:string;last:string;source_ref:string;result_value:string;rule:string;
 code:string;field:string;reason:string;dc:string;channel:string;product_version:string;snapshot:string;previous?:string;
 raw:Line;path?:string[]|{family:string;model_code:string;mtm:string};permit?:{start:string;end:string;allow:boolean;sku:string}}
type Target={release_id?:string;payload_digest?:string;receipt?:string;retry_seq?:number;target:string;status:string;seq:number;created:string}
type Report={reserved_total?:string|null;suspended_projects?:number|null;cross_level_count?:number|null;unphased_total?:string|null;valid_samples?:number|null;missing_rate?:number|null;expected_count?:number;flows?:Record<string,string>;closing_inventory?:LedgerProof[];repair_rate?:number|null;unlinked_count?:number|null;inverted_count?:number|null;invalid_rate?:number|null;path_count?:number;invalid_count?:number;derived_count?:number|null;negative_count?:number;blocked?:boolean;missing_count?:number|null;inherited_count?:number|null;task_count?:number|null;overlap_count?:number;escalations?:{target:string;row:number;reason:string}[];requires_mbg?:boolean;override_conflicts?:number;restricted_count?:number;impact?:{unit:string;batch:string}[];overdue_count?:number;as_at?:string;unassigned_days?:number;orphan_count?:number;unknown_count?:number;groups?:{group_id:string;period:string;coverage:number|null;quantity:string|null;unit:string}[];partial?:boolean;conflicts?:number;unassigned?:number;rows:Row[];rate:number|null;passed:number;checked:number;errors:number;banned:number|null;total:number;
 completed:number;duplicates:number;failure?:{code:string}}
type Task={mbg_confirmation?:{actor:string;report_id:string;rev:number};id:string;rev:number;round:number;owner:string;due:string;note:string;submitter:string}
type Version={id:string;rev:number;state:string;source_id:string}
type Source={id:string;valid:boolean;config:ComparisonConfig&{transaction_types:string[];stores:Record<string,string[][]>;leaves:Record<string,string[]>;first:string;last:string;warehouses:string[];channels:string[]}}
type View=Version&{can_confirm_mbg?:boolean;partial?:boolean;versions:Version[];sources:Source[];lines:Line[];roles:string[];metrics:boolean;download:boolean;valid:boolean;
 base:number;report?:Report;report_id:string;editors:string[];task?:Task;reviewers:string[];total:number;
 event?:{id:string;generation:number;targets:Target[]}}
type Action={actor:string;op:string;note:string;created:string;request_id:string}
const state:Record<string,string>={DRAFT:'草稿',CHECKING:'核验中',READY:'待提交',REVIEW:'复核中',RETURNED:'已退回',CONFIRMED:'已确认',
 acked:'已完成',failed:'通知失败',pending:'待接收'}
const labels:Record<string,string>={editor:'计划管理员',reviewer:'计划负责人 A',reviewer2:'计划负责人 B',publisher:'交付岗',auditor:'受限审计岗'}
const tabs=['查询明细','输入参数','批次预检','复核确认','追溯交付','有效性校验','配置差异','配置生效']
const errors:Record<string,string>={E101:'当前身份无操作权限',E102:'请补齐业务键或原因',E103:'同键冲突',E104:'依据缺失，请核对产品或上市波次',
 E105:'来源已失效，需重新核验',E106:'任务或状态已变化，请刷新',E107:'修订已变化，输入已保留，请刷新后核对差异',E108:'请求键已被使用',E109:'日期或期间不合法'}
const value=(e:Event)=>(e.target as HTMLInputElement).value
const time=(x:string)=>new Date(x).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai'})
const table=(head:string[],rows:VNodeChild[][])=>h('div',{class:'table'},h('table',[
 h('thead',h('tr',head.map(x=>h('th',x)))),h('tbody',rows.map(row=>h('tr',row.map(x=>h('td',[x])))))
]))
export function configuration(feature:string,kind:'boxload'|'largebidload'|'largebid'|'opportunity'|'attainment'|'ledger'|'cleaning'|'linkage'|'lifecycle'|'sourcing'|'independent'|'orders'|'sales'|'channel'|'customer'|'demand'|'handover'|'calendar'|'cycle'|'freeze'|'templates'|'submission'|'comparison'|'audit'|'quality'){
 const boxload=kind==='boxload',largebidload=kind==='largebidload',largebid=kind==='largebid',opportunity=kind==='opportunity',attainment=kind==='attainment',ledger=kind==='ledger',cleaning=kind==='cleaning',linkage=kind==='linkage',lifecycle=kind==='lifecycle',sourcing=kind==='sourcing',independent=kind==='independent',orders=kind==='orders',signals=boxload||largebidload||largebid||opportunity||attainment||ledger||cleaning||linkage||lifecycle||sourcing||independent||orders
 const channel=kind==='channel',customer=kind==='customer',demand=kind==='demand',handover=kind==='handover',calendar=kind==='calendar',cycle=kind==='cycle',freeze=kind==='freeze',templates=kind==='templates',submission=kind==='submission',comparison=kind==='comparison',audit=kind==='audit',quality=kind==='quality'
 const participants={u1:'U1 · 原岗',u2:'U2 · 接任',u3:'U3 · 申请人',u4:'U4 · 独立审批人'}
 const pageLabels=largebidload?[...tabs.slice(0,5),'指定厂核验','批次差异','装载追溯']:boxload?[...tabs.slice(0,5),'装载覆盖','批次差异','整机追踪']:largebid||opportunity?[...tabs.slice(0,5),'转化检查','商机贡献','转单追踪']:signals?[...tabs.slice(0,5),'来源对账','信号差异','入账追踪']:quality?[...tabs.slice(0,5),'异常覆盖','风险变化','处置时效']:audit||comparison?[...tabs.slice(0,5),'发布校验','版本差异','执行跟踪']:tabs
 const personas=largebidload?{...labels,editor:'预测运营',reviewer:'预测运营主管 A',reviewer2:'预测运营主管 B'}:boxload?{...labels,editor:'预测运营',reviewer:'预测运营主管 A',reviewer2:'预测运营主管 B'}:largebid||opportunity?{...labels,editor:'销售运营',reviewer:'销售经理 A',reviewer2:'销售经理 B'}:signals?{...labels,editor:'数据专员'}:quality?{...labels,editor:'需求计划员',reviewer:'计划主管 A',reviewer2:'计划主管 B'}:audit||comparison?{...labels,editor:'发布专员',reviewer:'发布负责人 A',reviewer2:'发布负责人 B'}:handover?{...labels,...participants}:customer?{...labels,manager:'客户经理 · 子户甲'}:labels
 const exceptionKey=largebidload?'suspended_only':boxload?'cross_level_only':largebid?'overlap_only':opportunity?'unphased_only':attainment?'sample_only':ledger?'missing_only':cleaning?'repaired_only':linkage?'unlinked_only':lifecycle?'inverted_only':sourcing?'invalid_path_only':independent?'derived_only':orders?'negative_only':quality?'missing_only':audit?'missing_only':comparison?'inherited_only':submission?'overlap_only':templates?'override_only':freeze?'restricted_only':cycle?'late_only':handover?'orphan_only':demand?'unknown_only':customer?'conflicts_only':'unassigned_only'
 const demo=largebidload?largebidloadDemo:boxload?boxloadDemo:largebid?largebidDemo:opportunity?opportunityDemo:attainment?attainmentDemo:ledger?ledgerDemo:cleaning?cleaningDemo:linkage?linkageDemo:lifecycle?lifecycleDemo:sourcing?sourcingDemo:independent?independentDemo:orders?orderDemo:quality?qualityDemo:audit?auditDemo:comparison?comparisonDemo:submission?submissionDemo:templates?templateDemo:freeze?freezeDemo:cycle?cycleDemo:calendar?calendarDemo:handover?handoverDemo:demand?demandDemo:customer?customerDemo:channel?channelDemo:saleDemo
 const dimension=largebidload?'project_id':boxload?'subgeo':largebid?'bid_id':opportunity?'opportunity_id':attainment?'sku_code':ledger?'sku_code':cleaning?'sku_code':linkage?'order_line':lifecycle?'product_code':sourcing?'source_code':independent?'source_line':orders?'order_no':quality?'master_version':audit?'object_id':comparison?'parent_version':submission?'level_id':templates?'template_id':freeze?'version_type':cycle?'bu':calendar?'location':handover?'post':demand?'measure_kind':customer?'group_id':channel?'channel_id':'sku'
 const choices=signals?[['','全部']]:quality?[['','全部'],['V08','V08']]:audit?[['','全部'],['PLAN','PLAN']]:comparison?[['','全部'],['V01','V01'],['V02','V02']]:submission?[['','全部'],['MODEL','机型'],['CUSTOMER','客户']]:templates?[['','全部'],['STANDARD','常规'],['PCG','PCG 专属']]:freeze?[['','全部'],['工作版','工作版'],['发布版','发布版'],['已确认','已确认']]:cycle?[['','全部'],['MBG','MBG']]:calendar?[['','全部'],['DC-CN','DC-CN'],['DC-SG','DC-SG']]:handover?[['','全部'],['PLAN','PLAN'],...Array.from({length:60},(_,i)=>['PLAN-'+(i+2),'PLAN-'+(i+2)])]:demand?[['','全部'],['总量','总量'],['增量','增量'],['参考','参考'],['订单','订单']]:customer?[['','全部'],['G0','G0'],['G1','G1'],['G2','G2']]:channel?[['','全部'],['EC','电商'],['DS','分销'],['OP','运营商']]:[['','全部'],['K01','K01'],['K02','K02']]
 return defineComponent({
 setup(_,{expose}){
  const inbox=ref<{post:string;data_scope:string;tasks:HandoverProof['tasks']}>(),inboxPost=ref('PLAN')
  const participant=()=>handover&&Object.hasOwn(participants,actor.value)
  const view=ref<View>(),actor=ref('editor'),version=ref(''),page=ref(0),busy=ref(false),message=ref(''),pending=ref(false)
  const input=ref({...demo}),preview=ref<Row>(),report=ref<Report>(),history=ref<Action[]>([])
  const note=ref(''),recipient=ref(''),detail=ref<Row>(),offset=ref(0),filter=ref(''),cutoff=ref(''),focus=ref('')
  const day=ref(''),querySku=ref('')
  const changed=ref(false),conflict=ref(false),fileLines=ref<Line[]>()
  const transaction=ref(''),exceptions=ref(false),reportDay=ref('')
  const keys=()=>({origin:'',demand_type:'',unit:''})
  const mbgConfirm=ref(false)
  const chain=ref<AuditHistory>(),historyFilter=ref('')
  const incremental=ref(false)
  const signalLabels:Record<string,string>=largebidload?{plant_code:'指定厂编码',delivery_batch:'交付批次'}:boxload?{object_code:'产品层级对象',forecast_period:'预测期间'}:largebid?{project_id:'项目',conversion_line:'转单行'}:opportunity?{product_code:'产品',delivery_week:'首交付周'}:attainment?{customer_code:'客户',target_period:'目标期',lead_time:'提前期',period_from:'起始月',period_to:'截止月'}:ledger?{channel_code:'渠道',feed_code:'来源',signal_day:'信号日期',signal_from:'起始日期',signal_to:'截止日期'}:cleaning?{site_code:'地点',history_day:'历史日'}:linkage?{shipment_line:'发运行',pos_ref:'零售流水'}:lifecycle?{region_code:'区域',lifecycle_node:'生命周期节点'}:sourcing?{product_code:'产品',candidate_plant:'候选厂',supply_period:'供源期间'}:independent?{product_code:'产品',customer_code:'客户',demand_week:'需求周'}:{line_no:'订单行',delivery_batch:'交付批次'}
  const orderKeys=():Record<string,string>=>Object.fromEntries(Object.keys(signalLabels).map(k=>[k,'']))
  const orderQuery=ref(orderKeys()),orderReport=ref(orderKeys())
  function orderFields(fields:ReturnType<typeof orderKeys>){
   return Object.keys(signalLabels).map(k=>orderFilter(signalLabels[k]+'筛选',fields[k],x=>fields[k]=x))
  }
  function orderFilter(label:string,current:string,apply:(s:string)=>void){
   return h('label',[label,h('input',{'aria-label':label,size:12,value:current,onChange:(e:Event)=>{apply(value(e));offset.value=0;load()}})])
  }
  const qualityKeys=()=>({object_id:'',validity:''})
  const qualityQuery=ref(qualityKeys()),qualityReport=ref(qualityKeys())
  function qualityFields(values:ReturnType<typeof qualityKeys>){
   return (['object_id','validity'] as const).map((key,i)=>{
    const label=['筛选对象','筛选有效期'][i]
    return h('label',[label,h('input',{'aria-label':label,value:values[key],size:12,
     onChange:(e:Event)=>{values[key]=value(e);offset.value=0;load()}})])
   })
  }
  const auditKeys=()=>({revision:'',request_no:''})
  const auditQuery=ref(auditKeys()),auditReport=ref(auditKeys())
  function auditFields(values:ReturnType<typeof auditKeys>){
   return (['revision','request_no'] as const).map((key,i)=>{
    const label=['筛选修订','筛选请求号'][i]
    return h('label',[label,h('input',{'aria-label':label,value:values[key],size:12,
     onChange:(e:Event)=>{values[key]=value(e);offset.value=0;load()}})])
   })
  }
  const comparisonKeys=()=>({range_id:'',leaf_key:''})
  const comparisonQuery=ref(comparisonKeys()),comparisonReport=ref(comparisonKeys())
  function comparisonFields(values:ReturnType<typeof comparisonKeys>){
   return (['range_id','leaf_key'] as const).map((key,i)=>{
    const label=['筛选范围','筛选叶键'][i]
    return h('label',[label,h('input',{'aria-label':label,value:values[key],size:12,
     onChange:(e:Event)=>{values[key]=value(e);offset.value=0;load()}})])
   })
  }
  const submissionKeys=()=>({cycle_id:'',responsibility:''})
  const submissionQuery=ref(submissionKeys()),submissionReport=ref(submissionKeys())
  function submissionFields(values:ReturnType<typeof submissionKeys>){
   return (['cycle_id','responsibility'] as const).map((key,i)=>{
    const label=['筛选周期','筛选责任范围'][i]
    return h('label',[label,h('input',{'aria-label':label,value:values[key],size:12,
     onChange:(e:Event)=>{values[key]=value(e);offset.value=0;load()}})])
   })
  }
  const templateKeys=()=>({bu:'',rule_item:''})
  const templateQuery=ref(templateKeys()),templateReport=ref(templateKeys())
  function templateFields(values:ReturnType<typeof templateKeys>){
   return (['bu','rule_item'] as const).map((key,i)=>{
    const label=['筛选 BU','筛选规则项'][i]
    return h('label',[label,h('input',{'aria-label':label,value:values[key],size:12,
     onChange:(e:Event)=>{values[key]=value(e);offset.value=0;load()}})])
   })
  }
  const forecast=forecastPanel(request,run)
  const freezeKeys=()=>({bucket:'',role:''})
  const freezeQuery=ref(freezeKeys()),freezeReport=ref(freezeKeys())
  function freezeFields(values:ReturnType<typeof freezeKeys>){
   return (['bucket','role'] as const).map((key,i)=>{
    const label=['筛选目标桶','筛选角色'][i]
    return h('label',[label,h('input',{'aria-label':label,value:values[key],size:12,
     onChange:(e:Event)=>{values[key]=value(e);offset.value=0;load()}})])
   })
  }
  const declarations=declarationPanel(request,run)
  const overdue=ref(false)
  const cycleKeys=()=>({cycle_id:'',stage:''})
  const cycleQuery=ref(cycleKeys()),cycleReport=ref(cycleKeys())
  function cycleFields(values:ReturnType<typeof cycleKeys>){
   return (['cycle_id','stage'] as const).map((key,i)=>{
    const label=['筛选周期','筛选环节'][i]
    return h('label',[label,h('input',{'aria-label':label,value:values[key],size:12,
     onChange:(e:Event)=>{values[key]=value(e);offset.value=0;load()}})])
   })
  }
  const calKeys=()=>({bu:'MBG',mfg_week:'',fiscal_month:''})
  const calQuery=ref(calKeys()),calReport=ref(calKeys())
  function calendarFields(values:ReturnType<typeof calKeys>){
   return (['bu','mfg_week','fiscal_month'] as const).map((key,i)=>{
    const label=['筛选 BU','筛选制造周','筛选财月'][i]
    return h('label',[label,h('input',{'aria-label':label,value:values[key],type:i===2?'month':'text',size:10,
     onChange:(e:Event)=>{values[key]=value(e);offset.value=0;load()}})])
   })
  }
  const queryKeys=ref(keys()),reportKeys=ref(keys())
  function narrow(q:URLSearchParams,values:Record<string,string>){
   for(const [key,x] of Object.entries(values))if(x)q.set(key,x)
  }
  function keyFields(values:ReturnType<typeof keys>){
   return (['origin','demand_type','unit'] as const).map((key,i)=>{
    const label=['来源','需求类型','单位'][i]
    return h('label',[label,h('input',{'aria-label':'筛选'+label,value:values[key],size:10,
     onChange:(e:Event)=>{values[key]=value(e);offset.value=0;load()}})])
   })
  }
  function leave(){return !changed.value||window.confirm('尚有未保存的修改，确认放弃并离开？')}
  expose({leave})
  let seq=0,timer=0,refresh=0,last='',idem=crypto.randomUUID()
  const scope='MBG-DEMO',regions=ref<string[]>([]),sourceId=ref('')
  let region='CN-E'
  async function request(path:string,body?:unknown,rev=1){
   const url='/api/dp/v1/features/'+feature.toLowerCase().replaceAll('-','')+'/'+path+(path.includes('?')?'&':'?')+'scope_id='+scope+'&region='+encodeURIComponent(region)
   const payload=JSON.stringify(body)
   const fingerprint=[actor.value,url,rev,payload].join('|')
   if(body&&fingerprint!==last){last=fingerprint;idem=crypto.randomUUID()}
   const r=await fetch(url,{method:body?'POST':'GET',cache:'no-store',signal:AbortSignal.timeout(18000),
    headers:{'Content-Type':'application/json','X-Demo-Actor':actor.value,'If-Match':String(rev),'Idempotency-Key':idem},body:payload})
   if(!r.ok){
    const d=(await r.json()).detail
    if((kind!=='sales')&&d?.evidence&&path==='preview')preview.value=d.evidence
    const code=d?.code
    if(freeze&&code==='E109'&&d.field==='quantity'&&path==='forecast')throw Error('E109 · 预测数量超过半冻结申请上限')
    if(freeze&&code==='E105')throw Error('E105 · 来源、策略版本或例外已失效，请刷新核对')
    throw Error(code?code+' · '+(d?.evidence?.reason??errors[code]):r.status===404?'当前范围没有可访问记录':'请求失败，请核对输入或刷新')
   }
   return r
  }
  async function load(reset=false){
   forecast.clear()
   declarations.clear()
   mbgConfirm.value=false
   const ticket=++seq
   clearTimeout(timer)
   pending.value=true;report.value=undefined;history.value=[];chain.value=undefined;detail.value=undefined;message.value=''
   inbox.value=undefined
   if(reset){historyFilter.value='';regions.value=[];view.value=undefined;preview.value=undefined;input.value={...demo};changed.value=conflict.value=false;fileLines.value=undefined;note.value=recipient.value=''}
   try{
    if(participant()){
     const data=await (await request('inbox?post='+encodeURIComponent(inboxPost.value))).json()
     if(ticket===seq)inbox.value=data
     return
    }
    if(reset){
     const list:string[]=await (await request('regions')).json()
     if(ticket!==seq)return
     regions.value=list
     if(!list.includes(region)){region=list[0]||'CN-E';version.value=''}
     sourceId.value=''
    }
    const q=new URLSearchParams({offset:String(offset.value)})
    if(page.value===0){
     if(day.value)q.set('day',day.value)
     if(querySku.value)q.set(dimension,querySku.value)
     if((channel||customer)&&transaction.value)q.set(customer?'sold_to_id':'transaction_line',transaction.value)
     if(signals)narrow(q,orderQuery.value)
     if(quality)narrow(q,qualityQuery.value)
     if(audit)narrow(q,auditQuery.value)
     if(comparison)narrow(q,comparisonQuery.value)
     if(submission)narrow(q,submissionQuery.value)
     if(templates)narrow(q,templateQuery.value)
     if(freeze)narrow(q,freezeQuery.value)
     if(cycle)narrow(q,cycleQuery.value)
     if(calendar)narrow(q,calQuery.value)
     if(demand)narrow(q,queryKeys.value)
    }
    if(focus.value==='errors'){
     if(signals)narrow(q,orderReport.value)
     if(quality)narrow(q,qualityReport.value)
     if(audit)narrow(q,auditReport.value)
     if(comparison)narrow(q,comparisonReport.value)
     if(submission)narrow(q,submissionReport.value)
     if(templates)narrow(q,templateReport.value)
     if(freeze)narrow(q,freezeReport.value)
     if(cycle)narrow(q,cycleReport.value)
     if(calendar)narrow(q,calReport.value)
     if(demand)narrow(q,reportKeys.value)
     q.set('errors_only','true');q.set(dimension,filter.value)
     if((kind!=='sales')&&reportDay.value)q.set(customer?'period':'day',reportDay.value)}
    if(version.value)q.set('version_id',version.value)
    const v:View=await (await request('records?'+q)).json()
    if(ticket!==seq)return
    view.value=v
    if(!v.metrics){last='';changed.value=false;input.value={...demo};preview.value=undefined;fileLines.value=undefined;return}
    const src=v.sources?.find(x=>x.id===(sourceId.value||v.source_id||(calendar?'ROL-01':'')))??v.sources?.[0]
    if(src&&!sourceId.value){
     sourceId.value=src.id
     if(!changed.value)input.value=kind!=='sales'?{...demo}:{...demo,region_code:region,sales_region:region,launch_date:src.config.first}
    }
    if(v.id){
     version.value=v.id
     if(!changed.value&&v.lines.length){
      input.value={...(orders?v.lines.find(x=>x.event_type==='SNAPSHOT')??demo:v.lines[0])}
      preview.value=undefined
     }
     if(v.state==='CHECKING')timer=window.setTimeout(()=>load(),750)
     const args=new URLSearchParams({version_id:v.id,offset:String(offset.value)})
     if(v.partial&&[4,7].includes(page.value))return
     if(page.value===4){
      if(audit)args.set('request_no',historyFilter.value)
      const list=await (await request('history?'+args)).json()
      if(ticket===seq){
       if(audit)chain.value=list
       else history.value=list
      }
     }else if(page.value>=5&&(v.report_id||page.value===7)){
      if(page.value!==7){
       args.set(dimension,filter.value)
       if(signals)narrow(args,orderReport.value)
     if(quality)narrow(args,qualityReport.value)
       if(audit)narrow(args,auditReport.value)
       if(comparison)narrow(args,comparisonReport.value)
       if(submission)narrow(args,submissionReport.value)
       if(templates)narrow(args,templateReport.value)
       if(freeze)narrow(args,freezeReport.value)
       if(cycle){
        narrow(args,cycleReport.value)
        if(page.value===6&&overdue.value)args.set('overdue_only','true')
       }
       if(calendar)narrow(args,calReport.value)
       if(demand)narrow(args,reportKeys.value)
       if((kind!=='sales')&&reportDay.value)args.set(customer?'period':'day',reportDay.value)
       if((kind!=='sales')&&page.value===6&&exceptions.value)args.set(exceptionKey,'true')
      }
      if(page.value===7&&cutoff.value)args.set('as_at',cutoff.value+':00+08:00')
      const data=await (await request('reports/0'+(page.value-4)+'?'+args)).json()
      if(ticket===seq){
       if(data.restricted){view.value={...v,metrics:false,versions:[],lines:[],report:undefined};input.value={...demo};fileLines.value=preview.value=undefined}
       else report.value=data
      }
     }
    }
   }catch(e){if(ticket===seq){message.value=String(e);view.value=undefined;preview.value=undefined;fileLines.value=undefined}}
   finally{if(ticket===seq)pending.value=false}
  }
  function resetScope(){
   orderQuery.value=orderKeys();orderReport.value=orderKeys();incremental.value=false
   qualityQuery.value=qualityKeys();qualityReport.value=qualityKeys()
   auditQuery.value=auditKeys();auditReport.value=auditKeys()
   comparisonQuery.value=comparisonKeys();comparisonReport.value=comparisonKeys()
   submissionQuery.value=submissionKeys();submissionReport.value=submissionKeys()
   templateQuery.value=templateKeys();templateReport.value=templateKeys()
   freezeQuery.value=freezeKeys();freezeReport.value=freezeKeys()
   cycleQuery.value=cycleKeys();cycleReport.value=cycleKeys()
   calQuery.value=calKeys();calReport.value=calKeys()
   queryKeys.value=keys();reportKeys.value=keys()
   transaction.value=day.value=querySku.value=filter.value=reportDay.value=cutoff.value=focus.value=''
   overdue.value=false;exceptions.value=false
   version.value='';offset.value=0;last=''
   load(true)
  }
  function selectPage(i:number){
   overdue.value=false;exceptions.value=false;page.value=i;offset.value=0;focus.value='';load()
  }
  async function run(fn:()=>Promise<void>){
   if(busy.value||pending.value)return
   busy.value=true;message.value=''
   try{await fn()}catch(e){
    message.value=String(e)
    if(message.value.includes('E107')){conflict.value=true;preview.value=undefined}
    if(message.value.includes('E101')||message.value.includes('没有可访问')){view.value=undefined;detail.value=preview.value=undefined;report.value=undefined}
   }finally{busy.value=false}
  }
  function execute(op:string,extra:Record<string,unknown>={},target?:Target){
   const v=view.value!
   const create=op==='save'&&(!v.id||v.state==='CONFIRMED')
   const body={version_id:create?null:v.id,...extra}
   const rev=target?target.seq+1:create?(v.event?.generation??0)+1:v.rev
   run(async()=>{
    const data=await (await request(op,body,rev)).json()
    version.value=data.version_id
    if(op==='save'){changed.value=false;conflict.value=false;preview.value=undefined;fileLines.value=undefined;page.value=2;offset.value=0}
    if(op==='submit')page.value=3
    if(op==='decision')page.value=extra.decision==='confirm'?4:1
    note.value='';recipient.value=''
    await load()
    if(!message.value)message.value='已记录 · '+data.request_id
   })
  }
  function update(k:keyof Line,x:string){
   input.value={...input.value,[k]:x}
   if(demand&&k==='measure_kind')delete input.value.included
   preview.value=undefined;changed.value=true;fileLines.value=undefined
  }
  async function download(){
   const f={version_id:version.value,check_id:page.value===7?null:view.value?.report_id,report:'0'+(page.value-4),[dimension]:page.value===7?'':filter.value,
    ...(signals&&page.value!==7?orderReport.value:{}),
    ...(quality&&page.value!==7?qualityReport.value:{}),
    ...(audit&&page.value!==7?auditReport.value:{}),
    ...(comparison&&page.value!==7?comparisonReport.value:{}),
    ...(submission&&page.value!==7?submissionReport.value:{}),
    ...(templates&&page.value!==7?templateReport.value:{}),
    ...(freeze&&page.value!==7?freezeReport.value:{}),
    ...(cycle&&page.value!==7?{...cycleReport.value,overdue_only:page.value===6&&overdue.value}:{}),
    ...(calendar&&page.value!==7?calReport.value:{}),
    ...(demand&&page.value!==7?reportKeys.value:{}),
    ...(customer?{period:page.value===7?'':reportDay.value,conflicts_only:page.value===6&&exceptions.value}:{}),
    ...((signals||channel||demand||handover||calendar||cycle||freeze||templates||submission||comparison||audit||quality)?{day:page.value!==7&&reportDay.value||null,[exceptionKey]:page.value===6&&exceptions.value}:{}),
    as_at:cycle&&page.value===6?report.value?.as_at:page.value===7&&cutoff.value?cutoff.value+':00+08:00':null}
   const x=await (await request('exports',f)).json()
   const a=document.createElement('a')
   a.href=URL.createObjectURL(await (await request('exports/'+x.id+'/download')).blob())
   a.download=feature+'-'+f.report+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
   message.value='已导出 '+x.count+' 行'
  }
  function readFile(e:Event){
   const file=(e.target as HTMLInputElement).files?.[0]
   if(!file)return
   run(async()=>{
    fileLines.value=undefined;preview.value=undefined
    const lines=(await file.text()).trimEnd().split(/\r?\n/)
    const header=lines.shift()!.replace(/^\uFEFF/,'')
    const signalHeader=largebidload?largebidloadHeader:boxload?boxloadHeader:largebid?largebidHeader:opportunity?opportunityHeader:attainment?attainmentHeader:ledger?ledgerHeader:cleaning?cleaningHeader:linkage?linkageHeader:lifecycle?lifecycleHeader:sourcing?sourcingHeader:independent?independentHeader:orderHeader
    const simple=(attainment||ledger||sourcing||independent)&&header==='source_ref,business_date,k01,k02,k03,k04,x01,x02,x03'
    if(signals&&(simple||header===signalHeader)){
     if(!lines.length||lines.length>10000)throw Error('请选择 1 至 10,000 行')
     const keys=simple?signalHeader.split(',').slice(0,9):header.split(',')
     fileLines.value=lines.map((line,i)=>{
      const values=line.split(',')
      if(values.length!==keys.length||line.includes('"'))throw Error('请核对第 '+(i+2)+' 行的列数和引号')
      return Object.fromEntries(keys.map((k,n)=>[k,values[n]]))
     })
     changed.value=true;preview.value=undefined
     return
    }
    if(attainment||ledger||independent||sourcing)throw Error('请选择九列模板或当前功能扩展模板')
    if(kind!=='sales'){
     if(header!=='source_ref,business_date,k01,k02,k03,x01,x02,x03'||!lines.length||lines.length>10000)throw Error('请选择八列模板，最多 10,000 行')
     fileLines.value=lines.map(line=>{
      const cols=line.split(',')
      if(cols.length!==8||line.includes('"'))throw Error('演示模板仅支持无引号的八列编码和日期')
      const fields=largebidload?largebidloadHeader.split(',').slice(0,8).join(','):boxload?boxloadHeader.split(',').slice(0,8).join(','):largebid?largebidHeader.split(',').slice(0,8).join(','):opportunity?opportunityHeader.split(',').slice(0,8).join(','):cleaning?cleaningHeader.split(',').slice(0,8).join(','):linkage?linkageHeader.split(',').slice(0,8).join(','):lifecycle?lifecycleHeader.split(',').slice(0,8).join(','):orders?orderHeader.split(',').slice(0,8).join(','):quality?'source_ref,business_date,master_version,object_id,validity,expected,unique_valid,missing':audit?'source_ref,business_date,object_id,revision,request_no,before_value,after_value,request_ref':comparison?'source_ref,business_date,parent_version,range_id,leaf_key,base_qty,derived_qty,relation':submission?'source_ref,business_date,cycle_id,level_id,responsibility,plan_level,submit_level,child_count':templates?'source_ref,business_date,bu,template_id,rule_item,default_window,bu_window,category_window':freeze?'source_ref,business_date,version_type,bucket,role,ordinal,frozen,applicant':cycle?'source_ref,business_date,bu,cycle_id,stage,cutoff,lock,review':calendar?'source_ref,business_date,bu,mfg_week,fiscal_month,days_a,days_b,week_qty':handover?'source_ref,business_date,person,post,data_scope,outgoing,successor,handover_at':demand?'source_ref,business_date,origin,demand_type,unit,quantity,units_per_box,measure_kind':customer?'source_ref,business_date,sold_to_id,group_key,period,group_id,child_a,child_b':
       'source_ref,business_date,transaction_line,channel_key,day_key,store_id,transaction_type,channel_id'
      return Object.fromEntries(fields.split(',').map((k,i)=>[k,cols[i]]))
     })
     changed.value=true;preview.value=undefined
     return
    }
    if(header!=='source_ref,business_date,k01,k02,k03,k04,x01,x02,x03'||!lines.length||lines.length>10000)throw Error('请选择九列模板，最多 10,000 行')
    fileLines.value=lines.map(line=>{
     const cols=line.split(',')
     if(cols.length!==9||line.includes('"'))throw Error('演示模板仅支持无引号的九列编码和日期')
     return {...demo,...Object.fromEntries('source_ref,business_date,country_code,region_code,sku_code,day_key,sales_region,launch_date,demand_date'.split(',').map((k,i)=>[k,cols[i]]))}
    })
    changed.value=true;preview.value=undefined
   })
  }
  const btn=(text:string,click:()=>void,disabled=false)=>h('button',{disabled:busy.value||pending.value||disabled,onClick:click},text)
  const select=(label:string,current:string,opts:string[][],set:(x:string)=>void,disabled=false)=>h('label',[label,
   h('select',{value:current,'aria-label':label,disabled:busy.value||disabled,onChange:(e:Event)=>set(value(e))},opts.map(([k,t])=>h('option',{value:k},t)))])
  const options=(xs:string[])=>xs.map(x=>[x,x])
  function proof(r:Row){
   if(largebidload)return largebidloadProof(r)
   if(boxload)return boxloadProof(r)
   if(largebid)return largebidProof(r)
   if(opportunity)return opportunityProof(r)
   if(attainment)return attainmentProof(r)
   if(ledger)return ledgerProof(r)
   if(cleaning)return cleaningProof(r)
   if(linkage)return linkageProof(r)
   if(lifecycle)return lifecycleProof(r)
   if(sourcing)return sourcingProof(r)
   if(independent)return independentProof(r)
   if(orders)return orderProof(r)
   if(quality)return qualityProof(r)
   if(audit)return auditProof(r)
   if(comparison)return comparisonProof(r)
   if(submission)return submissionProof(r)
   if(templates)return templateProof(r)
   if(freeze)return freezeProof(r)
   if(cycle)return cycleProof(r)
   if(calendar)return calendarProof(r)
   if(handover)return handoverProof(r)
   if(demand)return demandProof(r)
   if(customer)return customerProof(r)
   if(channel)return h('article',{class:'proof'},[
    h('header',r.rule+' · '+(r.source_ref||'来源缺失')+'　'+(r.channel_id||'—')+' / '+r.result_value),
    h('p',[r.day,r.store_id,r.transaction_type,'交易行 '+r.transaction_line,'小票 '+r.ticket_id].join('　')),
    h('p',[r.basis,r.reason||(Array.isArray(r.path)?r.path.join(' → '):''),r.matches?.map(x=>x[2]).join(' / ')].filter(Boolean).join(' · ')),
    h('p','渠道主档 '+r.source_id+'　区域许可 '+r.upstream+'　截面 '+r.snapshot),
    r.original_version?h('p','原交易 '+r.original_line+'　原主档 '+r.original_source+'　原版本 '+r.original_version):null,
    h('details',[h('summary','来源原值与截面摘要'),h('pre',JSON.stringify(r.raw,null,2)),h('p',r.source_hash)])
   ])
   return h('article',{class:'proof'},[
    h('header',r.rule+' · '+(r.source_ref||'来源缺失')+'　'+r.result_value),
    h('p',[r.country??'CN',r.region,r.sku,r.day,r.channel,'配送仓 '+r.dc].join('　')),
    h('p','上市窗 '+r.first+' 至 '+r.last+'（含）　产品 '+r.product_version+' / '+r.snapshot+'　'+(r.path&&!Array.isArray(r.path)?[r.path.family,r.path.model_code,r.path.mtm].join(' / '):'未核实')),
    r.permit?h('p','渠道许可 '+r.permit.start+' 至 '+r.permit.end+'（止日不含）　'+(r.permit.allow?'允许':'禁售')+' · '+(r.permit.sku==='*'?'继承':'精确匹配')):null,
    h('details',[h('summary','来源原值'),h('pre',JSON.stringify(r.raw,null,2))])
   ])
  }
  function channelFields(v:View,src:Source,r:Line){
   const field=(name:string,k:string,type='text')=>h('label',[name,h('input',{type,'aria-label':name,value:r[k]||'',onInput:(e:Event)=>update(k,value(e))})])
   const returned=r.transaction_type==='退货'
   return [
    select('渠道主档',src.id,v.sources.map(s=>[s.id,s.id+(s.valid?'':' · 已失效')]),x=>{sourceId.value=x;update('store_id',r.store_id)}),
    h('p','来源 '+(r.source_ref||'缺失')+'　交易渠道优先，留空按门店生效日匹配。退货沿用原交易归属。'),
    h('fieldset',{disabled:busy.value||pending.value},[
     field('交易行','transaction_line'),field('业务日','business_date','date'),field('小票号','ticket_id'),
     select('门店',r.store_id,options(Object.keys(src.config.stores)),x=>update('store_id',x)),
     select('交易类型',r.transaction_type,options([...src.config.transaction_types,'退货']),x=>{
      update('transaction_type',x)
      if(x!=='退货'){update('original_line','');update('original_version','')}
     }),
     select('交易渠道',r.channel_id,[['','按门店匹配'],...Object.entries(src.config.leaves).map(([k,a])=>[k,k+' · '+a[0]])],x=>update('channel_id',x),returned),
     returned?select('原交易版本',r.original_version||'',[['','请选择'],...v.versions.filter(x=>x.state==='CONFIRMED').map(x=>[x.id,x.id])],x=>update('original_version',x)):null,
     returned?field('原交易行','original_line'):null
    ]),
    btn('预览归属',()=>run(async()=>{preview.value=await (await request('preview',{scope_id:scope,region,source_id:src.id,line:r})).json()}),!src.valid)
   ]
  }
  function editor(v:View){
   const src=v.sources?.find(s=>s.id===sourceId.value)??v.sources?.[0]
   if(!src)return [h('p','当前身份仅可查询已确认版本')]
   const cfg=src.config,r=input.value
   const save=(lines:Line[])=>execute('save',{source_id:src.id,lines,...(signals?{incremental:incremental.value}:{}),
    ...(comparison?{edit_leaf:!fileLines.value&&!!v.id&&v.state!=='CONFIRMED'&&src.id===v.source_id}:{})})
   return [
    ...(signals?[
     select(largebidload?'指定厂资格截面':largebid?'大单截面':opportunity?'商机截面':attainment?'客户预测截面':ledger?'信号截面':cleaning?'历史截面':linkage?'关联截面':lifecycle?'生命周期截面':sourcing?'供源截面':independent?'需求截面':'订单截面',src.id,v.sources.map(s=>[s.id,s.id+' · '+s.config.cutoff+(s.valid?'':' · 已失效')]),x=>{
      sourceId.value=x;update('source_ref',r.source_ref)
     }),
     (largebidload?largebidloadInputs:boxload?boxloadInputs:largebid?largebidInputs:opportunity?opportunityInputs:attainment?attainmentInputs:ledger?ledgerInputs:cleaning?cleaningInputs:linkage?linkageInputs:lifecycle?lifecycleInputs:sourcing?sourcingInputs:independent?independentInputs:orderInputs)(r,update,busy.value||pending.value),
     boxload||largebidload?null:h('label',[h('input',{type:'checkbox',checked:incremental.value,onChange:(e:Event)=>incremental.value=(e.target as HTMLInputElement).checked}),'增量追加至当前候选或上次确认版']),
     h('p',incremental.value?'预览仅计算单行，保存后按整版重检。':'全量将替换当前区域的候选明细，历史确认版保持不变。'),
     btn(largebidload?'预览指定厂装载':boxload?'预览暂存计量':largebid?'预览未转候选':opportunity?'预览每周候选':attainment?'预览校准建议':ledger?'预览发运口径':cleaning?'预览训练值':linkage?'预览在途链差额':lifecycle?'预览阶段':sourcing?'预览供源建议':independent?'预览有效数量':'预览未交量',()=>run(async()=>{preview.value=await (await request('preview',{scope_id:scope,region,source_id:src.id,line:r})).json()}),!src.valid)
    ]:quality?[
     select('映射截面',src.id,v.sources.map(s=>[s.id,s.id+' · '+s.config.cutoff+(s.valid?'':' · 已失效')]),x=>{
      sourceId.value=x;update('source_ref',r.source_ref)
      if(['PLAN','DEMO2'].includes(r.object_id)){update('unique_valid',x==='MD-02'?'100':'98');update('missing',x==='MD-02'?'0':'2')}
     }),
     qualityInputs(r,update,busy.value||pending.value),
     btn('预览覆盖率',()=>run(async()=>{preview.value=await (await request('preview',{scope_id:scope,region,source_id:src.id,line:r})).json()}),!src.valid)
    ]:audit?[
     select('动作截面',src.id,v.sources.map(s=>[s.id,s.id+' · '+s.config.cutoff+(s.valid?'':' · 已失效')]),x=>{sourceId.value=x;update('source_ref',r.source_ref)}),
     auditInputs(r,update,busy.value||pending.value),
     btn('预览审计差量',()=>run(async()=>{preview.value=await (await request('preview',{scope_id:scope,region,source_id:src.id,line:r})).json()}),!src.valid)
    ]:comparison?[
     select('基版截面',src.id,v.sources.map(s=>[s.id,s.id+' · '+s.config.parent_version+(s.valid?'':' · 已失效')]),x=>{
      sourceId.value=x
      selectLeaf(v.sources.find(s=>s.id===x)!.config,'K01',update)
     }),
     comparisonInputs(r,cfg,update,busy.value||pending.value),
     btn('预览版本差',()=>run(async()=>{preview.value=await (await request('preview',{scope_id:scope,region,source_id:src.id,line:r})).json()}),!src.valid),
     v.roles.includes('editor')&&(!v.id||v.state==='CONFIRMED')?btn('原样复制基版',()=>execute('save',{source_id:src.id}),!src.valid):null
    ]:submission?[
     select('责任截面',src.id,v.sources.map(s=>[s.id,s.id+(s.valid?'':' · 已失效')]),x=>{sourceId.value=x;update('responsibility',r.responsibility)}),
     submissionInputs(r,update,busy.value||pending.value),
     btn('预览任务数',()=>run(async()=>{preview.value=await (await request('preview',{scope_id:scope,region,source_id:src.id,line:r})).json()}),!src.valid)
    ]:templates?[
     select('模板截面',src.id,v.sources.map(s=>[s.id,s.id+(s.valid?'':' · 已失效')]),x=>{sourceId.value=x;update('rule_item',r.rule_item)}),
     templateInputs(r,update,busy.value||pending.value),
     btn('预览生效窗',()=>run(async()=>{preview.value=await (await request('preview',{scope_id:scope,region,source_id:src.id,line:r})).json()}),!src.valid)
    ]:freeze?[
     select('周期与角色截面',src.id,v.sources.map(s=>[s.id,s.id+(s.valid?'':' · 已失效')]),x=>{sourceId.value=x;update('bucket',r.bucket)}),
     freezeInputs(r,update,busy.value||pending.value),
     btn('预览编辑权',()=>run(async()=>{preview.value=await (await request('preview',{scope_id:scope,region,source_id:src.id,line:r})).json()}),!src.valid)
    ]:cycle?[
     select('截止策略',src.id,v.sources.map(s=>[s.id,s.id+(s.valid?'':' · 已失效')]),x=>{sourceId.value=x;update('cutoff',r.cutoff)}),
     cycleInputs(r,update,busy.value||pending.value),
     btn('预览缓冲天数',()=>run(async()=>{preview.value=await (await request('preview',{scope_id:scope,region,source_id:src.id,line:r})).json()}),!src.valid)
    ]:calendar?[
     select('ROL 财历',src.id,v.sources.map(s=>[s.id,s.id+(s.valid?'':' · 已失效')]),x=>{sourceId.value=x;update('mfg_week',r.mfg_week)}),
     calendarInputs(r,update,busy.value||pending.value),
     btn('预览月切片',()=>run(async()=>{preview.value=await (await request('preview',{scope_id:scope,region,source_id:src.id,line:r})).json()}),!src.valid)
    ]:handover?[
     select('授权截面',src.id,v.sources.map(s=>[s.id,s.id+(s.valid?'':' · 已失效')]),x=>{sourceId.value=x;update('post',r.post)}),
     handoverInputs(r,update,busy.value||pending.value),
     btn('预览交接',()=>run(async()=>{preview.value=await (await request('preview',{scope_id:scope,region,source_id:src.id,line:r})).json()}),!src.valid)
    ]:demand?[
     select('需求字典',src.id,v.sources.map(s=>[s.id,s.id+(s.valid?'':' · 已失效')]),x=>{sourceId.value=x;update('origin',r.origin)}),
     demandInputs(r,update,busy.value||pending.value),
     btn('预览折算',()=>run(async()=>{preview.value=await (await request('preview',{scope_id:scope,region,source_id:src.id,line:r})).json()}),!src.valid)
    ]:customer?[
     select('客户主档',src.id,v.sources.map(s=>[s.id,s.id+(s.valid?'':' · 已失效')]),x=>{sourceId.value=x;update('group_id',r.group_id)}),
     customerInputs(r,update,busy.value||pending.value),
     btn('预览集团量',()=>run(async()=>{preview.value=await (await request('preview',{scope_id:scope,region,source_id:src.id,line:r})).json()}),!src.valid)
    ]:channel?channelFields(v,src,r):[
    select('上市波次',src.id,v.sources.map(s=>[s.id,s.id+(s.valid?'':' · 已失效')]),x=>{
     sourceId.value=x;update('launch_date',v.sources.find(s=>s.id===x)!.config.first)
    }),h('p','CN / '+region+'　上海当地日　'+cfg.first+' 至 '+cfg.last+'（含）　配送仓不改变销售资格'),
    h('fieldset',{disabled:busy.value||pending.value},[
     select('产品',r.sku_code,[['K01','K01'],['K02','K02'],...(r.sku_code==='DEMO3'?[['DEMO3','K01']]:[])],x=>update('sku_code',x)),
     h('label',['需求日',h('input',{type:'date','aria-label':'需求日',value:r.demand_date,onInput:(e:Event)=>update('demand_date',value(e))})]),
     select('渠道',r.channel,options(cfg.channels),x=>update('channel',x)),
     select('配送仓',r.dc,options(cfg.warehouses),x=>update('dc',x))
    ]),
    btn('预览可售',()=>run(async()=>{preview.value=await (await request('preview',{scope_id:scope,source_id:src.id,line:r})).json()}),!src.valid||!r.demand_date),
    ]),
    preview.value?proof(preview.value):null,
    v.roles.includes('editor')?h('div',[
     templates?h('p','保存将替换候选全部明细。若删除已生效的 PCG 专属规则，也需要 MBG 确认。'):null,
     calendar?h('p','八列 CSV 模板使用 DC-CN。核验前请确认财历版本。'):null,
     handover?h('p',{class:'warning'},'确认后只更新本批列出的岗位，未列出的岗位保留原授权。'):null,
     h('p',(comparison?'同一候选单行保存只更新当前叶键。切换基版或导入文件将重建修改清单。':templates||signals?'':'单行保存将替换候选全部明细。')+'批量输入请使用 PRD '+(kind!=='sales'&&!independent&&!sourcing&&!ledger&&!attainment?'八':'九')+'列 CSV 模板。'),
     h('input',{type:'file',accept:'.csv',disabled:busy.value||pending.value,onChange:readFile}),
     fileLines.value?h('p','待保存 '+fileLines.value.length+' 行'):null,
     conflict.value?h('p','保留输入 '+(largebid?r.forecast_qty:opportunity?r.remaining_qty:attainment?r.next_qty:ledger?r.shipped_qty:cleaning?r.raw_qty:linkage?r.pos_qty:lifecycle?r.evaluation_date:sourcing?r.source_hint:independent?r.new_qty:orders?r.ordered_qty:quality?r.unique_valid:audit?r.after_value:comparison?r.derived_qty:submission?r.submit_level:templates?r.bu_window:freeze?r.frozen:cycle?r.cutoff:calendar?r.week_qty:handover?r.successor:demand?r.quantity:customer?r.sold_to_id:channel?r.transaction_line:r.demand_date)+'，服务端 '+(v.lines?.[0]?.[largebid?'forecast_qty':opportunity?'remaining_qty':attainment?'next_qty':ledger?'shipped_qty':cleaning?'raw_qty':linkage?'pos_qty':lifecycle?'evaluation_date':sourcing?'source_hint':independent?'new_qty':orders?'ordered_qty':quality?'unique_valid':audit?'after_value':comparison?'derived_qty':submission?'submit_level':templates?'bu_window':freeze?'frozen':cycle?'cutoff':calendar?'week_qty':handover?'successor':demand?'quantity':customer?'sold_to_id':channel?'transaction_line':'demand_date']||'—')+'，请刷新核对后重新预览'):null,
     btn(v.state==='CONFIRMED'?'派生新候选':'保存候选',()=>save(fileLines.value??[r]),
      !src.valid||!!v.id&&!['DRAFT','READY','RETURNED','CONFIRMED'].includes(v.state)||(!fileLines.value&&(!preview.value||!!preview.value.code&&!(submission&&preview.value.escalate_to))))
    ]):null
   ]
  }
  function review(v:View){
   const t=v.task
   const needsMbg=templates&&!!v.report?.requires_mbg
   if(!t)return [h('p','暂无复核任务')]
   const allowed=v.roles.includes('reviewer')&&!v.editors.includes(actor.value)&&t.submitter!==actor.value&&v.state==='REVIEW'
   const task={task_id:t.id,task_rev:t.rev,report_id:v.report_id}
   return [
    h('h2','第 '+t.round+' 轮 · '+(personas[t.owner]||'待认领')),h('p','截止 '+time(t.due)+'　提交人 '+personas[t.submitter]),
    t.note?h('p','意见　'+t.note):null,
    needsMbg?h('p',t.mbg_confirmation?'MBG 已确认 · '+labels[t.mbg_confirmation.actor]:'涉及 PCG 专属规则或其撤销，须由 MBG 授权复核人确认。'):null,
    allowed&&!t.owner?btn('认领复核',()=>execute('tasks/claim',task)):null,
    allowed&&t.owner&&(t.owner===actor.value||!v.reviewers.includes(t.owner))?h('div',[
     h('input',{placeholder:'复核意见或转派原因',value:note.value,onInput:(e:Event)=>note.value=value(e)}),
     select('转派给',recipient.value,[['','请选择'],...v.reviewers.filter(x=>!v.editors.includes(x)&&x!==t.owner).map(x=>[x,personas[x]])],x=>recipient.value=x),
     btn('转派',()=>execute('tasks/transfer',{...task,recipient:recipient.value,note:note.value}),!recipient.value||!note.value),
     t.owner===actor.value?btn('退回修订',()=>execute('decision',{...task,decision:'return',note:note.value}),!note.value):null,
     needsMbg&&t.owner===actor.value?v.can_confirm_mbg?h('label',[
      h('input',{type:'checkbox','aria-label':'MBG 确认',checked:mbgConfirm.value,onChange:(e:Event)=>mbgConfirm.value=(e.target as HTMLInputElement).checked}),
      '代表 MBG 确认本次 PCG 专属规则变更']):h('p',{class:'warning'},'当前身份无 MBG 确认权限，请转派。'):null,
     t.owner===actor.value?btn('确认生效',()=>execute('decision',{...task,decision:'confirm',note:note.value,
      ...(needsMbg?{mbg_confirm:mbgConfirm.value}:{})}),!v.valid||needsMbg&&(!v.can_confirm_mbg||!mbgConfirm.value)):null
    ]):null
   ]
  }
  function delivery(v:View){
   const ev=v.event
   const send=(t:Target,outcome?:string)=>execute(outcome?'demo/receipt':'retry',{event_id:ev?.id,target:t.target,outcome,...(signals||quality||audit||comparison?{release_id:t.release_id,payload_digest:t.payload_digest}:{})},t)
   return [
    ev?h('p',(largebid?'大单转化链':opportunity?'概率加权候选量':attainment?'原报与校准建议':ledger?'信号快照':cleaning?'可训练序列':linkage?'关联明细':lifecycle?'有效期快照':sourcing?'供源参考快照':independent?'独立需求候选':orders?'未交量与发运实绩':quality?'问题工单':audit?'变更链':comparison?'差异及派生版':submission?'提报模板':templates?'继承及覆盖清单':freeze?'状态转换矩阵':cycle?'DP周期':calendar?'日到周月季映射':handover?'DP权限策略':demand?'需求字典':customer?'客户计划节点':channel?'渠道汇总路径':'区域可售矩阵')+' · 第 '+ev.generation+' 代　事件 '+ev.id):h('p','当前版本尚未确认'),
    (signals||quality||audit||comparison)&&ev?h('details',[h('summary','发布批次与回执'),...ev.targets.map(t=>h('p',{style:'overflow-wrap:anywhere'},
     t.target+'　批次 '+t.release_id+'　重试 '+t.retry_seq+' 次　载荷摘要 '+t.payload_digest+'　回执 '+(t.receipt||'待签收')))]):null,
    ev?table(['接收方','状态','更新时间','本机模拟'],ev.targets.filter(t=>focus.value!=='pending'||t.status!=='acked').map(t=>[t.target,state[t.status],time(t.created),
     !v.roles.includes('publisher')||t.status==='acked'?'—':t.status==='failed'?btn('重试 '+t.target,()=>send(t)):
     h('span',[btn('签收 '+t.target,()=>send(t,'acked')),btn('模拟失败 '+t.target,()=>send(t,'failed'))])])):null,
    audit&&chain.value?auditChain(chain.value,historyFilter.value,x=>{historyFilter.value=x;load()}):null,
    audit?null:h('h2','操作记录'),
    audit?null:
    table(['上海时间','操作人','动作','意见','请求号'],history.value.map(x=>[time(x.created),personas[x.actor],x.op,x.note,x.request_id]))
   ]
  }
  function rows(v:View,items:Row[],total:number){
   return [
    items.length?largebidload?table(['引用','项目','指定厂','批次','大单总量','指定保留','普通分厂基数','独立增量','处理'],items.map(r=>[r.source_ref||'缺失',r.project_id,r.plant_code,r.delivery_batch,r.largebid_total,btn(r.result_value,()=>{detail.value=r}),r.ordinary_base_qty??'—',r.increment_qty??'—',r.disposition||r.code])):boxload?table(['引用','SUBGEO','产品对象','期间','计量层','CTO总量','MTM构成','暂存计量','处理'],items.map(r=>[
     r.source_ref||'缺失',r.subgeo,r.object_code,r.forecast_period,r.product_level,r.cto_qty,r.mtm_qty,
     btn(r.result_value,()=>{detail.value=r}),r.decision||r.code
    ])):largebid?table(['引用','标段','项目','转单行','项目预测','已转订单','取消量','未转余额','上版候选','未转候选','处理'],items.map(r=>[
     r.source_ref||'缺失',r.bid_id,r.project_id,r.conversion_line,r.forecast_qty??'—',r.converted_qty??'—',r.cancel_qty??'—',
     r.balance_qty??'—',r.previous??'—',btn(r.result_value,()=>{detail.value=r}),r.decision||r.code
    ])):opportunity?table(['引用','商机','产品','首交付周','未转余额','赢率','加权商机','上版首周','每周候选（首周）','未分期余额','处理'],items.map(r=>[
     r.source_ref||'缺失',r.opportunity_id,r.product_code,r.delivery_week,r.remaining_qty??'—',r.win_rate==null?'—':(Number(r.win_rate)*100).toFixed(2)+'%',
     r.weighted_qty??'—',r.previous??'—',btn(r.result_value,()=>{detail.value=r}),r.unphased_qty??'—',r.decision||r.code
    ])):attainment?table(['引用','客户','SKU','目标期','提前期','到期原报','对应出货','下期原报','客户兑现率','上版建议','校准建议'],items.map(r=>[
     r.source_ref||'缺失',r.customer_code,r.sku_code,r.target_period,r.lead_time,r.due_qty??'—',r.shipped_qty??'—',r.next_qty??'—',
     r.attainment??r.decision??'未核实',r.previous??'—',btn(r.result_value,()=>{detail.value=r})
    ])):ledger?table(['引用','渠道','SKU','来源','日期','信号口径','上版发运','发运口径','售出','激活','库存','库存时点'],items.map(r=>[
     r.source_ref||'缺失',r.channel_code,r.sku_code,r.feed_code,r.signal_day,r.signal_basis,r.previous??'—',btn(r.result_value,()=>{detail.value=r}),
     r.sold_qty??'—',r.activated_qty??'—',r.inventory_qty??'—',r.inventory_at??'—'
    ])):cleaning?table(['引用','SKU','地点','历史日','原始量','修补值','缺货证据','采用决定','上版训练值','训练值'],items.map(r=>[
     r.source_ref||'缺失',r.sku_code,r.site_code,r.history_day,r.raw_qty??'—',r.clean_value??'—',r.evidence_ref??'—',r.decision||r.code,
     r.previous??'—',btn(r.result_value,()=>{detail.value=r})
    ])):linkage?table(['引用','订单行','发运行','零售流水','关联份额','关联发运','关联 POS','未解释发运','未解释 POS','上版差额','在途链差额','状态'],items.map(r=>[
     r.source_ref||'缺失',r.order_line,r.shipment_line,r.pos_ref,r.link_share??'—',r.linked_shipped??'—',r.linked_pos??'—',
     r.unexplained_shipped??'—',r.unexplained_pos??'—',r.previous??'—',btn(r.result_value,()=>{detail.value=r}),r.link_status||r.code
    ])):lifecycle?table(['引用','产品','区域','节点','修订','上市','截止（含）','判定日','替代','生命周期','上版阶段','阶段'],items.map(r=>[
     r.source_ref||'缺失',r.product_code,r.region_code,r.lifecycle_node,r.change_seq,r.launch_date,r.end_date,r.evaluation_date,
     r.replacement_product||'—',r.phase_code||'—',r.previous??'—',btn(r.result_value,()=>{detail.value=r})
    ])):sourcing?table(['引用','来源','产品','候选厂','期间','修订','工厂','供源建议','上版建议（小数）','外部可供','新增需求','路径状态'],items.map(r=>[
     r.source_ref||'缺失',r.source_code,r.product_code,r.candidate_plant,r.supply_period,r.change_seq,r.plant,r.hint_display??'—',r.previous_hint??'—',
     r.available_qty??'—',btn(r.result_value,()=>{detail.value=r}),r.path_status||r.code
    ])):independent?table(['来源','来源行','产品','客户','周','修订','原版','新版','独立数量','有效数量','差异','上版','状态'],items.map(r=>[
     r.source_ref||'缺失',r.source_line,r.product_code,r.customer_code,r.demand_week,r.change_seq,r.old_qty,r.new_qty,r.independent_qty??'—',
     btn(r.independent_qty??'未核实',()=>{detail.value=r}),r.delta??'—',r.previous??'—',r.code||'通过'
    ])):orders?table(['来源','订单','行','交付批次','快照序号','订购','发运实绩','取消','未交量','上版','状态'],items.map(r=>[
     r.source_ref||'缺失',r.order_no,r.line_no,r.delivery_batch,r.change_seq,r.ordered_qty??'—',r.actual_qty??'—',r.cancelled_qty??'—',
     btn(r.open_qty??'未核实',()=>{detail.value=r}),r.previous??'—',r.code||'通过'
    ])):quality?table(['来源','主数据版','对象','有效期','应覆盖','有效映射数','缺失','多归属','覆盖率','发布'],items.map(r=>[
     r.source_ref||'缺失',r.master_version,r.object_id,r.validity,r.expected_count??'—',r.validity_count??'—',r.missing_count??'—',r.multiple_count??'—',
     btn(percent(r.result_value),()=>{detail.value=r}),r.code||(r.blocked?'阻断':'通过')
    ])):audit?table(['来源','对象','修订','请求号','审计动作','修改前','修改后','审计差量','依据'],items.map(r=>[
     r.source_ref||'缺失',r.object_id,r.revision,r.request_no,r.audit_action||'—',r.before_value??'—',r.after_value??'—',
     btn(r.result_value??'未核实',()=>{detail.value=r}),r.code||r.rule
    ])):comparison?table(['引用','父版编号','范围','叶键','基版量','派生量','类型','版本差','依据'],items.map(r=>[
     r.source_ref||'缺失',r.parent_version,r.range_id,r.leaf_key,r.base_qty??'—',r.derived_qty??'—',r.change_type,
     btn(r.result_value??r.change_type,()=>{detail.value=r}),r.code||r.rule
    ])):submission?table(['引用','周期','责任范围','提报层级','计量方式','主报人','审核人','任务数','依据',...(page.value===6?['原值']:[])],items.map(r=>[
     r.source_ref||'缺失',r.cycle_id,r.responsibility,r.submit_level,r.mode,r.submitter||'空缺',r.auditor||'空缺',
     btn(r.result_value,()=>{detail.value=r}),r.code||r.rule,...(page.value===6?[r.previous??'无基版记录']:[])
    ])):templates?table(['引用','BU','模板','规则项','默认窗','BU覆盖','品类覆盖','覆写来源','生效窗','依据',...(page.value===6?['原值']:[])],items.map(r=>[
     r.source_ref||'缺失',r.bu,r.template_id,r.rule_item,r.raw.default_window,r.raw.bu_window||'未配置',r.raw.category_window||'未配置',
     r.override_ref||'—',btn(r.result_value,()=>{detail.value=r}),r.code||r.rule,...(page.value===6?[r.previous??'无基版记录']:[])
    ])):freeze?table(['引用','版本类型','目标桶','角色','桶序','冻结桶数','冻结层级','编辑权','依据',...(page.value===6?['原值']:[])],items.map(r=>[
     r.source_ref||'缺失',r.version_type,r.bucket,r.role,r.raw.ordinal,r.raw.frozen,r.freeze_band||'—',
     btn(r.result_value,()=>{
      detail.value=r
      forecast.clear()
      if(page.value===0&&v.valid&&v.roles.includes('editor')&&v.versions.find(x=>x.state==='CONFIRMED')?.id===v.id&&r.role==='销售')
       run(()=>forecast.read(v.id,r.source_ref))
     }),r.code||r.rule,...(page.value===6?[r.previous??'无基版记录']:[])
    ])):cycle?table(['引用','BU / 周期','环节','申报截止 UTC','锁版 UTC','评审 UTC','缓冲天数','依据 / 状态',...(page.value===6?['原值']:[])],items.map(r=>[
     r.source_ref||'缺失',r.bu+' / '+r.cycle_id,r.stage,cycleTime(r.cutoff_at),cycleTime(r.lock_at),cycleTime(r.review_at),
     btn(r.result_value,()=>{
      detail.value=r
      if(page.value===0&&v.state==='CONFIRMED'&&v.roles.some(x=>['editor','reviewer'].includes(x)))run(()=>declarations.read(v.id,r.source_ref))
     }),r.code||entryLabels[r.status||'']||r.rule,...(page.value===6?[r.previous??'无基版记录']:[])
    ])):calendar?table(['引用','BU / 地点','制造周','财历','周量','财月切片','月切片','依据',...(page.value===6?['原值']:[])],items.map(r=>[
     r.source_ref,r.bu+' / '+r.location,r.mfg_week,r.source_id,r.raw.week_qty,slices(r),
     btn(r.result_value,()=>{detail.value=r}),r.manual?'转人工 · R04':r.code||r.rule,...(page.value===6?[r.previous??'无基版记录']:[])
    ])):calendar?table(['引用','BU','地点','制造周','首财月','甲月工作日','乙月工作日','周量'],v.lines.map(x=>[x.source_ref,x.bu,x.location,x.mfg_week,x.fiscal_month,x.days_a,x.days_b,x.week_qty])):
     handover?table(['引用','人员','岗位','客户范围','交接时间','原岗','接任','当前主责','历史签审人','依据',...(page.value===6?['原值']:[])],items.map(r=>[
     r.source_ref,r.person,r.post,r.data_scope,r.handover_at,r.outgoing,r.successor,
     btn(r.result_value,()=>{detail.value=r}),r.signed_by??'—',r.code||r.rule,...(page.value===6?[r.previous??'无基版记录']:[])
    ])):demand?table(['来源引用','业务日','来源 / 类型','原量','系数','属性','折算件数','需求贡献','订单量','依据',...(page.value===6?['原值']:[])],items.map(r=>[
     r.source_ref,r.day,r.origin+' / '+r.demand_type,r.raw.quantity+' '+r.unit,r.factor??'—',
     r.included?'已含增量':r.measure_kind||r.raw.measure_kind,btn(r.result_value,()=>{detail.value=r}),
     r.contribution??'—',r.order_quantity??'—',r.code||r.rule,...(page.value===6?[r.previous??'无基版记录']:[])
    ])):customer?table(['来源','售达方','集团','期间','目标日','覆盖户数',v.partial?'授权子户量':'集团量','判定依据',...(v.partial?[]:[page.value===6?'原值':'集团目标'])],items.map(r=>[
     r.source_ref||'缺失',r.sold_to_id,r.group_id,r.period,r.day,r.coverage??'—',
     btn(r.result_value,()=>{detail.value=r}),r.code?[r.code,r.field,r.reason].join(' · '):r.rule,
     ...(v.partial?[]:[page.value===6?r.previous??'无基版记录':r.group_target??'—'])
    ])):channel?table(['来源 / 行','交易行','业务日','门店','渠道编码','归属','判定依据',page.value===6?'原值':'小票'],items.map(r=>[
     (r.source_ref||'缺失')+' / '+r.row,r.transaction_line,r.day,r.store_id,r.channel_id||'—',
     btn(r.result_value,()=>{detail.value=r}),r.code?[r.rule,r.code,r.reason].join(' · '):r.basis,
     page.value===6?r.previous??'无基版记录':r.ticket_id
    ])):table(['来源 / 行','SKU','当地需求日','渠道','可售','判定依据',page.value===6?'原值':'配送仓'],items.map(r=>[
     (r.source_ref||'缺失')+' / '+r.row,r.sku,r.day,r.channel,
     btn(r.result_value,()=>{detail.value=r}),r.code?[r.code,r.field,r.reason].join(' · '):r.rule,
     page.value===6?r.previous??'无基版记录':r.dc
    ])):h('p','无样本'),
    total>50?h('div',[btn('上一页',()=>{offset.value-=50;load()},!offset.value),
     ' 第 '+(offset.value/50+1)+' 页 / '+total+' 行 ',btn('下一页',()=>{offset.value+=50;load()},offset.value+50>=total)]):null,
    detail.value?proof(detail.value):null,
    freeze&&detail.value&&page.value===0?forecast.panel(busy.value||pending.value):null,
    cycle&&detail.value&&page.value===0&&v.state==='CONFIRMED'&&v.roles.some(x=>['editor','reviewer'].includes(x))?
     declarations.panel(v.id,detail.value,v.valid&&v.roles.includes('editor')&&v.versions.find(x=>x.state==='CONFIRMED')?.id===v.id,busy.value||pending.value):null
   ]
  }
  function body(v:View):VNodeChild[]{
   if(!v.metrics)return [h('p',largebidload?'当前身份无指定厂装载指标和明细权限':boxload?'当前身份无整机装载指标和明细权限':largebid?'当前身份无大单指标和明细权限':opportunity?'当前身份无商机指标和明细权限':attainment?'当前身份无客户预测指标和明细权限':ledger?'当前身份无多信号指标和明细权限':cleaning?'当前身份无历史清洗指标和明细权限':linkage?'当前身份无交易关联指标和明细权限':lifecycle?'当前身份无生命周期指标和明细权限':sourcing?'当前身份无供源建议和明细权限':independent?'当前身份无独立需求数量和明细权限':orders?'当前身份无订单数量和明细权限':quality?'当前身份无主数据校验指标和明细权限':audit?'当前身份无审计指标和明细权限':comparison?'当前身份无版本指标和明细权限':submission?'当前身份无提报指标和明细权限':templates?'当前身份无模板指标和明细权限':freeze?'当前身份无冻结指标和明细权限':cycle?'当前身份无周期指标和明细权限':calendar?'当前身份无日历指标和明细权限':handover?'当前身份无交接指标和明细权限':demand?'当前身份无需求指标和明细权限':customer?'当前身份无客户指标和明细权限':channel?'当前身份无渠道指标和明细权限':'当前身份无可售指标和明细权限')]
   if(page.value===1)return editor(v)
   if(!v.id)return [h('p',largebidload?'暂无版本。请先预览指定厂装载。':boxload?'暂无版本。请先预览暂存计量。':largebid?'暂无版本。请先预览未转候选。':opportunity?'暂无版本。请先预览每周候选。':attainment?'暂无版本。请先预览校准建议。':ledger?'暂无版本。请先预览发运口径。':cleaning?'暂无版本。请先预览训练值。':linkage?'暂无版本。请先预览在途链差额。':lifecycle?'暂无版本。请先预览生命周期阶段。':sourcing?'暂无版本。请先预览外部供源建议。':independent?'暂无版本。请先预览独立需求。':orders?'暂无版本。请先预览订单未交量。':quality?'暂无版本。可在输入参数中预览覆盖率。':audit?'暂无版本。可在输入参数中核对来源动作。':comparison?'暂无版本。可在输入参数中复制基版并预览版本差。':submission?'暂无版本。可在输入参数中预览任务数。':templates?'暂无版本。可在输入参数中预览生效窗。':freeze?'暂无版本。可在输入参数中预览编辑权。':cycle?'暂无版本。可在输入参数中预览缓冲天数。':calendar?'暂无版本。可在输入参数中预览财月切片。':handover?'暂无版本。可在输入参数中预览交接。':demand?'暂无版本。可在输入参数中预览折算。':customer?'暂无版本。可在输入参数中预览客户计划节点。':channel?'暂无版本。可在输入参数中预览渠道归属。':'暂无版本。可在输入参数中预览需求日和配送仓。'),v.roles.includes('editor')?btn('新建候选',()=>selectPage(1)):null]
   const r=v.report
   if(v.partial&&[4,7].includes(page.value))return [h('p','当前身份仅可查询授权子户量')]
   if(page.value===4)return delivery(v)
   if(page.value>=5){
    const q=report.value
    return [
     page.value!==7?signals?orderFilter(largebidload?'筛选项目':boxload?'筛选SUBGEO':largebid?'筛选标段':opportunity?'筛选商机':attainment||ledger||cleaning?'筛选 SKU':linkage?'筛选订单行':lifecycle?'筛选产品':sourcing?'筛选来源编码':independent?'筛选来源行':'筛选订单号',filter.value,x=>filter.value=x):select(quality?'筛选主数据版':audit?'筛选对象':comparison?'筛选父版':submission?'筛选提报层级':templates?'筛选模板':freeze?'筛选版本类型':cycle?'筛选 BU':calendar?'筛选地点':handover?'筛选岗位':demand?'筛选计量属性':customer?'筛选集团':channel?'筛选渠道':'筛选 SKU',filter.value,choices,x=>{filter.value=x;offset.value=0;load()}):
      h('label',['上海截止时点',h('input',{type:'datetime-local',value:cutoff.value,onChange:(e:Event)=>{cutoff.value=value(e);load()}})]),
     (kind!=='sales')&&page.value!==7?h('label',[customer?'期间':'业务日',h('input',{type:customer?'month':'date',value:reportDay.value,onChange:(e:Event)=>{reportDay.value=value(e);offset.value=0;load()}})]):null,
     ...(signals&&page.value!==7?orderFields(orderReport.value):[]),
     ...(quality&&page.value!==7?qualityFields(qualityReport.value):[]),
     ...(audit&&page.value!==7?auditFields(auditReport.value):[]),
     ...(comparison&&page.value!==7?comparisonFields(comparisonReport.value):[]),
     ...(submission&&page.value!==7?submissionFields(submissionReport.value):[]),
     ...(templates&&page.value!==7?templateFields(templateReport.value):[]),
     ...(freeze&&page.value!==7?freezeFields(freezeReport.value):[]),
     ...(cycle&&page.value!==7?cycleFields(cycleReport.value):[]),
     ...(calendar&&page.value!==7?calendarFields(calReport.value):[]),
     ...(demand&&page.value!==7?keyFields(reportKeys.value):[]),
     q&&v.download?btn('导出全部筛选行',()=>run(download)):null,
     !q?h('p','尚未执行'):page.value===7?h('div',[
      h('h2','完成率 '+(q.rate==null?'无样本':q.rate+'%')),
      btn('待处理 '+(q.total-q.completed),()=>{focus.value='pending';page.value=4;load()},!q.total||!!cutoff.value),
      table(['任务','状态','更新时间'],(q.rows as unknown as Target[]).map(t=>[t.target,state[t.status],time(t.created)]))
     ]):h('div',[
      q.partial?h('h2','授权子户明细'):largebidload?h('div',[
        h('h2','挂起项目 '+(q.suspended_projects??'—')+' · 指定保留 '+(q.reserved_total??'未核实')),
        btn(exceptions.value?'返回全部明细':'仅看挂起',()=>{exceptions.value=!exceptions.value;offset.value=0;load()})]):boxload?h('div',[
        h('h2','层级交叉记录 '+(!q.total?'无样本':q.cross_level_count??'未核实')),
        h('p','CTO为控制总数时，已含MTM只作结构证据。点击暂存计量查看来源范围、映射版本和计量层。'),
        btn(exceptions.value?'返回全部明细':'仅看层级交叉',()=>{exceptions.value=!exceptions.value;offset.value=0;load()})]):
       page.value===5?h('div',[h('h2','合格率 '+(q.failure?'未完成':q.rate==null?'无样本':q.rate+'%')),
       btn('异常 '+(q.total-q.passed),()=>{page.value=2;offset.value=0;focus.value='errors';load()},q.total===q.passed)]):
              largebid?h('div',[
        h('h2','重叠转单数 '+(!q.total?'无样本':q.overlap_count??'未核实')),
        h('p','超量订单按订单号去重。点击未转候选查看分批转单、订单消耗及挂起原因。'),
        btn(exceptions.value?'返回全部明细':'仅看重叠转单',()=>{exceptions.value=!exceptions.value;offset.value=0;load()})]):
       opportunity?h('div',[
        h('h2','未分期余额 '+(!q.total?'无样本':q.unphased_total==null?'未核实':q.unphased_total+' 件')),
        h('p','按首交付周筛选商机，点击首周候选查看全部分期。已转订单及指定大单不参与普通候选。'),
        btn(exceptions.value?'返回全部明细':'仅看未分期',()=>{exceptions.value=!exceptions.value;offset.value=0;load()})]):
       attainment?h('div',[
        h('h2','有效兑现样本数 '+(!q.total?'无样本':q.valid_samples??'未核实')),
        h('p','样本数按筛选范围统计。兑现率沿用核验版中同一客户、SKU 和提前期的关账合计。'),
        btn(exceptions.value?'返回全部明细':'仅看有效样本',()=>{exceptions.value=!exceptions.value;offset.value=0;load()})]):
       ledger?h('div',[
        h('h2','信号缺报率 '+(!q.total?'无样本':q.missing_rate==null?'未核实':q.missing_rate+'%（'+q.missing_count+'/'+q.expected_count+'）')),
        h('p','模拟口径 · 按有发运的渠道、SKU、来源和日期组合计数，售出或激活缺失即缺报。'),
        q.flows?h('p','发运 '+(q.flows.shipped_qty??'—')+'　售出 '+(q.flows.sold_qty??'—')+'　激活 '+(q.flows.activated_qty??'—')+'　订单 '+(q.flows.ordered_qty??'—')):null,
        q.closing_inventory?.length?h('details',[h('summary','期末库存（按渠道、SKU 和来源取最新时点）'),
         table(['渠道','SKU','来源','库存','库存时点','引用'],q.closing_inventory.map(x=>[x.channel_code,x.sku_code,x.feed_code,x.inventory_qty,x.inventory_at,x.source_ref]))]):null,
        btn(exceptions.value?'返回全部明细':'仅看缺报',()=>{exceptions.value=!exceptions.value;offset.value=0;load()})]):
       cleaning?h('div',[h('h2','缺货修补占比 '+(!q.total?'无样本':q.repair_rate==null?'未核实':q.repair_rate+'%')),
        btn(exceptions.value?'返回全部明细':'仅看修补',()=>{exceptions.value=!exceptions.value;offset.value=0;load()})]):
       linkage?h('div',[h('h2','未关联流水数 '+(!q.total?'无样本':q.unlinked_count??'未核实')),
        btn(exceptions.value?'返回全部明细':'仅看未关联',()=>{exceptions.value=!exceptions.value;offset.value=0;load()})]):
       lifecycle?h('div',[h('h2','生命周期倒置数 '+(!q.total?'无样本':q.inverted_count??'未核实')),
        btn(exceptions.value?'返回全部明细':'仅看倒置',()=>{exceptions.value=!exceptions.value;offset.value=0;load()})]):
       sourcing?h('div',[h('h2','建议路径失效率 '+(!q.total?'无样本':q.invalid_rate==null?'未核实':q.invalid_rate+'%')),
        btn(exceptions.value?'返回全部明细':'仅看无效路径',()=>{exceptions.value=!exceptions.value;offset.value=0;load()})]):
       independent?h('div',[h('h2','派生行拒收数 '+(q.derived_count??'未核实')),
        btn(exceptions.value?'返回全部明细':'仅看派生拒收',()=>{exceptions.value=!exceptions.value;offset.value=0;load()})]):
       orders?h('div',[h('h2','未交为负行数 '+(q.negative_count??'无样本')),
        btn(exceptions.value?'返回全部明细':'仅看负未交',()=>{exceptions.value=!exceptions.value;offset.value=0;load()})]):
       quality?h('div',[h('h2','缺失映射键数 '+(q.missing_count??'未核实')),
        btn(exceptions.value?'返回全部明细':'仅看缺失映射',()=>{exceptions.value=!exceptions.value;offset.value=0;load()})]):
       audit?h('div',[h('h2','缺少前值记录数 '+(q.missing_count??'未核实')),
        btn(exceptions.value?'返回全部明细':'仅看缺少前值',()=>{exceptions.value=!exceptions.value;offset.value=0;load()})]):
       comparison?h('div',[h('h2','继承行数 '+(q.inherited_count??'未核实')),
        btn(exceptions.value?'返回全部明细':'仅看继承行',()=>{exceptions.value=!exceptions.value;offset.value=0;load()})]):
       submission?h('div',[h('h2','筛选任务数 '+(q.task_count??'未核实')+'　主报范围重叠数 '+(q.overlap_count??'未核实')),
        btn(exceptions.value?'返回全部明细':'仅看主报重叠',()=>{exceptions.value=!exceptions.value;offset.value=0;load()})]):
       templates?h('div',[h('h2','覆写冲突数 '+(q.override_conflicts??'未核实')),
        btn(exceptions.value?'返回全部明细':'仅看覆写冲突',()=>{exceptions.value=!exceptions.value;offset.value=0;load()})]):
       freeze?h('div',[h('h2','跨窗受限格数 '+(q.restricted_count??'未核实')),
        btn(exceptions.value?'返回全部明细':'仅看受限格',()=>{exceptions.value=!exceptions.value;offset.value=0;load()})]):
       cycle?h('div',[h('h2','逾期节点数 '+(q.overdue_count??'未核实')),
        h('p','统计时点 '+(q.as_at||'—')+'　逾期包括未提交和晚到申报。'),
        btn(overdue.value?'返回全部明细':'仅看逾期',()=>{overdue.value=!overdue.value;exceptions.value=false;offset.value=0;load()}),
        btn(exceptions.value?'返回全部明细':'晚到例外队列',()=>{exceptions.value=!exceptions.value;overdue.value=false;offset.value=0;load()})]):
       calendar?h('div',[h('h2','跨月未分配天数 '+(q.unassigned_days??'未核实')),
        btn(exceptions.value?'返回全部明细':'仅看未分配',()=>{exceptions.value=!exceptions.value;offset.value=0;load()},!exceptions.value&&!q.unassigned_days)]):
       handover?h('div',[h('h2','孤立待办数 '+(q.orphan_count??'未核实')),
        btn(exceptions.value?'返回全部明细':'仅看孤立待办',()=>{exceptions.value=!exceptions.value;offset.value=0;load()},!exceptions.value&&!q.orphan_count)]):
       demand?h('div',[h('h2','未识别类型数 '+(q.unknown_count??'未核实')),
        btn(exceptions.value?'返回全部明细':'仅看未识别',()=>{exceptions.value=!exceptions.value;offset.value=0;load()},!exceptions.value&&!q.unknown_count)]):
       customer?h('div',[h('h2','跨集团冲突数 '+(q.conflicts??'未核实')),
        btn(exceptions.value?'返回全部明细':'仅看冲突',()=>{exceptions.value=!exceptions.value;offset.value=0;load()},!exceptions.value&&!q.conflicts)]):
       channel?h('div',[h('h2','未归属小票数 '+(q.unassigned??'未核实')),
        btn(exceptions.value?'返回全部明细':'仅看未归属',()=>{exceptions.value=!exceptions.value;offset.value=0;load()},!exceptions.value&&!q.unassigned)]):
       h('h2','区域禁售命中数 '+(q.banned??'未核实')),
      customer&&page.value===6&&q.groups?.length?table(['集团','期间','覆盖户数',q.partial?'授权子户量':'集团合计'],
       q.groups.map(g=>[g.group_id,g.period,g.coverage??'未核实',g.quantity==null?'未核实':g.quantity+' '+g.unit])):null,
      ...rows(v,q.rows,q.total)
     ])
    ]
   }
   const editable=v.roles.includes('editor')
   return [
    page.value===0?h('div',[
     signals?orderFilter(largebidload?'筛选项目':boxload?'筛选SUBGEO':largebid?'标段筛选':opportunity?'商机筛选':attainment||ledger||cleaning?'SKU 筛选':linkage?'订单行筛选':lifecycle?'产品筛选':sourcing?'来源编码筛选':independent?'来源行筛选':'订单号筛选',querySku.value,x=>querySku.value=x):select(quality?'主数据版筛选':audit?'对象筛选':comparison?'父版筛选':submission?'提报层级筛选':templates?'模板筛选':freeze?'版本类型筛选':cycle?'BU 筛选':calendar?'地点筛选':handover?'岗位筛选':demand?'计量属性筛选':customer?'集团筛选':channel?'渠道筛选':'产品筛选',querySku.value,choices,x=>{querySku.value=x;offset.value=0;load()}),
     (customer||channel)?h('label',[customer?'售达方':'交易行',h('input',{value:transaction.value,onChange:(e:Event)=>{transaction.value=value(e);offset.value=0;load()}})]):null,
     ...(signals?orderFields(orderQuery.value):[]),
     ...(quality?qualityFields(qualityQuery.value):[]),
     ...(audit?auditFields(auditQuery.value):[]),
     ...(comparison?comparisonFields(comparisonQuery.value):[]),
     ...(submission?submissionFields(submissionQuery.value):[]),
     ...(templates?templateFields(templateQuery.value):[]),
     ...(freeze?freezeFields(freezeQuery.value):[]),
     ...(cycle?cycleFields(cycleQuery.value):[]),
     ...(calendar?calendarFields(calQuery.value):[]),
     ...(demand?keyFields(queryKeys.value):[]),
     h('label',[customer?'目标日':signals||channel||demand||handover||calendar||cycle||freeze||templates||submission||comparison||audit||quality?'业务日':'当地需求日',h('input',{type:'date',value:day.value,onChange:(e:Event)=>{day.value=value(e);offset.value=0;load()}})])
    ]):null,
    submission&&r?.escalations?.length?h('p',{class:'warning'},'已升级至 '+labels[r.escalations[0].target]+' · '+r.escalations.length+' 项职责异常，请修正后重新核验'):null,
    (submission||templates||freeze)&&r?.impact?h('p','受影响提报单元 / 冻结批次　'+(r.impact.map(i=>i.unit+' / '+i.batch).join('，')||'无变化')):null,
    ...(page.value===3?review(v):[]),
    page.value===2&&editable&&['DRAFT','READY'].includes(v.state)?btn('开始核验',()=>execute('checks'),!v.valid):null,
    page.value===2&&editable&&v.state==='READY'?btn('提交复核',()=>execute('submit',{report_id:v.report_id}),!v.valid):null,
    r?h('p','受检 '+r.checked+' 行　·　合格 '+r.passed+'　·　异常 '+r.errors+'　·　同值去重 '+(r.duplicates??0)+'　·　'+(r.failure?.code??'DEMO-01')):null,
    ...(r?rows(v,focus.value==='errors'?r.rows.filter(x=>x.code):r.rows,v.total):[
     h('p',v.state==='CHECKING'?'核验中，请稍候':'尚未执行核验'),
     largebidload?table(['引用','业务日','项目','指定厂','交付批次','大单总量','厂名','已含共识'],v.lines.map(x=>[x.source_ref,x.business_date,x.project_id,x.plant_code,x.delivery_batch,x.largebid_total,x.plant_name,x.included_consensus])):
     largebid?table(['引用','业务日','标段','项目','转单行','项目预测','已转订单','取消项目量','修订'],v.lines.map(x=>[x.source_ref,x.business_date,x.bid_id,x.project_id,x.conversion_line,x.forecast_qty,x.converted_qty,x.cancel_qty,x.change_seq])):
     boxload?table(['引用','业务日','SUBGEO','产品对象','期间','CTO总量','MTM构成','计量层'],v.lines.map(x=>[x.source_ref,x.business_date,x.subgeo,x.object_code,x.forecast_period,x.cto_qty,x.mtm_qty,x.product_level])):
     opportunity?table(['引用','业务日','商机','产品','首交付周','商机余量','赢率','交付周数','修订'],v.lines.map(x=>[x.source_ref,x.business_date,x.opportunity_id,x.product_code,x.delivery_week,x.remaining_qty,x.win_rate,x.week_count,x.change_seq])):
     attainment?table(['引用','业务日','客户','SKU','目标期','提前期','到期原报','对应出货','下期原报','修订'],v.lines.map(x=>[x.source_ref,x.business_date,x.customer_code,x.sku_code,x.target_period,x.lead_time,x.due_qty,x.shipped_qty,x.next_qty,x.change_seq])):
     ledger?table(['引用','业务日','渠道','SKU','来源','信号日期','发运','售出','激活','修订'],v.lines.map(x=>[x.source_ref,x.business_date,x.channel_code,x.sku_code,x.feed_code,x.signal_day,x.shipped_qty,x.sold_qty,x.activated_qty,x.change_seq])):
     cleaning?table(['引用','业务日','SKU','地点','历史日','原始量','缺货标志','同类日中位数','修订'],v.lines.map(x=>[x.source_ref,x.business_date,x.sku_code,x.site_code,x.history_day,x.raw_qty,x.stockout_flag,x.median_qty,x.change_seq])):
     linkage?table(['引用','业务日','订单行','发运行','零售流水','接单量','发运量','POS量','修订'],v.lines.map(x=>[x.source_ref,x.business_date,x.order_line,x.shipment_line,x.pos_ref,x.ordered_qty,x.shipped_qty,x.pos_qty,x.change_seq])):
     lifecycle?table(['引用','业务日','产品','区域','节点','上市','截止','判定','批准','替代','修订'],v.lines.map(x=>[x.source_ref,x.business_date,x.product_code,x.region_code,x.lifecycle_node,x.launch_date,x.end_date,x.evaluation_date,x.approval_status,x.replacement_product,x.change_seq])):
     sourcing?table(['引用','业务日','来源','产品','候选厂','期间','工厂','建议','可供','修订'],v.lines.map(x=>[x.source_ref,x.business_date,x.source_code,x.product_code,x.candidate_plant,x.supply_period,x.plant,x.source_hint,x.available_qty,x.change_seq])):
     independent?table(['来源','业务日','来源行','产品','客户','周','原版','新版','派生','修订'],v.lines.map(x=>[x.source_ref,x.business_date,x.source_line,x.product_code,x.customer_code,x.demand_week,x.old_qty,x.new_qty,x.derived,x.change_seq])):
     orders?table(['来源','业务日','订单','行','交付批次','订购','发运','取消'],v.lines.map(x=>[x.source_ref,x.business_date,x.order_no,x.line_no,x.delivery_batch,x.ordered_qty,x.shipped_qty,x.cancelled_qty])):
     quality?table(['来源','主数据版','对象','有效期','应覆盖','唯一有效','缺失'],v.lines.map(x=>[x.source_ref,x.master_version,x.object_id,x.validity,x.expected,x.unique_valid,x.missing])):
     audit?table(['来源','对象','修订','请求号','修改前','修改后'],v.lines.map(x=>[x.source_ref,x.object_id,x.revision,x.request_no,x.before_value||'—',x.after_value])):
     comparison?table(['引用','父版编号','范围','叶键','基版量','派生量','比较方式'],v.lines.map(x=>[x.source_ref,x.parent_version,x.range_id,x.leaf_key,x.base_qty||'—',x.derived_qty||'—',x.relation])):
     submission?table(['引用','周期','责任范围','计划层','提报层级','下属配置数'],v.lines.map(x=>[x.source_ref,x.cycle_id,x.responsibility,x.plan_level,x.submit_level,x.child_count])):
     templates?table(['引用','BU','模板','规则项','默认窗','BU覆盖','品类覆盖'],v.lines.map(x=>[x.source_ref,x.bu,x.template_id,x.rule_item,x.default_window,x.bu_window,x.category_window])):
     freeze?table(['引用','版本类型','目标桶','角色','桶序','冻结桶数','申请人'],v.lines.map(x=>[x.source_ref,x.version_type,x.bucket,x.role,x.ordinal,x.frozen,x.applicant])):
     cycle?table(['引用','BU','周期','环节','申报截止','锁版','评审'],v.lines.map(x=>[x.source_ref,x.bu,x.cycle_id,x.stage,x.cutoff,x.lock,x.review])):
     calendar?table(['引用','BU','地点','制造周','首财月','甲月工作日','乙月工作日','周量'],v.lines.map(x=>[x.source_ref,x.bu,x.location,x.mfg_week,x.fiscal_month,x.days_a,x.days_b,x.week_qty])):
     handover?table(['引用','人员','岗位','范围','原岗','接任','交接时间'],v.lines.map(x=>[x.source_ref,x.person,x.post,x.data_scope,x.outgoing,x.successor,x.handover_at])):
     demand?table(['引用','业务日','来源','类型','单位','原量','系数','属性'],v.lines.map(x=>[x.source_ref,x.business_date,x.origin,x.demand_type,x.unit,x.quantity,x.units_per_box,x.included?'已含增量':x.measure_kind])):
     customer?table(['来源','售达方','集团','目标日','子户甲','子户乙','集团目标'],v.lines.map(x=>[x.source_ref,x.sold_to_id,x.group_id,x.business_date,x.child_a,x.child_b,x.group_target||'—'])):
     channel?table(['来源','交易行','业务日','门店','交易类型','渠道'],v.lines.map(x=>[x.source_ref,x.transaction_line,x.business_date,x.store_id,x.transaction_type,x.channel_id||'按门店匹配'])):
     table(['来源','区域','产品','首销日','需求日','配送仓'],v.lines.map(x=>[x.source_ref,x.sales_region,x.sku_code,x.launch_date,x.demand_date,x.dc]))])
   ]
  }
  onMounted(()=>{
   load(true)
   refresh=window.setInterval(()=>{if(!busy.value&&!pending.value&&(participant()||page.value===7&&!cutoff.value))load()},60000)
  })
  onUnmounted(()=>{seq++;clearTimeout(timer);clearInterval(refresh)})
  return ()=>h('section',{class:'sales'},[
   h('header',feature+'　 /　 MBG-DEMO　 /　 本地模拟'),
   h('h1',largebidload?'Large-Bid 指定厂装载':boxload?'Box Forecast整机装载':largebid?'大单转预测及转单追踪':opportunity?'CRM商机加权与交付分期':attainment?'客户预测与兑现率':ledger?'多信号账本':cleaning?'历史清洗与缺货标识':linkage?'订单、出货与 POS 关联':lifecycle?'生命周期接入':sourcing?'外部供源信号接入':independent?'独立需求导入':orders?'订单与出货接入':quality?'计划主数据校验':audit?'业务审计与追溯':comparison?'版本复制与比较':submission?'预测流程与提报层级':templates?'BU流程与策略模板':freeze?'版本与冻结策略':cycle?'周月节奏与截止日':calendar?'BU日历与部分周映射':handover?'岗位授权与交接':demand?'需求类型与计量属性':customer?'客户层级与计划范围':channel?'渠道归属映射':'区域与可售范围'),
   select('演示身份',actor.value,Object.entries(personas),x=>{actor.value=x;resetScope()}),
   regions.value.length?select('销售区',region,options(regions.value),x=>{if(!leave()){load();return}region=x;resetScope()}):null,
   view.value?.versions.length?select('版本',version.value,view.value.versions.map(v=>[v.id,v.id.slice(0,8)+' · r'+v.rev+' · '+state[v.state]]),
    x=>{if(!leave()){load();return}version.value=x;offset.value=0;load(true)}):null,
   btn('刷新',()=>{preview.value=undefined;load()}),
   participant()?h('div',[
    select('待办岗位',inboxPost.value,choices.slice(1),x=>{inboxPost.value=x;load()}),
    inbox.value?h('article',{class:'proof'},[
     h('header',inbox.value.post+' · 客户范围 '+inbox.value.data_scope),
     ...inbox.value.tasks!.map(t=>h('p',t.kind+'待办 '+t.id+'　截止 '+t.due))
    ]):null
   ]):h('nav',pageLabels.map((t,i)=>h('button',{'aria-pressed':page.value===i,disabled:busy.value,onClick:()=>selectPage(i)},'P0'+(i+1)+' '+t))),
   h('p',{role:'status'},pending.value?'加载中…':message.value),
   view.value?.id&&!view.value.valid?h('p',{class:'warning'},comparison?'父版已撤销或快照已失效。派生版保留，请选择有效来源重新核验并确认。':submission?'周期或责任范围已失效，新任务待修复。请更换来源并重新核验，历史模板仍可查看。':'来源已失效，保留原版供历史核查，请重新核验'):null,
   quality&&view.value?.metrics&&view.value.report?.blocked?h('p',{class:'warning'},'当前范围阻断发布。确认工单仅用于交办和复测。'):null,
   ...(view.value&&(!pending.value||page.value>=5)?body(view.value):[])
  ])
 }
})
}
