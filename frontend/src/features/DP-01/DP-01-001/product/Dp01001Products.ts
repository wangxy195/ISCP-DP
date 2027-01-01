import {defineComponent,h,onMounted,onUnmounted,ref} from 'vue'
import './Dp01001Products.css'

type Version={id:number;version_code:string;snapshot_id:string;window_from:string;window_to:string;is_current:boolean}
type Leaf={sku:string;family:string;model_code:string;mtm:string;valid_from:string;valid_to:string;plannable:boolean;color:string|null;memory:string|null;storage:string|null}
type Item=Leaf|{node:string}
const value=(event:Event)=>(event.target as HTMLInputElement).value
const today=()=>new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Shanghai'}).format(new Date())

export const Products=defineComponent({
 setup(){
  const scopes=ref<string[]>([]),scope=ref(''),versions=ref<Version[]>([]),version=ref<Version>()
  const day=ref(today()),query=ref(''),parent=ref<string[]>([]),items=ref<Item[]>([]),leaf=ref<Leaf>()
  const message=ref(''),busy=ref(false)
  let serial=0,controller:AbortController|undefined
  async function load(level:'all'|'scope'|'tree'='tree'){
   const id=++serial
   controller?.abort()
   controller=new AbortController()
   const signal=AbortSignal.any([controller.signal,AbortSignal.timeout(7000)])
   async function get<T>(path:string):Promise<T[]>{
    const r=await fetch('/api/dp/v1/'+path,{signal,cache:'no-store'})
    if(!r.ok)throw Error(r.status===404?'当前范围不可用':r.status===409?'归属冲突，请联系主数据管理员':'查询失败，请重试')
    const data=await r.json()
    if(id!==serial)throw Error('stale')
    return data.items
   }
   leaf.value=undefined;items.value=[];message.value='';busy.value=true
   if(level!=='tree'){versions.value=[];version.value=undefined;parent.value=[];query.value=''}
   try{
    if(level==='all'){
     scopes.value=await get<string>('product-scopes')
     const previous=sessionStorage.getItem('dp.read.scope')||''
     scope.value=scopes.value.includes(previous)?previous:scopes.value[0]||''
    }
    if(!scope.value){message.value='暂无授权范围';return}
    const args=new URLSearchParams({scope_id:scope.value})
    if(level!=='tree'){
     versions.value=await get<Version>('versions?'+args)
     version.value=versions.value.find(v=>v.is_current)
    }
    const v=version.value
    if(!v){message.value='暂无当前发布版，请联系授权管理员创建首版';return}
    if(!day.value||day.value<v.window_from||day.value>=v.window_to){
     message.value='请在版本有效期内重新选择业务日';return
    }
    args.set('as_of',day.value);args.set('q',query.value.trim());args.set('parent_id',parent.value.join('/'))
    const found=await get<Item>('versions/'+v.id+'/tree?'+args)
    if(id!==serial)return
    items.value=found
    if(!found.length)message.value='未找到匹配的产品'
    if(found.length===1&&'sku' in found[0])leaf.value=found[0]
   }catch(e){if(id===serial)message.value=e instanceof Error&&['当前范围不可用','归属冲突，请联系主数据管理员','查询失败，请重试'].includes(e.message)?e.message:'连接失败，请重试'}
   finally{if(id===serial)busy.value=false}
  }
  onMounted(()=>load('all'))
  onUnmounted(()=>{serial++;controller?.abort()})
  function restart(){parent.value=[];load()}
  function dateChange(s:string){day.value=s;restart()}
  function clear(){query.value='';restart()}
  function drill(parts:string[]){query.value='';parent.value=parts;load()}
  const action=(name:string,click:()=>void)=>h('button',{type:'button',onClick:click},name)
  const field=(name:string,control:ReturnType<typeof h>)=>h('label',[name,control])
  function details(p:Leaf){
   return h('article',{'data-sku':p.sku},[
    h('div',{class:'sku'},[h('strong',p.sku),h('span',p.plannable?'可计划':'不可计划')]),
    h('p',{class:'path'},[p.family,p.model_code,p.mtm,p.sku].join('  ›  ')),
    h('dl',Object.entries({'有效期':p.valid_from+' 至 '+p.valid_to+'（不含）','来源快照':version.value?.snapshot_id,
      '颜色':p.color,'内存':p.memory,'存储':p.storage}).flatMap(([k,v])=>[h('dt',k),h('dd',v||'未提供')]))
   ])
  }
  return ()=>h('section',{class:'products'},[
    h('header','DP-01-001    /    配置中心    /    只读'),
    h('h1','产品层级与配置映射'),
    h('form',{onSubmit:(e:Event)=>{e.preventDefault();restart()}},[
     field('计划范围',h('select',{id:'scope',value:scope.value,onChange:(e:Event)=>{
      scope.value=value(e);sessionStorage.setItem('dp.read.scope',scope.value);load('scope')
     }},scopes.value.map(s=>h('option',{value:s},s)))),
     field('映射版本',h('select',{id:'version',value:version.value?.id??'',onChange:(e:Event)=>{
      version.value=versions.value.find(v=>String(v.id)===value(e));restart()
     }},versions.value.map(v=>h('option',{value:v.id},v.version_code+(v.is_current?' · 当前发布':' · 历史只读'))))),
     field('业务日',h('input',{id:'day',type:'date',required:true,value:day.value,onChange:(e:Event)=>dateChange(value(e))})),
     field('产品编码',h('input',{type:'search',placeholder:'SKU、系列、机型或 MTM',value:query.value,maxlength:64,
      onInput:(e:Event)=>{query.value=value(e);serial++;controller?.abort();busy.value=false;leaf.value=undefined;items.value=[];message.value='请点击查询'}})),
     h('button',{type:'submit'},'查询')
    ]),
    version.value?h('div',{class:'window'},[
     version.value.snapshot_id+'   ·   '+version.value.window_from+' 至 '+version.value.window_to+'（不含）',
     ...['2027-03-31','2027-04-01'].filter(d=>d>=version.value!.window_from&&d<version.value!.window_to)
       .map(d=>action(d,()=>dateChange(d)))
    ]):null,
    h('div',{class:'columns'},[
     h('aside',[
      h('div',{class:'crumb'},[action('全部产品',clear),...parent.value.map((p,i)=>action(p,()=>drill(parent.value.slice(0,i+1))))]),
      h('p',{role:'status'},busy.value?'查询中…':message.value|| (items.value.length===50?'仅显示前 50 项，请缩小范围':query.value?'匹配结果':['系列','机型','MTM','SKU'][parent.value.length])),
      ...items.value.map(x=>'node' in x?action(x.node+'  ›',()=>drill([...parent.value,x.node])):action(x.sku+' · '+x.mtm,()=>leaf.value=x)),
      message.value?action('重新加载',()=>load(!scopes.value.length?'all':!version.value?'scope':'tree')):null,
      query.value?action('清除筛选',clear):null
     ]),
     leaf.value?details(leaf.value):h('article',[h('h2','配置详情'),h('p','按层级展开或搜索 SKU，查看业务日对应的产品归属。')])
    ])
  ])
 }
})
