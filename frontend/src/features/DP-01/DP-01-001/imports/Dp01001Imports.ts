import {defineComponent,h,ref,onMounted,onUnmounted} from 'vue'
import './Dp01001Imports.css'
type Draft={id:number;code:string;source_ref:string;rev:number;model:string}
type Segment={sku:string;valid_from:string;valid_to:string;mtm:string;reason?:string}
type Issue={code:string;rows:number[];field:string;raw:string;advice:string;sku:string;start:string;end:string}
type Report={warnings:{code:string;skus:string[];profile:string}[];count:number|null;skus:number;passed:number;metrics:{total:number;unique:number;duplicate:number;missing:number}|null;
 issues:Issue[];changes:{kind:string;before?:Segment;after?:Segment}[]}
type Batch={id:string;draft_id:number;base_rev:number;status:string;bytes:number;filename:string;digest:string;expires_at:string;
 report?:Report;receipt?:{rows:number;rev:number}}
const labels:Record<string,string>={RECEIVED:'已接收',CHECKING:'预检中',REJECTED:'预检未通过',READY:'待确认入版',APPLIED:'已入版',EXPIRED:'预检已失效'}
const base='/api/dp/v1/'
const value=(e:Event)=>(e.target as HTMLInputElement).value
const describe=(p?:Segment)=>p?[p.sku,p.mtm,p.valid_from+' → '+p.valid_to,p.reason].filter(Boolean).join(' · '):'—'
const header='sku_code,mtm_code,valid_from,valid_to,reason'
export const Imports=defineComponent({
 setup(){
  const d=ref<Draft>(),file=ref<File>(),batch=ref<Batch>(),busy=ref(false),message=ref(''),progress=ref(0)
  const id=ref(''),row=ref(''),code=ref(''),page=ref(0),diffPage=ref(0),confirming=ref(false)
  const ack=ref(false)
  let uploadKey=crypto.randomUUID(),timer=0,seq=0
  function cancel(){seq++;clearTimeout(timer);confirming.value=false}
  function clear(){cancel();ack.value=false;batch.value=undefined;row.value='';code.value='';page.value=diffPage.value=0;message.value=''}
  onUnmounted(cancel)
  async function request<T>(url:string,options:RequestInit={}):Promise<T>{
   const res=await fetch(base+url,{cache:'no-store',signal:AbortSignal.timeout(15000),...options})
   const data=await res.json()
   if(!res.ok)throw Error(data.detail?.code||'查询失败，请检查批次号及权限')
   return data
  }
  async function reload(){
   d.value=await request<Draft>('mapping-draft?scope_id=MBG-DEMO')
  }
  async function poll(batchId:string){
   const ticket=++seq
   clearTimeout(timer)
   try{
    const b=await request<Batch>('batches/'+encodeURIComponent(batchId))
    if(ticket!==seq)return
    batch.value=b;id.value=b.id
    sessionStorage.setItem('dp.import',b.id)
    if(['RECEIVED','CHECKING'].includes(b.status))timer=window.setTimeout(()=>poll(batchId),700)
    else if(b.status==='READY')timer=window.setTimeout(()=>poll(batchId),30000)
    else if(b.status==='APPLIED'||b.status==='EXPIRED')await reload()
   }catch(e){if(ticket===seq)message.value=String(e)+'，可按批次号重查'}
  }
  onMounted(async()=>{
   const focus=sessionStorage.getItem('dp.issue')
   if(focus){
    sessionStorage.removeItem('dp.issue')
    const issue=JSON.parse(focus)
    row.value=String(issue.row);code.value=issue.code
    await poll(issue.id)
   }
   try{await reload();if(!focus){id.value=sessionStorage.getItem('dp.import')||'';if(id.value)await poll(id.value)}}
   catch{if(focus&&batch.value)return;message.value='草稿加载失败，请检查编辑权限并刷新'}
  })
  function choose(e:Event){
   clear();file.value=undefined;id.value='';progress.value=0;uploadKey=crypto.randomUUID()
   const f=(e.target as HTMLInputElement).files?.[0]
   if(!f)return
   if(!/\.csv$/i.test(f.name)||f.size>10485760||!f.size){message.value='请选择非空 CSV，最大 10 MiB';return}
   file.value=f
  }
  async function upload(){
   const f=file.value,v=d.value
   if(!v||!f||busy.value)return
   clear();busy.value=true
   try{
    const line=(await f.slice(0,256).text()).split(/\r?\n/)[0]
    if(line!==header)throw Error('首行应为 '+header)
    const args=new URLSearchParams({scope_id:v.model,template:'MAP-V1',mode:'replace',filename:f.name})
    const result=await new Promise<{id:string}>((resolve,reject)=>{
     const xhr=new XMLHttpRequest()
     xhr.open('POST',base+'versions/'+v.id+'/imports?'+args)
     xhr.setRequestHeader('Content-Type','text/csv')
     xhr.setRequestHeader('Idempotency-Key',uploadKey)
     xhr.setRequestHeader('If-Match',String(v.rev))
     xhr.timeout=60000;xhr.responseType='json'
     xhr.upload.onprogress=e=>{if(e.lengthComputable)progress.value=Math.round(100*e.loaded/e.total)}
     xhr.onload=()=>xhr.status===202?resolve(xhr.response):reject(Error(xhr.response?.detail?.code||'上传失败'))
     xhr.onerror=xhr.ontimeout=()=>reject(Error('连接中断，可重试原请求'))
     xhr.send(f)
    })
    uploadKey=crypto.randomUUID();await poll(result.id)
   }catch(e){message.value=String(e);if(message.value.includes('E107')){await reload();message.value+='，版本已更新，请重新预检'}}
   finally{busy.value=false}
  }
  async function apply(){
   const b=batch.value
   if(!b||busy.value||b.status!=='READY'||!confirming.value)return
   cancel();busy.value=true;message.value=''
   try{
    const latest=await request<Batch>('batches/'+b.id)
    if(latest.status==='READY'){
     await request('versions/'+b.draft_id+'/imports/'+b.id+'/apply',{method:'POST',
      headers:{'Content-Type':'application/json','If-Match':String(b.base_rev),'Idempotency-Key':'apply-'+b.id},
      body:JSON.stringify({digest:b.digest,confirm:true,acknowledge_w201:ack.value})})
    }
   }catch(e){message.value=String(e)+'，请核对批次状态'}
   finally{await poll(b.id);busy.value=false}
  }
  function button(name:string,fn:()=>void,disabled=false){
   return h('button',{disabled:busy.value||disabled,onClick:fn},name)
  }
  function pages(p:typeof page,n:number){
   return n>20?h('div',[button('上一页',()=>p.value--,p.value===0),' '+(p.value+1)+' / '+Math.ceil(n/20)+' ',button('下一页',()=>p.value++,20*(p.value+1)>=n)]):null
  }
  function report(b:Batch,r:Report){
   const m=r.metrics
   const filtered=r.issues.filter(i=>(!code.value||i.code===code.value)&&(!row.value||i.rows.includes(Number(row.value))))
   const changes=r.changes
   return [
    h('h2','全范围预检结果'),
    h('p','数据行 '+(r.count??'未知')+'　通过行 '+r.passed+'　SKU '+r.skus+'　错误组 '+r.issues.length),
    m?.total?h('div',{class:'metrics'},[
      ['唯一覆盖',m.unique+' / '+m.total],['覆盖率',(100*m.unique/m.total).toFixed(2)+'%'],
      ['重复 SKU 日',String(m.duplicate)],['缺失 SKU 日',String(m.missing)]
    ].map(([title,val])=>h('div',[title,h('strong',val)]))):h('p','检查未完成'),
    ...r.warnings.map(w=>h('p',w.code+' · '+w.skus.join('、')+' 配置相同（'+w.profile+'），仍按独立 SKU 处理。')),
    r.issues.length?h('div',[
     h('select',{'aria-label':'业务码',value:code.value,onChange:(e:Event)=>{code.value=value(e);page.value=0}},
      [h('option',{value:''},'全部业务码'),...Array.from(new Set(r.issues.map(i=>i.code))).map(x=>h('option',{value:x},x))]),
     h('input',{type:'number',min:1,placeholder:'按文件行号筛选',value:row.value,onInput:(e:Event)=>{row.value=value(e);page.value=0}}),
     h('a',{href:base+'batches/'+b.id+'/errors.csv',download:true},'下载错误 CSV'),
     ...filtered.slice(page.value*20,page.value*20+20).map(x=>h('details',{open:true},[
       h('summary',[x.code,x.sku,x.rows.length?'第 '+x.rows.join('、')+' 行':'缺失记录',x.field].join(' · ')),
       h('p',x.start?x.start+' 至 '+x.end+'（不含）　'+x.advice:x.advice),h('pre',x.raw)])),
     pages(page,filtered.length)
    ]):null,
    h('h2','完整替换差异'),
    h('p',['新增','修改','删除'].map(k=>k+' '+changes.filter(x=>x.kind===k).length).join('　')+'　按 SKU 和起日匹配，止日不含当天'),
    r.issues.length?h('p','差异仅供排查，未通过的文件不能入版。'):null,
    ...changes.slice(diffPage.value*20,diffPage.value*20+20).map(x=>h('div',{class:'diff'},[
     h('b',x.kind),h('div',[h('div','原　'+describe(x.before)),h('div','新　'+describe(x.after))])])),
    pages(diffPage,changes.length),
    b.status==='READY'?h('div',{class:'confirm'},[
     h('p','预检有效至 '+new Date(b.expires_at).toLocaleString()+'。将替换整版主路径，保留替代关系。'),
     r.warnings.length?h('label',{style:'display:block'},[h('input',{type:'checkbox',checked:ack.value,disabled:busy.value,
      onChange:(e:Event)=>{ack.value=(e.target as HTMLInputElement).checked;confirming.value=false}}),'已核对同配置料号，确认保留各 SKU 身份']):null,
     confirming.value?h('div',[h('strong','确认替换修订 '+b.base_rev+' 的全部主路径？ '),
       button('确认整批入版',apply),button('取消',()=>confirming.value=false)]):
       button('完整替换入版',()=>confirming.value=true,r.warnings.length>0&&!ack.value)
    ]):null,
    b.receipt?h('p',{class:'confirm'},'已写入 '+b.receipt.rows+' 行 · 新修订 '+b.receipt.rev):null
   ]
  }
  return ()=>h('section',{class:'imports'},[
   h('header','DP-01-001　/　P03　/　本地演示'),h('h1','文件预检与入版'),
   d.value?h('p',[d.value.model,d.value.code,d.value.source_ref,'修订 '+d.value.rev,'MAP-V1 · 完整替换'].join('　')):null,
   h('div',{class:'drop'},[
    h('label',['UTF-8 CSV　最多 10 MiB / 50,000 行',h('input',{type:'file',accept:'.csv',disabled:busy.value,onChange:choose})]),
    h('code',header),file.value?h('p',file.value.name+' · '+file.value.size+' 字节'):null,
    button('上传并预检',upload,!file.value||!d.value),
    busy.value?h('progress',{value:progress.value,max:100}):null]),
   h('div',{class:'lookup'},[h('input',{placeholder:'输入批次号恢复预检',value:id.value,disabled:busy.value,onInput:(e:Event)=>{clear();id.value=value(e)}}),
     button('查找批次',()=>{clear();poll(id.value.trim())},!id.value.trim())]),
   h('p',{role:'alert'},message.value),
   batch.value?h('div',[h('strong',{role:'status'},labels[batch.value.status]),
    h('p',batch.value.filename+' · '+batch.value.bytes+' 字节 · 预检修订 '+batch.value.base_rev),
    ...(batch.value.report?report(batch.value,batch.value.report):[])]):null
  ])
 }
})
