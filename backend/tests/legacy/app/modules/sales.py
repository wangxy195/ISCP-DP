"""DP-01-002 sales rules and shared DP-01-002 through DP-01-005 and DP-01-009, DP-01-012, DP-01-007 DP-01-008 and DP-01-013 configuration workflow."""
from contextvars import ContextVar
from datetime import date,datetime
from hashlib import sha256
from uuid import UUID,uuid4
from typing import Literal
from fastapi import APIRouter, HTTPException, Response, Query, Depends, Request
from fastapi.encoders import jsonable_encoder
from psycopg.types.json import Jsonb
from pydantic import Field, AwareDatetime, AliasChoices, ConfigDict
from app.modules.approval import Actor,authorize,deadline
from app.modules.imports import transaction,digest
from app.modules.mapping import Data,Code,Match,Key
from app.modules.reports import render

from app.modules import channels, customers, demand, handover, calendar_map, cycle, freeze, templates, submission, comparison, business_audit as trace, master_quality as quality

router = APIRouter()
shared = APIRouter()
channel_api = APIRouter()
sales_api = APIRouter()
customer_api = APIRouter()
quality_api = APIRouter()
trace_api = APIRouter()
comparison_api = APIRouter()
submission_api = APIRouter()
template_api = APIRouter()
freeze_api = APIRouter()
cycle_api = APIRouter()
calendar_api = APIRouter()
handover_api = APIRouter()
demand_api = APIRouter()
namespace = ContextVar('configuration_namespace',default='')
FEATURES = {'':'DP-01-002', channels.PREFIX:'DP-01-003', customers.PREFIX:'DP-01-004', demand.PREFIX:'DP-01-005', handover.PREFIX:'DP-01-009', calendar_map.PREFIX:'DP-01-012',cycle.PREFIX:'DP-01-007',freeze.PREFIX:'DP-01-008',templates.PREFIX:'DP-01-013',submission.PREFIX:'DP-01-011',comparison.PREFIX:'DP-09-001',trace.PREFIX:'DP-09-005',quality.PREFIX:'DP-10-005'}


def bind(prefix):
    async def context():
        token = namespace.set(prefix)
        try:
            yield
        finally:
            namespace.reset(token)
    return context


def feature():
    return FEATURES[namespace.get()]


def is_customer():
    return namespace.get()==customers.PREFIX


def is_quality():
    return namespace.get()==quality.PREFIX


def is_trace():
    return namespace.get()==trace.PREFIX


def is_comparison():
    return namespace.get()==comparison.PREFIX


def is_submission():
    return namespace.get()==submission.PREFIX


def is_template():
    return namespace.get()==templates.PREFIX


def is_freeze():
    return namespace.get()==freeze.PREFIX


def is_cycle():
    return namespace.get()==cycle.PREFIX


def is_calendar():
    return namespace.get()==calendar_map.PREFIX


def is_handover():
    return namespace.get()==handover.PREFIX


def is_demand():
    return namespace.get()==demand.PREFIX


def partition(region):
    if ':' in region:
        raise HTTPException(404)
    return namespace.get()+region


RULE = 'DEMO-01'


def ensure(ok,code,**info):
    if not ok:
        status = 403 if code=='E101' else 409 if code in ('E105','E106','E107','E108') else 422
        raise HTTPException(status,dict(code=code,error_id=feature()+'.'+code,**info))


def one(cur):
    row = cur.fetchone()
    if not row:
        raise HTTPException(404)
    return row


def access(cur,scope,region,user):
    roles,reviewers = authorize(cur,scope,user,allow_partial=is_customer())
    cur.execute("SELECT * FROM dp.sale_access WHERE model=%s AND region=%s",(scope,region))
    grants = {r['actor']:r for r in cur}
    if user not in grants:
        raise HTTPException(404)
    allowed = None
    if is_customer() or is_demand() or is_handover() or is_calendar() or is_cycle() or is_freeze() or is_template() or is_submission() or is_comparison() or is_trace() or is_quality():
        cur.execute("""SELECT actor FROM dp.grant_scope WHERE tenant='T-DEMO' AND bu='MBG'
                       AND model=%s AND quantity AND (full_scope OR %s)""",(scope,'limited' in roles))
        quantity = {r['actor'] for r in cur}
        for actor,grant in grants.items():
            grant['metrics'] = grant['metrics'] and actor in quantity
    if is_customer():
        ids = grants[user]['customer_ids']
        if not ids or ('limited' in roles and '*' in ids):
            raise HTTPException(404)
        if '*' not in ids:
            allowed = set(ids)
            roles = {'limited'}
            grants[user]['download'] = False
        reviewers = {a for a in reviewers if '*' in (grants.get(a,{}).get('customer_ids') or [])}
    return dict(**grants[user],roles=roles,allowed=allowed,
                reviewers=sorted(a for a in reviewers if a in grants and grants[a]['metrics']))


def source(cur,scope,region,sid):
    cur.execute("""SELECT s.*,v.version_code,v.snapshot_id,now() AS instant,
        s.active AND s.expires>now() AND s.available<=now() AS valid
        FROM dp.sale_source s JOIN dp.product_version v ON v.id=s.product_id AND v.model=s.model
        WHERE s.id=%s AND s.model=%s AND s.region=%s AND v.tenant='T-DEMO' AND v.bu='MBG'""",(sid,scope,region))
    s = one(cur)
    s['hash'] = digest(RULE,sid,s['product_id'],s['config'],s['available'],s['expires'])
    if region.startswith(quality.PREFIX):
        s['config']['paths']=quality.visible(s['config'])
        s['hash']=digest(RULE,sid,s['product_id'],s['snapshot_id'],s['version_code'],s['config'],s['available'],s['expires'])
    if region.startswith((channels.PREFIX,customers.PREFIX,demand.PREFIX,handover.PREFIX,calendar_map.PREFIX,cycle.PREFIX,freeze.PREFIX,templates.PREFIX,submission.PREFIX,comparison.PREFIX,trace.PREFIX)):
        prefix,code = region.split(':',1)
        parent = {'customer':channels.PREFIX,'channel':'','demand':'import:','handover':customers.PREFIX,'calendar':'','cycle':calendar_map.PREFIX,'freeze':cycle.PREFIX,'template':freeze.PREFIX,'submission':cycle.PREFIX,'comparison':freeze.PREFIX,'audit':comparison.PREFIX}[prefix]+code
        upstream = source(cur,scope,parent,s['config']['upstream'])
        s['valid'] = s['valid'] and upstream['valid'] and upstream['product_id']==s['product_id']
        s['hash'] = digest(s['hash'],upstream['hash'])
        s['upstream'] = upstream
        if prefix=='audit':
            s['config']['actions']=trace.visible(s['config'])
            s['hash']=digest(RULE,sid,s['product_id'],s['snapshot_id'],s['config'],s['available'],s['expires'],upstream['hash'])
        if prefix=='comparison':
            visible=comparison.snapshot(s)['facts']
            s['config']['facts']=list(visible.values())
            s['hash']=digest(RULE,sid,s['product_id'],s['snapshot_id'],s['config'],s['available'],s['expires'],upstream['hash'])
        if prefix=='demand':
            s['valid'] = s['valid'] and upstream['config'].get('producer')=='DP-02-004'
        if prefix=='customer':
            s['valid'] = s['valid'] and s['config']['channel'] in upstream['config']['leaves']
    return s


def product_paths(cur,s):
    cur.execute("""SELECT sku,family,model_code,mtm,valid_from::text,valid_to::text FROM dp.product_path
        WHERE version_id=%s AND in_scope ORDER BY sku,valid_from""",(s['product_id'],))
    paths = {}
    for p in cur:
        paths.setdefault(p['sku'],[]).append(p)
    return paths


def permit(config,sku,channel,day):
    hits = [p for p in config['permits'] if p['channel']==channel and p['sku'] in ('*',sku)
            and p['start']<=day<p['end']]
    exact = [p for p in hits if p['sku']==sku]
    return exact or hits


def evaluate(s,paths,lines):
    cfg = s['config']
    rows,seen,keys = [],{},{}
    for n,line in enumerate(lines,2):
        raw = line.model_dump()
        r = dict(row=n,source_ref=line.source_ref,raw=raw,sale_eligible=None,rule='R03',
                 result_value='未核实',code='',field='',reason='',source_id=s['id'],
                 product_version=s['version_code'],snapshot=s['snapshot_id'])
        rows.append(r)
        missing = next((k for k in ('source_ref','business_date','country_code','region_code','sku_code','day_key','sales_region','launch_date','demand_date') if not raw[k]),None)
        if missing:
            r.update(code='E102',field=missing,reason='补齐来源或业务键')
            continue
        if line.sales_region!=s['region'] or line.region_code not in ('DEMO2',s['region']):
            raise HTTPException(404)
        region = line.sales_region
        sku = 'K01' if line.sku_code=='DEMO3' else line.sku_code
        country = cfg['country'] if line.country_code=='DEMO1' else line.country_code
        day = line.demand_date
        key = (country,region,sku,day)
        r.update(country=country,region=region,sku=sku,day=day,channel=line.channel,dc=line.dc,
                 first=line.launch_date,last=cfg['last'],zone=cfg['zone'])
        prior = seen.get(line.source_ref)
        if prior and prior['raw']==raw:
            rows.pop()
            continue
        conflict = prior or keys.get(key)
        if conflict:
            for item in (conflict,r):
                item.update(code='E103',reason='同键冲突',field='source_ref',conflict=[conflict['row'],n],
                            sale_eligible=None,result_value='未核实')
            continue
        seen[line.source_ref] = keys[key] = r
        try:
            for value in (line.business_date,line.launch_date,day):
                if date.fromisoformat(value).isoformat()!=value:
                    raise ValueError
        except ValueError:
            r.update(code='E109',field='date',reason='日期须为 YYYY-MM-DD')
            continue
        if (country!=cfg['country'] or line.day_key not in ('DEMO4',day) or line.launch_date!=cfg['first']
                or line.dc not in cfg['warehouses'] or line.channel not in cfg['channels']):
            r.update(code='E104',field='source',reason='与来源截面不符')
            continue
        matched = [p for p in paths.get(sku,[]) if p['valid_from']<=day<p['valid_to']]
        permissions = permit(cfg,sku,line.channel,day)
        if len(matched)!=1 or len(permissions)!=1:
            r.update(code='E103' if len(matched)>1 or len(permissions)>1 else 'E104',
                     field='product' if len(matched)!=1 else 'channel',reason='产品路径或渠道许可缺失或重叠')
            continue
        reason = ('未上市' if day<cfg['first'] else '已末销' if day>cfg['last'] else
                  '渠道禁售' if not permissions[0]['allow'] else '')
        r.update(path=matched[0],permit=permissions[0],sale_eligible=not reason,
                 result_value=reason or '通过',reason=reason,rule='R04' if reason else 'R03')
    rows.sort(key=lambda r:(r.get('sku',''),r.get('day',''),r['row']))
    bad = sum(bool(r['code']) for r in rows)
    for row in rows:
        if row['code']:
            row['error_id']=feature()+'.'+row['code']
    return dict(rows=rows,checked=len(rows),errors=bad,passed=len(rows)-bad,
                rate=round(100*(len(rows)-bad)/len(rows),2) if rows else None,
                banned=sum(r['sale_eligible'] is False for r in rows),
                rule_set=RULE,source_hash=s['hash'],duplicates=len(lines)-len(rows))


class Line(Data):
    model_config = ConfigDict(str_max_length=128,allow_inf_nan=False)
    source_ref: str=''
    business_date: str=''
    country_code: str=Field('',validation_alias=AliasChoices('country_code','k01'))
    region_code: str=Field('',validation_alias=AliasChoices('region_code','k02'))
    sku_code: str=Field('',validation_alias=AliasChoices('sku_code','k03'))
    day_key: str=Field('',validation_alias=AliasChoices('day_key','k04'))
    sales_region: str=Field('',validation_alias=AliasChoices('sales_region','x01'))
    launch_date: str=Field('',validation_alias=AliasChoices('launch_date','x02'))
    demand_date: str=Field('',validation_alias=AliasChoices('demand_date','x03'))
    channel: Code='DIRECT'
    dc: Code='DC-CN'


class Preview(Data):
    scope_id: Code
    region: Code='CN-E'
    source_id: Code='WAVE-E1'
    rule_set: Literal['DEMO-01']=RULE
    line: Line


@sales_api.post('/preview')
def preview(body:Preview,user:Actor):
    partition(body.region)
    with transaction() as cur:
        grant = access(cur,body.scope_id,body.region,user)
        ensure(grant['metrics'] and grant['roles'] & {'editor','reviewer'},'E101')
        s = source(cur,body.scope_id,body.region,body.source_id)
        ensure(s['valid'],'E105')
        row = evaluate(s,product_paths(cur,s),[body.line])['rows'][0]
        ensure(not row['code'],row['code'],field=row['field'],row=row['row'])
        return {**row,'field':'可售','request_id':uuid4()}


def version(cur,scope,region,vid):
    cur.execute("SELECT * FROM dp.sale_version WHERE model=%s AND region=%s AND id=%s",(scope,region,vid))
    return one(cur)


def audit(cur,user,scope,op,status,rid):
    cur.execute("INSERT INTO dp.audit(request_id,actor,model,action,result) VALUES(%s,%s,%s,%s,%s)",
                (rid,user,scope,feature()+'.'+op,str(status)))


def evidence(cur,vid,cid):
    cur.execute("SELECT * FROM dp.sale_check WHERE version_id=%s AND id=%s",(vid,cid))
    return one(cur)


def event_for(cur,vid,cutoff=None):
    cur.execute("""SELECT * FROM dp.sale_event WHERE version_id=%s AND created<=coalesce(%s,clock_timestamp())""",
                (vid,cutoff))
    event = cur.fetchone()
    if event:
        cur.execute("""SELECT DISTINCT ON(target) * FROM dp.sale_delivery
            WHERE event_id=%s AND created<=coalesce(%s,clock_timestamp()) ORDER BY target,seq DESC""",
            (event['id'],cutoff))
        event['targets'] = cur.fetchall()
        if is_comparison() or is_trace() or is_quality():
            for target in event['targets']:
                name=target['target']
                target.update(release_id=event['payload']['release_id'],
                              payload_digest=event['payload']['digests'][name],retry_seq=target['seq']//2)
                if target['status']=='acked':
                    target['receipt']=digest(event['id'],name,'acked')
    return event


@shared.get('/regions')
def regions(scope_id:Code,user:Actor):
    with transaction() as cur:
        authorize(cur,scope_id,user,allow_partial=is_customer())
        cur.execute('SELECT region,customer_ids FROM dp.sale_access WHERE model=%s AND actor=%s ORDER BY region',(scope_id,user))
        prefix = namespace.get()
        return [r['region'].removeprefix(prefix) for r in cur
                if r['region'].startswith(prefix) and ':' not in r['region'][len(prefix):]
                and (not is_customer() or r['customer_ids'])]


@shared.get('/records')
def records(scope_id:Code,region:Code,user:Actor,response:Response,version_id:UUID|None=None,
            offset:int=Query(0,ge=0),limit:int=Query(50,ge=1,le=200),sku:str='',channel_id:str='',transaction_line:str='',
            master_version:str='',validity:str='',object_id:str='',revision:str='',request_no:str='',parent_version:str='',range_id:str='',leaf_key:str='',level_id:str='',responsibility:str='',template_id:str='',rule_item:str='',version_type:str='',bucket:str='',role:str='',cycle_id:str='',stage:str='',bu:str='',mfg_week:str='',location:str='',fiscal_month:str='',post:str='',measure_kind:str='',origin:str='',demand_type:str='',unit:str='',sold_to_id:str='',group_id:str='',period:str='',day:date|None=None,errors_only:bool=False):
    response.headers['Cache-Control']='no-store'
    region = partition(region)
    with transaction() as cur:
        g = access(cur,scope_id,region,user)
        previewer = bool(g['roles'] & {'editor','reviewer'})
        cur.execute("""SELECT id,rev,state,created,source_id FROM dp.sale_version WHERE model=%s AND region=%s
            AND (state='CONFIRMED' OR %s) ORDER BY created DESC""",(scope_id,region,previewer))
        versions = cur.fetchall()
        data = dict(versions=versions,roles=sorted(g['roles']),metrics=g['metrics'],download=g['download'])
        if not g['metrics']:
            return dict(metrics=False,roles=sorted(g['roles']),versions=[])
        if previewer:
            cur.execute("""SELECT id,config,active AND expires>now() AS valid FROM dp.sale_source
                WHERE model=%s AND region=%s AND available<=now() ORDER BY available DESC""",(scope_id,region))
            sources = cur.fetchall()
            if namespace.get():
                for item in sources:
                    resolved=source(cur,scope_id,region,item['id'])
                    item['valid'] = resolved['valid']
                    if is_quality():
                        item['config']={k:resolved['config'][k] for k in ('day','window','owner','cutoff')}
                    if is_trace():
                        item['config']={k:v for k,v in resolved['config'].items() if k!='actions'}
                    if is_comparison():
                        item['config']=resolved['config']
                if is_comparison() or is_quality():
                    sources.sort(key=lambda item:item['id'])
            data.update(sources=sources,reviewers=g['reviewers'])
        if not versions and not version_id:
            return data
        v = version(cur,scope_id,region,version_id or versions[0]['id'])
        if not previewer and v['state']!='CONFIRMED':
            raise HTTPException(404)
        s = source(cur,scope_id,region,v['source_id'])
        doc = v['doc']
        if is_quality():
            items = [x for x in doc['lines'] if (not day or x['business_date']==day.isoformat())
                     and quality.matches(quality.normalized(x),master_version,object_id,validity)]
        elif is_trace():
            items = [x for x in doc['lines'] if (not day or x['business_date']==day.isoformat())
                     and trace.matches(trace.normalized(x),object_id,revision,request_no)]
        elif is_comparison():
            items = [x for x in doc['lines'] if (not day or x['business_date']==day.isoformat())
                     and comparison.matches(comparison.normalized(x),parent_version,range_id,leaf_key)]
        elif is_submission():
            items = [x for x in doc['lines'] if (not day or x['business_date']==day.isoformat())
                     and submission.matches(submission.normalized(x),cycle_id,level_id,responsibility)]
        elif is_template():
            items = [x for x in doc['lines'] if (not day or x['business_date']==day.isoformat())
                     and templates.matches(templates.normalized(x),bu,template_id,rule_item)]
        elif is_freeze():
            items = [x for x in doc['lines'] if (not day or x['business_date']==day.isoformat())
                     and freeze.matches(freeze.normalized(x),version_type,bucket,role)]
        elif is_cycle():
            items = [x for x in doc['lines'] if (not day or x['business_date']==day.isoformat())
                     and cycle.matches(cycle.normalized(x),bu,cycle_id,stage)]
        elif is_calendar():
            items = [] if doc.get('report_id') else [x for x in doc['lines']
                     if (not day or x['business_date']==day.isoformat())
                     and calendar_map.draft_matches(x,s['config'],bu,mfg_week,location,fiscal_month)]
        elif is_handover():
            items = [x for x in doc['lines'] if (not post or ('PLAN' if x['post']=='DEMO2' else x['post'])==post)
                     and (not day or x['business_date']==day.isoformat())]
        elif is_demand():
            codes = {kind:code for code,kind in s['config']['types'].items()}
            items = [x for x in doc['lines'] if (not day or x['business_date']==day.isoformat())
                     and demand.matches({**x,**demand.business_key(x,codes)},origin,demand_type,unit,measure_kind)]
        elif is_customer():
            items = [x for x in doc['lines'] if (not group_id or x['group_id']==group_id)
                     and (not sold_to_id or x['sold_to_id']==sold_to_id)
                     and (not period or x['period']==period)
                     and (not day or x['business_date']==day.isoformat())]
        elif namespace.get()==channels.PREFIX:
            items = [x for x in doc['lines'] if (not channel_id or x['channel_id']==channel_id) and (not transaction_line or x['transaction_line']==transaction_line)
                     and (not day or x['business_date']==day.isoformat())]
        else:
            items = [x for x in doc['lines'] if not sku or x['sku_code']==sku or (sku=='K01' and x['sku_code']=='DEMO3')]
            if day:
                items = [x for x in items if x['demand_date']==day.isoformat()]
        data.update(id=v['id'],state=v['state'],rev=v['rev'],source_id=s['id'],total=len(items),
                    valid=s['valid'] and s['hash']==doc['source_hash'],lines=items[offset:offset+limit],
                    task=doc.get('task'),base=doc['base'],report_id=doc.get('report_id'),
                    event=event_for(cur,v['id']),editors=doc['editors'])
        if is_comparison():
            data['parent']={k:x for k,x in doc['parent'].items() if k!='facts'}
        if doc.get('report_id'):
            report = evidence(cur,v['id'],doc['report_id'])['evidence']
            subset = [r for r in report['rows'] if (not sku or r.get('sku')==sku) and (not channel_id or r.get('channel_id')==channel_id)
                      and (not transaction_line or r.get('transaction_line')==transaction_line)]
            if day:
                subset = [r for r in subset if r.get('day')==day.isoformat()]
            if is_customer():
                subset = [visible for r in subset if (not group_id or r['group_id']==group_id)
                          and (not sold_to_id or r['sold_to_id']==sold_to_id)
                          and (not period or r['period']==period)
                          and (visible:=customers.project(r,g['allowed']))]
                if g['allowed'] is not None:
                    data.update(lines=[],editors=[],task=None,event=None,partial=True)
                    report = dict(checked=len(subset),passed=len(subset),errors=0,duplicates=0)
                else:
                    data['lines']=[r['raw'] for r in subset[offset:offset+limit]]
            if is_demand():
                subset = [r for r in subset if demand.matches(r,origin,demand_type,unit,measure_kind)]
            if is_handover():
                subset = [r for r in subset if not post or r['post']==post]
            if is_calendar():
                subset = [r for r in subset if calendar_map.matches(r,bu,mfg_week,location,fiscal_month)]
            if is_cycle():
                subset = [r for r in subset if cycle.matches(r,bu,cycle_id,stage)]
            if is_freeze():
                subset = [r for r in subset if freeze.matches(r,version_type,bucket,role)]
            if is_template():
                subset = [r for r in subset if templates.matches(r,bu,template_id,rule_item)]
            if is_submission():
                subset = [r for r in subset if submission.matches(r,cycle_id,level_id,responsibility)]
            if is_quality():
                subset = [r for r in subset if quality.matches(r,master_version,object_id,validity)]
            if is_trace():
                subset = [r for r in subset if trace.matches(r,object_id,revision,request_no)]
            if is_comparison():
                subset = [r for r in subset if comparison.matches(r,parent_version,range_id,leaf_key)]
            if errors_only:
                subset = [r for r in subset if r['code']]
            data['report'] = {**report,'rows':subset[offset:offset+limit]}
            if is_template():
                data['can_confirm_mbg']=user in s['config']['mbg_reviewers'] and 'reviewer' in g['roles']
            data['total']=len(subset)
            if namespace.get() in (channels.PREFIX,demand.PREFIX,handover.PREFIX,calendar_map.PREFIX,cycle.PREFIX,freeze.PREFIX,templates.PREFIX,submission.PREFIX,comparison.PREFIX,trace.PREFIX,quality.PREFIX):
                data['lines']=[r['raw'] for r in data['report']['rows']]
        return data


class Command(Data):
    version_id: UUID|None=None
    source_id: Code|None=None
    lines: list[Line]|None=Field(None,max_length=10000)
    report_id: UUID|None=None
    task_id: UUID|None=None
    task_rev: int|None=None
    note: str=Field('',max_length=500)
    recipient: Code|None=None
    decision: Literal['confirm','return']|None=None
    event_id: UUID|None=None
    target: Literal['DP-15-001','TASK-CACHE']|None=None
    outcome: Literal['failed','acked']|None=None


def persist(cur,v):
    cur.execute("""UPDATE dp.sale_version SET rev=%s,state=%s,doc=%s,source_id=%s WHERE id=%s""",
                (v['rev'],v['state'],Jsonb(v['doc']),v['source_id'],v['id']))


def publish(cur,v,report):
    doc = v['doc']
    event = uuid4()
    generation = doc['base']+1
    consumer = 'DP-09-002' if is_quality() else 'DP-10-006' if is_trace() else 'DP-07-001' if is_comparison() else 'DP-05-004' if is_freeze() else 'DP-01-011' if is_cycle() or is_template() else 'DP-05-002' if is_calendar() else 'DP-07-007' if is_demand() else 'DP-13-001' if namespace.get() else 'DP-15-001'
    payload = dict(type=feature().lower().replace('-','')+'.confirmed.v1',
                   scope=v['model'],region=v['region'].removeprefix(namespace.get()),generation=generation,
                   version_id=str(v['id']),source_id=v['source_id'],report_id=doc['report_id'],
                   event_id=str(event),result_hash=digest(report),consumer=consumer)
    if is_comparison() or is_trace() or is_quality():
        scope_key=(v['model'],v['region'],str(v['id']),generation)
        content=(quality if is_quality() else trace if is_trace() else comparison).output(report['rows'])
        payload.update(release_id=str(uuid4()),
                       digests={name:digest(scope_key,name,content) for name in (consumer,'TASK-CACHE')})
        if is_comparison():
            payload['parent_version']=report['lineage']['parent_version']
    cur.execute("""INSERT INTO dp.sale_event(id,version_id,model,region,generation,payload)
                   VALUES(%s,%s,%s,%s,%s,%s)""",
                (event,v['id'],v['model'],v['region'],generation,Jsonb(payload)))
    for target in (consumer,'TASK-CACHE'):
        cur.execute("INSERT INTO dp.sale_delivery(event_id,target,seq,status) VALUES(%s,%s,0,'pending')",
                    (event,target))
    return payload


def comparison_receipt(cur,event,target):
    # Called under the scope lock, before the first ack is inserted.
    cur.execute("""SELECT e.* FROM dp.sale_event e JOIN dp.sale_delivery d ON d.event_id=e.id
        WHERE e.model=%s AND e.region=%s AND d.target=%s AND d.status='acked'
        ORDER BY e.generation DESC LIMIT 1""",(event['model'],event['region'],target))
    previous=cur.fetchone()
    applied=not previous or previous['generation']<event['generation']
    result=dict(receipt=digest(event['id'],target,'acked'),applied=applied)
    if applied and target=='DP-07-001':
        def contents(ev):
            payload=ev['payload']
            data=evidence(cur,ev['version_id'],payload['report_id'])['evidence']
            ensure(digest(data)==payload['result_hash'],'E105')
            return data['rows']
        adjustments=comparison.compensation(contents(previous) if previous else [],contents(event))
        result.update(reverses=previous['payload']['release_id'] if previous else None,
                      adjustments=adjustments)
    return result


def change(cur,scope,region,user,g,op,b,rev,rid):
    cur.execute("SELECT coalesce(max(generation),0) AS gen FROM dp.sale_event WHERE model=%s AND region=%s",
                (scope,region))
    gen = one(cur)['gen']
    if op=='save' and not b.version_id:
        cur.execute("SELECT id FROM dp.sale_version WHERE model=%s AND region=%s AND state<>'CONFIRMED'",(scope,region))
        ensure(not cur.fetchone() and rev==gen+1,'E107',generation=gen)
        ensure((is_comparison() or b.lines is not None) and b.source_id,'E102')
        s = source(cur,scope,region,b.source_id)
        ensure(s['valid'],'E105')
        if is_comparison():
            ensure(not b.edit_leaf,'E106')
            if b.replace_snapshot:
                ensure(b.lines is not None,'E102')
                b.lines=comparison.replace_snapshot(s,b.lines)
            elif b.lines is None:
                b.lines=comparison.copies(s)
        ensure(namespace.get() or all((not x.sales_region or x.sales_region==region) and x.region_code in ('','DEMO2',region) for x in b.lines),'E101')
        doc = dict(base=gen,source_hash=s['hash'],lines=[x.model_dump() for x in b.lines],editors=[user],round=0)
        if is_comparison():
            doc['parent']=comparison.snapshot(s)
        vid = uuid4()
        cur.execute("""INSERT INTO dp.sale_version(id,model,region,source_id,rev,state,doc)
            VALUES(%s,%s,%s,%s,1,'DRAFT',%s)""",(vid,scope,region,s['id'],Jsonb(doc)))
        return dict(version_id=str(vid),rev=1,state='DRAFT')
    ensure(b.version_id,'E102')
    v = version(cur,scope,region,b.version_id)
    doc = v['doc']
    state = v['state']
    task = doc.get('task')
    result = dict(version_id=str(v['id']))
    if op in ('retry','demo/receipt'):
        event = event_for(cur,v['id'])
        ensure(event and event['id']==b.event_id,'E106')
        t = next((t for t in event['targets'] if t['target']==b.target),None)
        ensure(t,'E102')
        if is_comparison() or is_trace() or is_quality():
            ensure(str(b.release_id)==t['release_id'] and b.payload_digest==t['payload_digest'],'E108')
            result.update(release_id=t['release_id'],destination=b.target,payload_digest=t['payload_digest'])
        if op=='retry':
            ensure(t['status']=='failed','E106')
            status = 'pending'
        elif t['status']=='acked' and b.outcome=='acked':
            if is_comparison() or is_trace() or is_quality():
                result.update(receipt=t['receipt'],applied=False)
            return dict(**result,event_id=str(event['id']),status='acked',seq=t['seq'])
        else:
            ensure(t['status']=='pending' and b.outcome,'E106')
            status = b.outcome
        ensure(t['seq']+1==rev,'E107')
        if is_comparison() or is_trace() or is_quality():
            result['retry_seq']=rev//2
            if status=='acked':
                result.update(comparison_receipt(cur,event,b.target))
        cur.execute("INSERT INTO dp.sale_delivery(event_id,target,seq,status) VALUES(%s,%s,%s,%s)",
                    (event['id'],b.target,rev,status))
        return dict(**result,event_id=str(event['id']),status=status,seq=rev)
    if op in ('decision','tasks/claim','tasks/transfer'):
        ensure(task and state=='REVIEW' and str(b.task_id)==task['id'] and b.task_rev==task['rev'],'E106')
        ensure(user not in doc['editors'] and user!=task['submitter'],'E101')
    ensure(v['rev']==rev and doc['base']==gen,'E107',current_rev=v['rev'],generation=gen)
    s = source(cur,scope,region,v['source_id'])
    if op=='save' and b.source_id and b.source_id!=v['source_id']:
        ensure(not is_comparison() or not b.edit_leaf,'E106')
        ensure(state in ('DRAFT','READY','RETURNED'),'E106')
        s = source(cur,scope,region,b.source_id)
        ensure(s['valid'],'E105')
        doc.update(source_hash=s['hash'])
        if is_comparison():
            doc['parent']=comparison.snapshot(s)
        v['source_id']=b.source_id
        state='RETURNED'
    if op not in ('tasks/transfer','tasks/claim') and not (op=='decision' and b.decision=='return'):
        ensure(s['valid'] and s['hash']==doc['source_hash'],'E105')
    if op=='save':
        ensure(state in ('DRAFT','READY','RETURNED') and b.lines is not None,'E106')
        ensure(not b.source_id or b.source_id==s['id'],'E105')
        if is_comparison() and b.replace_snapshot:
            ensure(not b.edit_leaf,'E106')
            b.lines=comparison.replace_snapshot(s,b.lines)
        ensure(namespace.get() or all((not x.sales_region or x.sales_region==region) and x.region_code in ('','DEMO2',region) for x in b.lines),'E101')
        lines = [x.model_dump() for x in b.lines]
        if is_comparison() and b.edit_leaf:
            ensure(len(lines)==1,'E106')
            leaf=comparison.normalized(lines[0])['leaf_key']
            lines=[x for x in doc['lines'] if comparison.normalized(x)['leaf_key']!=leaf]+lines
            ensure(len(lines)<=10000,'E109')
        if lines!=doc['lines'] or state=='RETURNED':
            doc.update(lines=lines,editors=sorted(set(doc['editors']+[user])))
            doc.pop('report_id',None)
            doc.pop('task',None)
            v.update(rev=rev+1,state='DRAFT')
    elif op=='checks':
        ensure(state in ('DRAFT','READY'),'E106')
        doc.update(job=str(rid),requested_by=user)
        doc.pop('report_id',None)
        v['state']='CHECKING'
        result.update(report_id=str(rid))
    elif op=='submit':
        ensure(state=='READY' and doc.get('report_id')==str(b.report_id),'E107')
        report = evidence(cur,v['id'],b.report_id)
        ensure(report['rev']==rev and not report['evidence']['errors'] and report['evidence']['checked'],'E107')
        if is_freeze():
            now=cycle.server_time(cur)
            ensure(not any(freeze.expired(r,now) for r in report['evidence']['rows']),'E105')
        if is_template() and report['evidence']['requires_mbg']:
            eligible=set(g['reviewers']).intersection(s['config']['mbg_reviewers'])
            ensure(eligible-set(doc['editors'])-{user},'E106',field='mbg_confirm')
        ensure(set(g['reviewers'])-set(doc['editors'])-{user},'E106')
        doc['round']+=1
        doc['task']=dict(id=str(uuid4()),rev=1,owner=None,submitter=user,round=doc['round'],
                         due=deadline(s['instant'],8).isoformat(),remind=deadline(s['instant'],6).isoformat())
        result.update(task=doc['task'])
        v['state']='REVIEW'
    else:
        task['rev']+=1
        if op=='tasks/claim':
            ensure(not task['owner'],'E106')
            task['owner']=user
        elif op=='tasks/transfer':
            ensure(task['owner'] and (user==task['owner'] or task['owner'] not in g['reviewers']),'E101')
            ensure(b.note and b.recipient in g['reviewers'] and b.recipient not in doc['editors']
                   and b.recipient not in (task['owner'],task['submitter']),'E101')
            result.update(previous=task['owner'])
            task['owner']=b.recipient
        elif op=='decision':
            ensure(task['owner']==user,'E101')
            ensure(b.decision and str(b.report_id)==doc['report_id'],'E106')
            task.update(decision=b.decision,note=b.note)
            if b.decision=='return':
                ensure(b.note,'E102')
                v['state']='RETURNED'
            else:
                report = evidence(cur,v['id'],b.report_id)
                ensure(report['rev']==rev and report['evidence']['source_hash']==s['hash'],'E105')
                if is_freeze():
                    now=cycle.server_time(cur)
                    ensure(not any(freeze.expired(r,now) for r in report['evidence']['rows']),'E105')
                if is_template() and report['evidence']['requires_mbg']:
                    ensure(user in s['config']['mbg_reviewers'],'E101',field='mbg_confirm')
                    ensure(b.mbg_confirm,'E102',field='mbg_confirm')
                    task['mbg_confirmation']=dict(actor=user,report_id=str(b.report_id),rev=rev)
                v['state']='CONFIRMED'
                persist(cur,v)
                result['event']=publish(cur,v,report['evidence'])
        result['task']=task
    persist(cur,v)
    return dict(**result,rev=v['rev'],state=v['state'])


def dispatch(scope,region,user,op,b,rev,key):
    rid = uuid4()
    fingerprint = digest(op,rev,b.model_dump(mode='json'))
    region = partition(region)
    with transaction() as cur:
        g = access(cur,scope,region,user)
        role = 'editor' if op in ('save','checks','submit','declarations','forecast') else 'publisher' if op in ('retry','demo/receipt') else 'reviewer'
        try:
            with cur.connection.transaction():
                ensure(g['metrics'] and role in g['roles'],'E101')
                cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s),hashtext(%s))",(scope,region))
                cur.execute("""SELECT fingerprint,result FROM dp.sale_action
                    WHERE model=%s AND region=%s AND actor=%s AND idem=%s""",(scope,region,user,key))
                old = cur.fetchone()
                if old:
                    ensure(old['fingerprint']==fingerprint,'E108')
                    return old['result']
                if op=='forecast':
                    result = write_forecast(cur,scope,region,user,b,rev)
                elif op=='declarations':
                    result = record_declaration(cur,scope,region,user,b,rev,rid)
                else:
                    result = change(cur,scope,region,user,g,op,b,rev,rid)
                if is_trace():
                    result['audit_revision']=version(cur,scope,region,result['version_id'])['rev']
                result['request_id']=str(rid)
                audit(cur,user,scope,op,200,rid)
                cur.execute("""INSERT INTO dp.sale_action(request_id,model,region,actor,op,idem,fingerprint,version_id,result,note)
                    VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (rid,scope,region,user,op,key,fingerprint,result['version_id'],Jsonb(result),None if op=='declarations' else b.note))
        except HTTPException as exc:
            error = exc
            audit(cur,user,scope,op,exc.status_code,rid)
        else:
            return result
    raise error


class ChannelCommand(Command):
    lines: list[channels.ChannelLine]|None=Field(None,max_length=10000)
    target: Literal['DP-13-001','TASK-CACHE']|None=None


class CustomerCommand(Command):
    lines: list[customers.CustomerLine]|None=Field(None,max_length=10000)
    target: Literal['DP-13-001','TASK-CACHE']|None=None


class QualityCommand(Command):
    release_id: UUID|None=None
    payload_digest: str|None=Field(None,max_length=64)
    lines: list[quality.QualityLine]|None=Field(None,max_length=10000)
    target: Literal['DP-09-002','TASK-CACHE']|None=None


class TraceCommand(Command):
    release_id: UUID|None=None
    payload_digest: str|None=Field(None,max_length=64)
    lines: list[trace.AuditLine]|None=Field(None,max_length=10000)
    target: Literal['DP-10-006','TASK-CACHE']|None=None


class ComparisonCommand(Command):
    edit_leaf: bool=Field(False,strict=True)
    replace_snapshot: bool=Field(False,strict=True)
    release_id: UUID|None=None
    payload_digest: str|None=Field(None,max_length=64)
    lines: list[comparison.ComparisonLine]|None=Field(None,max_length=10000)
    target: Literal['DP-07-001','TASK-CACHE']|None=None


class SubmissionCommand(Command):
    lines: list[submission.SubmissionLine]|None=Field(None,max_length=10000)
    target: Literal['DP-13-001','TASK-CACHE']|None=None


class TemplateCommand(Command):
    mbg_confirm: bool=Field(False,strict=True)
    lines: list[templates.TemplateLine]|None=Field(None,max_length=10000)
    target: Literal['DP-01-011','TASK-CACHE']|None=None


class FreezeCommand(Command):
    lines: list[freeze.FreezeLine]|None=Field(None,max_length=10000)
    target: Literal['DP-05-004','TASK-CACHE']|None=None


class CycleCommand(Command):
    lines: list[cycle.CycleLine]|None=Field(None,max_length=10000)
    target: Literal['DP-01-011','TASK-CACHE']|None=None


class CalendarCommand(Command):
    lines: list[calendar_map.CalendarLine]|None=Field(None,max_length=10000)
    target: Literal['DP-05-002','TASK-CACHE']|None=None


class HandoverCommand(Command):
    lines: list[handover.HandoverLine]|None=Field(None,max_length=10000)
    target: Literal['DP-13-001','TASK-CACHE']|None=None


class DemandCommand(Command):
    lines: list[demand.DemandLine]|None=Field(None,max_length=10000)
    target: Literal['DP-07-007','TASK-CACHE']|None=None


def endpoint(op,api,model):
    def execute(scope_id:Code,region:Code,user:Actor,body:model,rev:Match,key:Key):
        return dispatch(scope_id,region,user,op,body,rev,key)
    execute.__name__='sale_'+op.replace('/','_')
    api.post('/'+op,status_code=202 if op=='checks' else 200)(execute)


class Declaration(Data):
    version_id: UUID
    source_ref: Code
    note: str=Field(min_length=1,max_length=500)
    action: Literal['draft','submit']


def record_declaration(cur,scope,region,user,b,rev,rid):
    v=version(cur,scope,region,b.version_id)
    ensure(v['state']=='CONFIRMED','E106')
    cur.execute('SELECT version_id FROM dp.sale_event WHERE model=%s AND region=%s ORDER BY generation DESC LIMIT 1',(scope,region))
    ensure(one(cur)['version_id']==v['id'],'E105')
    s=source(cur,scope,region,v['source_id'])
    ensure(s['valid'] and s['hash']==v['doc']['source_hash'],'E105')
    report=evidence(cur,v['id'],v['doc']['report_id'])['evidence']
    ensure(digest(report)==event_for(cur,v['id'])['payload']['result_hash'],'E105')
    row=next((r for r in report['rows'] if r['source_ref']==b.source_ref),None)
    ensure(row,'E102')
    cur.execute("""SELECT revision,status FROM dp.cycle_entry WHERE version_id=%s AND source_ref=%s
                   ORDER BY revision DESC LIMIT 1""",(v['id'],b.source_ref))
    last=cur.fetchone()
    ensure(rev==(last['revision']+1 if last else 1),'E107')
    ensure(not last or last['status']=='draft','E106')
    at=cycle.server_time(cur)
    status='draft' if b.action=='draft' else 'late' if at>datetime.fromisoformat(row['cutoff_at']) else 'submitted'
    cur.execute("""INSERT INTO dp.cycle_entry(version_id,source_ref,revision,actor,note,status,recorded_at,request_id)
                   VALUES(%s,%s,%s,%s,%s,%s,%s,%s)""",(v['id'],b.source_ref,rev,user,b.note,status,at,rid))
    return dict(version_id=str(v['id']),source_ref=b.source_ref,revision=rev,status=status,
                recorded_at=at.isoformat(),cutoff_at=row['cutoff_at'])


@cycle_api.get('/declarations')
def declarations(scope_id:Code,region:Code,user:Actor,version_id:UUID,source_ref:Code,response:Response):
    response.headers['Cache-Control']='no-store'
    region=partition(region)
    with transaction() as cur:
        g=access(cur,scope_id,region,user)
        ensure(g['metrics'] and g['roles'] & {'editor','reviewer'},'E101')
        version(cur,scope_id,region,version_id)
        cur.execute("""SELECT revision,actor,note,status,recorded_at FROM dp.cycle_entry
                       WHERE version_id=%s AND source_ref=%s ORDER BY revision DESC LIMIT 50""",
                    (version_id,source_ref))
        return cur.fetchall()


endpoint('declarations',cycle_api,Declaration)


class ForecastCommand(Data):
    version_id: UUID
    source_ref: Code
    object_id: Code
    action: Literal['derive','edit']
    forecast_id: UUID|None=None
    quantity: int|None=Field(None,strict=True,ge=0,le=999999999)
    note: str=Field('',max_length=200)


def forecast_state(cur,scope,region,user,vid,ref):
    v=version(cur,scope,region,vid)
    ensure(v['state']=='CONFIRMED','E106')
    cur.execute('SELECT version_id,payload FROM dp.sale_event WHERE model=%s AND region=%s ORDER BY generation DESC LIMIT 1',
                (scope,region))
    event=one(cur)
    ensure(event['version_id']==vid,'E105')
    s=source(cur,scope,region,v['source_id'])
    ensure(s['valid'] and s['hash']==v['doc']['source_hash'],'E105')
    report=evidence(cur,vid,v['doc']['report_id'])['evidence']
    ensure(digest(report)==event['payload']['result_hash'],'E105')
    row=next((r for r in report['rows'] if r['source_ref']==ref),None)
    ensure(row,'E102')
    ensure(user in s['config']['roles'][row['role']],'E101')
    # Each confirmed demo cell has a single revision chain in the append-only action journal.
    cur.execute("""SELECT result FROM dp.sale_action WHERE version_id=%s AND op='forecast'
                   AND result->>'source_ref'=%s ORDER BY (result->>'revision')::int DESC LIMIT 1""",(vid,ref))
    previous=cur.fetchone()
    state=previous['result'] if previous else dict(version_id=str(vid),source_ref=ref,revision=0,
        forecast_id=None,parent=None,quantity=0,version_type=row['version_type'],object_id=row['unit'])
    if state['parent']:
        actions=['edit'] if row['freeze_band']=='自由' else []
    else:
        actions=freeze.current(row,cycle.server_time(cur))['actions']
    return {**state,'actions':actions},row


def write_forecast(cur,scope,region,user,b,rev):
    state,row=forecast_state(cur,scope,region,user,b.version_id,b.source_ref)
    ensure(b.object_id==row['unit'],'E101')
    ensure(rev==state['revision']+1 and state['forecast_id']==(str(b.forecast_id) if b.forecast_id else None),'E107')
    if b.action=='derive':
        ensure('derive' in state['actions'] and b.quantity is None,'E106')
        state.update(parent={'version_id':str(b.version_id),'source_ref':b.source_ref,'version_type':row['version_type']},
                     forecast_id=str(uuid4()),version_type='工作版',actions=['edit'] if row['freeze_band']=='自由' else [])
    else:
        ensure('edit' in state['actions'] or 'limited_edit' in state['actions'],'E106')
        ensure(b.quantity is not None,'E102')
        if 'limited_edit' in state['actions']:
            ensure(b.quantity<=row['exception']['quantity'],'E109',field='quantity')
        state.update(forecast_id=state['forecast_id'] or str(uuid4()),quantity=b.quantity)
    return {**state,'revision':rev}


@freeze_api.get('/forecast')
def read_forecast(scope_id:Code,region:Code,user:Actor,version_id:UUID,source_ref:Code,response:Response):
    response.headers['Cache-Control']='no-store'
    region=partition(region)
    with transaction() as cur:
        g=access(cur,scope_id,region,user)
        ensure(g['metrics'] and 'editor' in g['roles'],'E101')
        return forecast_state(cur,scope_id,region,user,version_id,source_ref)[0]


endpoint('forecast',freeze_api,ForecastCommand)


for operation in ('save','checks','submit','tasks/claim','tasks/transfer','decision','retry','demo/receipt'):
    endpoint(operation,sales_api,Command)
    endpoint(operation,channel_api,ChannelCommand)
    endpoint(operation,customer_api,CustomerCommand)
    endpoint(operation,demand_api,DemandCommand)
    endpoint(operation,handover_api,HandoverCommand)
    endpoint(operation,calendar_api,CalendarCommand)
    endpoint(operation,cycle_api,CycleCommand)
    endpoint(operation,freeze_api,FreezeCommand)
    endpoint(operation,template_api,TemplateCommand)
    endpoint(operation,submission_api,SubmissionCommand)
    endpoint(operation,quality_api,QualityCommand)
    endpoint(operation,trace_api,TraceCommand)
    endpoint(operation,comparison_api,ComparisonCommand)


def process_sale():
    # A failed transaction leaves CHECKING available to the next worker.
    with transaction() as cur:
        cur.execute("SELECT * FROM dp.sale_version WHERE state='CHECKING' ORDER BY created LIMIT 1 FOR UPDATE SKIP LOCKED")
        v = cur.fetchone()
        if not v:
            return False
        prefix = v['region'].partition(':')[0]+':' if ':' in v['region'] else ''
        token = namespace.set(prefix)
        try:
            return finish_check(cur,v)
        finally:
            namespace.reset(token)


def finish_check(cur,v):
    doc = v['doc']
    s = source(cur,v['model'],v['region'],v['source_id'])
    try:
        g = access(cur,v['model'],v['region'],doc['requested_by'])
        ensure(g['metrics'] and 'editor' in g['roles'],'E101')
        ensure(s['valid'] and doc['source_hash']==s['hash'],'E105')
        if is_quality():
            report=quality.evaluate(s,[quality.QualityLine(**x) for x in doc['lines']])
        elif is_trace():
            report=trace.evaluate(s,[trace.AuditLine(**x) for x in doc['lines']])
        elif is_comparison():
            report=comparison.evaluate(s,[comparison.ComparisonLine(**x) for x in doc['lines']])
        elif is_freeze() or is_template() or is_submission():
            rules,line_type = ((submission,submission.SubmissionLine) if is_submission() else
                               (templates,templates.TemplateLine) if is_template() else (freeze,freeze.FreezeLine))
            report = rules.evaluate(s,[line_type(**x) for x in doc['lines']])
            cur.execute('''SELECT c.evidence FROM dp.sale_event e JOIN dp.sale_check c
                ON c.id=(e.payload->>'report_id')::uuid WHERE e.model=%s AND e.region=%s AND e.generation=%s''',
                (v['model'],v['region'],doc['base']))
            prior=cur.fetchone()
            previous=prior['evidence']['rows'] if prior else []
            report['impact']=rules.impact(report['rows'],previous)
            if is_template():
                # Full replacement also requires approval when it retires a PCG rule.
                report['requires_mbg'] |= any(r['requires_mbg'] for r in previous)
        elif is_cycle():
            report = cycle.evaluate(s,[cycle.CycleLine(**x) for x in doc['lines']])
        elif is_calendar():
            report = calendar_map.evaluate(s,[calendar_map.CalendarLine(**x) for x in doc['lines']])
        elif is_handover():
            report = handover.evaluate(s,[handover.HandoverLine(**x) for x in doc['lines']])
            for row in report['rows']:
                if not row['code'] and row['day']!=s['config']['day']:
                    handover.reject(row,'E109','business_date','发布须使用授权截面的业务日')
                    report['errors']+=1
                    report['passed']-=1
            if report['checked']:
                report['rate']=round(100*report['passed']/report['checked'],2)
        elif is_demand():
            report = demand.evaluate(s,[demand.DemandLine(**x) for x in doc['lines']])
        elif is_customer():
            report = customers.evaluate(s,[customers.CustomerLine(**x) for x in doc['lines']])
        elif namespace.get()==channels.PREFIX:
            report = channels.evaluate(cur,s,[channels.ChannelLine(**x) for x in doc['lines']],permit)
        else:
            report = evaluate(s,product_paths(cur,s),[Line(**x) for x in doc['lines']])
    except HTTPException as exc:
        report = dict(rows=[],errors=1,checked=0,passed=0,rate=None,banned=None,
                      failure=exc.detail if isinstance(exc.detail,dict) else {'code':'E101'})
    doc['report_id']=doc.pop('job')
    report['version_id']=str(v['id'])
    report['rev']=v['rev']
    if is_quality():
        quality.observe(cur,v,report,doc['report_id'])
    cur.execute("INSERT INTO dp.sale_check(id,version_id,rev,evidence) VALUES(%s,%s,%s,%s)",
                (doc['report_id'],v['id'],v['rev'],Jsonb(report)))
    if is_submission() and report.get('escalations'):
        # One local notification per check and recipient, with immutable row evidence.
        for target in {item['target'] for item in report['escalations']}:
            cur.execute("INSERT INTO dp.sale_notice(task,kind) VALUES(%s,%s) ON CONFLICT DO NOTHING",
                        (doc['report_id'],'vacancy:'+target))
    v['state']='READY' if report['checked'] and not report['errors'] else 'DRAFT'
    persist(cur,v)
    return True


def sale_reminders():
    with transaction() as cur:
        cur.execute("""INSERT INTO dp.sale_notice(task,kind)
            SELECT doc->'task'->>'id',CASE WHEN (doc->'task'->>'due')::timestamptz<=now() THEN 'late' ELSE 'soon' END
            FROM dp.sale_version WHERE state='REVIEW' AND (doc->'task'->>'remind')::timestamptz<=now()
            ON CONFLICT DO NOTHING""")


@shared.get('/checks/{check_id}')
def check_result(check_id:UUID,scope_id:Code,region:Code,user:Actor):
    region = partition(region)
    with transaction() as cur:
        g = access(cur,scope_id,region,user)
        ensure(g['metrics'] and g['roles'] & {'editor','reviewer'},'E101')
        cur.execute("""SELECT version_id FROM dp.sale_action WHERE request_id=%s AND model=%s AND region=%s AND op='checks'""",
                    (check_id,scope_id,region))
        vid = one(cur)['version_id']
        v = version(cur,scope_id,region,vid)
        if v['doc'].get('job')==str(check_id):
            return dict(state='CHECKING')
        return evidence(cur,vid,check_id)


@shared.get('/history')
def history(scope_id:Code,region:Code,user:Actor,version_id:UUID,request_id:UUID|None=None,request_no:str=''):
    region = partition(region)
    with transaction() as cur:
        g = access(cur,scope_id,region,user)
        v = version(cur,scope_id,region,version_id)
        ensure(g['metrics'] and (v['state']=='CONFIRMED' or g['roles'] & {'editor','reviewer'}),'E101')
        ensure(g['allowed'] is None,'E101')
        cur.execute("""SELECT actor,op,request_id,created,note,result FROM dp.sale_action
            WHERE version_id=%s AND (%s::uuid IS NULL OR request_id=%s) ORDER BY created""",
                    (version_id,request_id,request_id))
        actions=cur.fetchall()
        if not is_trace():
            return actions
        cid=v['doc'].get('report_id')
        report=evidence(cur,version_id,cid)['evidence'] if cid else {}
        return trace.timeline(report,actions,request_no)


@shared.get('/records/{record_id}')
def detail(record_id:Code,scope_id:Code,region:Code,user:Actor,version_id:UUID):
    region = partition(region)
    with transaction() as cur:
        g = access(cur,scope_id,region,user)
        v = version(cur,scope_id,region,version_id)
        ensure(g['metrics'] and (v['state']=='CONFIRMED' or g['roles'] & {'editor','reviewer'}),'E101')
        rows = evidence(cur,version_id,v['doc'].get('report_id'))['evidence']['rows']
        for row in rows:
            if row['source_ref']==record_id:
                visible = customers.project(row,g['allowed']) if is_customer() else row
                if visible:
                    return visible
        raise HTTPException(404)


class ChannelPreview(Data):
    scope_id: Code
    region: Code='CN-E'
    source_id: Code='CH-01'
    rule_set: Literal['DEMO-01']=RULE
    line: channels.ChannelLine


class CustomerPreview(Data):
    scope_id: Code
    region: Code='CN-E'
    source_id: Code='CU-01'
    rule_set: Literal['DEMO-01']=RULE
    line: customers.CustomerLine


class QualityPreview(Data):
    scope_id: Code
    region: Code='CN-E'
    source_id: Code='MD-01'
    rule_set: Literal['DEMO-01']=RULE
    line: quality.QualityLine


@quality_api.post('/preview')
def quality_preview(body:QualityPreview,user:Actor):
    return preview_mapping(body,user)


class TracePreview(Data):
    scope_id: Code
    region: Code='CN-E'
    source_id: Code='LOG-01'
    rule_set: Literal['DEMO-01']=RULE
    line: trace.AuditLine


@trace_api.post('/preview')
def trace_preview(body:TracePreview,user:Actor):
    return preview_mapping(body,user)


class ComparisonPreview(Data):
    scope_id: Code
    region: Code='CN-E'
    source_id: Code='BASE-01'
    rule_set: Literal['DEMO-01']=RULE
    line: comparison.ComparisonLine


@comparison_api.post('/preview')
def comparison_preview(body:ComparisonPreview,user:Actor):
    return preview_mapping(body,user)


class SubmissionPreview(Data):
    scope_id: Code
    region: Code='CN-E'
    source_id: Code='FLOW-01'
    rule_set: Literal['DEMO-01']=RULE
    line: submission.SubmissionLine


@submission_api.post('/preview')
def submission_preview(body:SubmissionPreview,user:Actor):
    return preview_mapping(body,user)


class TemplatePreview(Data):
    scope_id: Code
    region: Code='CN-E'
    source_id: Code='TPL-01'
    rule_set: Literal['DEMO-01']=RULE
    line: templates.TemplateLine


@template_api.post('/preview')
def template_preview(body:TemplatePreview,user:Actor):
    return preview_mapping(body,user)


class FreezePreview(Data):
    scope_id: Code
    region: Code='CN-E'
    source_id: Code='WIN-01'
    rule_set: Literal['DEMO-01']=RULE
    line: freeze.FreezeLine


@freeze_api.post('/preview')
def freeze_preview(body:FreezePreview,user:Actor):
    return preview_mapping(body,user)


class CyclePreview(Data):
    scope_id: Code
    region: Code='CN-E'
    source_id: Code='SOP-01'
    rule_set: Literal['DEMO-01']=RULE
    line: cycle.CycleLine


@cycle_api.post('/preview')
def cycle_preview(body:CyclePreview,user:Actor):
    return preview_mapping(body,user)


class CalendarPreview(Data):
    scope_id: Code
    region: Code='CN-E'
    source_id: Code='ROL-01'
    rule_set: Literal['DEMO-01']=RULE
    line: calendar_map.CalendarLine


@calendar_api.post('/preview')
def calendar_preview(body:CalendarPreview,user:Actor):
    return preview_mapping(body,user)


class HandoverPreview(Data):
    scope_id: Code
    region: Code='CN-E'
    source_id: Code='IAM-01'
    rule_set: Literal['DEMO-01']=RULE
    line: handover.HandoverLine


@handover_api.post('/preview')
def handover_preview(body:HandoverPreview,user:Actor):
    return preview_mapping(body,user)


class DemandPreview(Data):
    scope_id: Code
    region: Code='CN-E'
    source_id: Code='DICT-01'
    rule_set: Literal['DEMO-01']=RULE
    line: demand.DemandLine


@demand_api.post('/preview')
def demand_preview(body:DemandPreview,user:Actor):
    return preview_mapping(body,user)


@customer_api.post('/preview')
def customer_preview(body:CustomerPreview,user:Actor):
    return preview_mapping(body,user)


@channel_api.post('/preview')
def channel_preview(body:ChannelPreview,user:Actor):
    return preview_mapping(body,user)


def preview_mapping(body,user):
    region = partition(body.region)
    with transaction() as cur:
        grant = access(cur,body.scope_id,region,user)
        ensure(grant['metrics'] and grant['roles'] & {'editor','reviewer'},'E101')
        s = source(cur,body.scope_id,region,body.source_id)
        ensure(s['valid'],'E105')
        if is_quality():
            row = quality.evaluate(s,[body.line])['rows'][0]
        elif is_trace():
            row = trace.evaluate(s,[body.line])['rows'][0]
        elif is_comparison():
            row = comparison.evaluate(s,[body.line],preview=True)['rows'][0]
        elif is_submission():
            row = submission.evaluate(s,[body.line])['rows'][0]
        elif is_template():
            row = templates.evaluate(s,[body.line])['rows'][0]
        elif is_freeze():
            row = freeze.evaluate(s,[body.line])['rows'][0]
        elif is_cycle():
            row = cycle.evaluate(s,[body.line])['rows'][0]
        elif is_calendar():
            row = calendar_map.evaluate(s,[body.line])['rows'][0]
        elif is_handover():
            row = handover.evaluate(s,[body.line])['rows'][0]
        elif is_demand():
            row = demand.evaluate(s,[body.line])['rows'][0]
        elif is_customer():
            row = customers.evaluate(s,[body.line])['rows'][0]
        else:
            row = channels.evaluate(cur,s,[body.line],permit)['rows'][0]
        ensure(not row['code'],row['code'],field=row['field'],row=row['row'],evidence=row)
        return {**row,'field':'覆盖率' if is_quality() else '审计差量' if is_trace() else '版本差' if is_comparison() else '任务数' if is_submission() else '生效窗' if is_template() else '编辑权' if is_freeze() else '缓冲天数' if is_cycle() else '月切片' if is_calendar() else '当前主责' if is_handover() else '折算件数' if is_demand() else '集团量' if is_customer() else '归属','request_id':uuid4()}


@handover_api.get('/inbox')
def handover_inbox(scope_id:Code,region:Code,post:Code,user:Actor,response:Response):
    """Enforce the current policy on every request. No client-selected date or version."""
    response.headers['Cache-Control']='no-store'
    region=partition(region)
    with transaction() as cur:
        authorize(cur,scope_id,user,allow_partial=True)
        cur.execute("SELECT 1 FROM dp.grant_scope WHERE tenant='T-DEMO' AND bu='MBG' AND model=%s AND actor=%s AND quantity",
                    (scope_id,user))
        one(cur)
        cur.execute("SELECT pg_advisory_xact_lock_shared(hashtext(%s),hashtext(%s))",(scope_id,region))
        # A new policy supersedes only the posts it explicitly covers.
        cur.execute("""SELECT e.payload,e.generation FROM dp.sale_event e
                       JOIN dp.sale_check c ON c.id=(e.payload->>'report_id')::uuid
                       WHERE e.model=%s AND e.region=%s AND c.evidence->'rows' @> %s
                       ORDER BY e.generation DESC LIMIT 1""",(scope_id,region,Jsonb([{'post':post}])))
        event=cur.fetchone()
        if event:
            ref=event['payload']
            s=source(cur,scope_id,region,ref['source_id'])
            report=evidence(cur,ref['version_id'],ref['report_id'])['evidence']
            ensure(s['valid'] and s['hash']==report['source_hash'] and digest(report)==ref['result_hash'],'E105')
            row=next((r for r in report['rows'] if r['post']==post),None)
            if not row:
                raise HTTPException(404)
        else:
            cur.execute("""SELECT id FROM dp.sale_source WHERE model=%s AND region=%s AND available<=now()
                           ORDER BY available LIMIT 1""",(scope_id,region))
            s=source(cur,scope_id,region,one(cur)['id'])
            ensure(s['valid'],'E105')
            cfg=s['config']
            node=cfg['posts'].get(post)
            if not node:
                raise HTTPException(404)
            row=dict(data_scope=node['customer'],tasks=[
                dict(id=post+'-'+suffix,kind=kind,owner=node['owner'],due=node['due'],status='待办')
                for suffix,kind in [('SUB','提报'),('REV','审批')]])
        tasks=[t for t in row['tasks'] if t['owner']==user.upper()]
        if not tasks:
            raise HTTPException(404)
        return dict(post=post,data_scope=row['data_scope'],tasks=tasks,generation=event['generation'] if event else 0)


@template_api.get('/inheritance')
def template_inheritance(scope_id:Code,region:Code,user:Actor,version_id:UUID,historical:bool=False,effective_on:date|None=None):
    return read_matrix(scope_id,region,user,version_id,historical,effective_on)


@submission_api.get('/escalations')
def submission_escalations(scope_id:Code,region:Code,user:Actor):
    region=partition(region)
    with transaction() as cur:
        g=access(cur,scope_id,region,user)
        ensure(g['metrics'] and 'reviewer' in g['roles'],'E101')
        cur.execute("""SELECT v.id AS version_id,c.id AS report_id,n.created,c.evidence->'escalations' AS items
            FROM dp.sale_version v JOIN dp.sale_check c ON c.version_id=v.id AND c.id::text=v.doc->>'report_id'
            JOIN dp.sale_notice n ON n.task=c.id::text
            WHERE v.model=%s AND v.region=%s AND v.state='DRAFT' AND n.kind=%s""",
            (scope_id,region,'vacancy:'+user))
        return [{**r,'items':[x for x in r['items'] if x['target']==user]} for r in cur]


@quality_api.get('/work-orders')
@trace_api.get('/change-chain')
@comparison_api.get('/comparison')
@submission_api.get('/submission-templates')
@freeze_api.get('/transitions')
@cycle_api.get('/cycles')
@calendar_api.get('/calendar')
@handover_api.get('/policy')
@demand_api.get('/dictionary')
@customer_api.get('/nodes')
@channel_api.get('/paths')
@sales_api.get('/matrix')
def matrix(scope_id:Code,region:Code,user:Actor,version_id:UUID,historical:bool=False):
    return read_matrix(scope_id,region,user,version_id,historical)


def read_matrix(scope_id,region,user,version_id,historical,effective_on=None):
    region = partition(region)
    with transaction() as cur:
        g = access(cur,scope_id,region,user)
        ensure(g['metrics'] and g['allowed'] is None,'E101')
        v = version(cur,scope_id,region,version_id)
        event = event_for(cur,version_id)
        ensure(event and v['state']=='CONFIRMED','E106')
        if not historical:
            s = source(cur,scope_id,region,v['source_id'])
            cur.execute("SELECT max(generation) AS latest FROM dp.sale_event WHERE model=%s AND region=%s",(scope_id,region))
            ensure(event['generation']==one(cur)['latest'],'E105')
            ensure(s['valid'] and s['hash']==v['doc']['source_hash'],'E105')
        report = evidence(cur,version_id,v['doc']['report_id'])['evidence']
        ensure(digest(report)==event['payload']['result_hash'],'E105')
        cur.execute("""SELECT max(e.generation) AS gen FROM dp.sale_event e JOIN dp.sale_delivery d ON d.event_id=e.id
            WHERE e.model=%s AND e.region=%s AND d.target=%s AND d.status='acked'""",(scope_id,region,event['payload']['consumer']))
        gen = one(cur)['gen']
        rows = report['rows']
        if is_quality():
            return dict(reference=event['payload'],consumer_generation=gen,historical=historical,
                        blocked=report['blocked'],rows=quality.output(rows))
        if is_trace():
            rows = trace.output(rows)
        elif is_comparison():
            rows = comparison.output(rows)
        elif is_submission():
            rows = submission.tasks(rows)
        elif is_template():
            rows = templates.inheritance(rows,effective_on)
        elif is_freeze():
            if not historical:
                now=cycle.server_time(cur)
                rows=[freeze.current(r,now) for r in rows]
            rows = [{k:r[k] for k in freeze.FIELDS} for r in rows]
        elif is_cycle():
            rows = [{k:r[k] for k in cycle.FIELDS} for r in rows]
        elif is_calendar():
            rows = [{k:r[k] for k in calendar_map.FIELDS} for r in rows]
        elif is_handover():
            rows = [{k:r[k] for k in handover.FIELDS} for r in rows]
        elif is_demand():
            rows = demand.dictionary(rows)
        elif is_customer():
            rows = customers.nodes(rows)
        elif namespace.get()==channels.PREFIX:
            rows = channels.paths(rows)
        else:
            rows = [r for r in rows if r['sale_eligible'] is True]
        return dict(reference=event['payload'],consumer_generation=gen,historical=historical,rows=rows)


class Filter(Data):
    version_id: UUID
    report: Literal['01','02','03']
    channel_id: str=''
    day: date|None=None
    unassigned_only: bool=False
    group_id: str=''
    period: str=''
    conflicts_only: bool=False
    bu: str=''
    overdue_only: bool=False
    late_only: bool=False
    restricted_only: bool=False
    override_only: bool=False
    overlap_only: bool=False
    object_id: str=''
    revision: str=''
    master_version: str=''
    validity: str=''
    request_no: str=''
    missing_only: bool=False
    inherited_only: bool=False
    parent_version: str=''
    range_id: str=''
    leaf_key: str=''
    level_id: str=''
    responsibility: str=''
    template_id: str=''
    rule_item: str=''
    version_type: str=''
    bucket: str=''
    role: str=''
    cycle_id: str=''
    stage: str=''
    mfg_week: str=''
    location: str=''
    fiscal_month: str=''
    post: str=''
    orphan_only: bool=False
    measure_kind: str=''
    origin: str=''
    demand_type: str=''
    unit: str=''
    unknown_only: bool=False
    sku: str=''
    code: str=''
    as_at: AwareDatetime|None=None
    check_id: UUID|None=None


def report_data(cur,g,scope,region,f):
    v = version(cur,scope,region,f.version_id)
    if not g['metrics']:
        return dict(restricted=True)
    if v['state']!='CONFIRMED' and not g['roles'] & {'editor','reviewer'}:
        raise HTTPException(404)
    if g['allowed'] is not None and f.report=='03':
        return dict(restricted=True)
    if f.report=='03':
        ev = event_for(cur,v['id'],f.as_at)
        rows = ev['targets'] if ev else []
        if namespace.get() and rows:
            task=v['doc']['task']
            for target in rows:
                target.update(task_id=task['id'],round=task['round'],due=task['due'],
                              completed_at=target['created'] if target['status']=='acked' else None)
        done = sum(t['status']=='acked' for t in rows)
        return dict(rows=rows,total=len(rows),completed=done,rate=100*done/len(rows) if rows else None)
    cid = f.check_id or v['doc'].get('report_id')
    if not g['roles'] & {'editor','reviewer'} and str(cid)!=v['doc'].get('report_id'):
        raise HTTPException(404)
    check = evidence(cur,v['id'],cid)
    if f.as_at and check['created']>f.as_at:
        raise HTTPException(404)
    data = check['evidence']
    rows = [x for x in data['rows'] if (not f.sku or x.get('sku')==f.sku) and (not f.code or x['code']==f.code)]
    if namespace.get()==channels.PREFIX:
        rows = [r for r in rows if (not f.channel_id or r['channel_id']==f.channel_id)
                and (not f.day or r['day']==f.day.isoformat())
                and (not f.unassigned_only or not r['channel_id'])]
    if is_customer():
        rows = [visible for r in rows if (not f.group_id or r['group_id']==f.group_id)
                and (not f.period or r['period']==f.period)
                and (not f.day or r['day']==f.day.isoformat())
                and (not f.conflicts_only or r['cross_group'])
                and (visible:=customers.project(r,g['allowed']))]
        if g['allowed'] is not None:
            return dict(rows=rows,total=len(rows),partial=True,groups=customers.rollup(rows))
    if is_demand():
        rows = [r for r in rows if demand.matches(r,f.origin,f.demand_type,f.unit,f.measure_kind)
                and (not f.day or r['day']==f.day.isoformat()) and (not f.unknown_only or r['unknown'])]
    if is_handover():
        rows = [r for r in rows if (not f.post or r['post']==f.post)
                and (not f.day or r['day']==f.day.isoformat()) and (not f.orphan_only or r['orphan'])]
    if is_calendar():
        rows = [r for r in rows if calendar_map.matches(r,f.bu,f.mfg_week,f.location,f.fiscal_month)
                and (not f.day or r['day']==f.day.isoformat()) and (not f.unassigned_only or r.get('unassigned'))]
    if is_cycle():
        rows = [r for r in rows if cycle.matches(r,f.bu,f.cycle_id,f.stage)
                and (not f.day or r['day']==f.day.isoformat())]
    if is_freeze():
        rows = [r for r in rows if freeze.matches(r,f.version_type,f.bucket,f.role)
                and (not f.day or r['day']==f.day.isoformat())]
    if is_template():
        rows = [r for r in rows if templates.matches(r,f.bu,f.template_id,f.rule_item)
                and (not f.day or r['day']==f.day.isoformat())]
    if is_submission():
        rows = [r for r in rows if submission.matches(r,f.cycle_id,f.level_id,f.responsibility)
                and (not f.day or r['day']==f.day.isoformat())]
    if is_quality():
        rows = [r for r in rows if quality.matches(r,f.master_version,f.object_id,f.validity)
                and (not f.day or r['day']==f.day.isoformat())]
        if f.report=='02':
            return quality.difference(rows,f.missing_only)
    if is_trace():
        rows = [r for r in rows if trace.matches(r,f.object_id,f.revision,f.request_no)
                and (not f.day or r['day']==f.day.isoformat())]
        if f.report=='02':
            return trace.difference(rows,f.missing_only)
    if is_comparison():
        rows = [r for r in rows if comparison.matches(r,f.parent_version,f.range_id,f.leaf_key)
                and (not f.day or r['day']==f.day.isoformat())]
        if f.report=='02':
            return comparison.difference(rows,f.inherited_only)
    if f.report=='02':
        cur.execute("""SELECT c.evidence FROM dp.sale_event e JOIN dp.sale_check c
            ON c.id=(e.payload->>'report_id')::uuid WHERE e.model=%s AND e.region=%s AND e.generation=%s""",
            (scope,region,v['doc']['base']))
        prior = cur.fetchone()
        if is_submission():
            return submission.difference(rows,prior['evidence']['rows'] if prior else [],f.overlap_only)
        if is_template():
            return templates.difference(rows,prior['evidence']['rows'] if prior else [],f.override_only)
        if is_freeze():
            return freeze.difference(rows,prior['evidence']['rows'] if prior else [],f.restricted_only)
        if is_cycle():
            return cycle.difference(cur,v,rows,prior['evidence']['rows'] if prior else [],f,
                                    str(cid)==v['doc'].get('report_id'))
        if is_calendar():
            return calendar_map.difference(rows,prior['evidence']['rows'] if prior else [])
        if is_handover():
            return handover.difference(rows,prior['evidence']['rows'] if prior else [])
        if is_demand():
            return demand.difference(rows,prior['evidence']['rows'] if prior else [])
        if is_customer():
            return dict(**customers.difference(rows,prior['evidence']['rows'] if prior else []),groups=customers.rollup(rows))
        if namespace.get()==channels.PREFIX:
            return channels.difference(rows,prior['evidence']['rows'] if prior else [])
        def key(x):
            return tuple(x.get(k) for k in ('country','region','sku','day'))
        old = {key(r):r['result_value'] for r in prior['evidence']['rows']} if prior else {}
        for r in rows:
            r['previous']=old.get(key(r))
        return dict(rows=rows,total=len(rows),banned=sum(r['sale_eligible'] is False for r in rows)
                    if any(r['sale_eligible'] is not None for r in rows) else None)
    passed = sum(not r['code'] for r in rows)
    return dict(rows=rows,total=len(rows),passed=passed,failure=data.get('failure'),
                rate=round(100*passed/len(rows),2) if rows else None)


@shared.get('/reports/{number}')
def report(number:Literal['01','02','03'],scope_id:Code,region:Code,user:Actor,version_id:UUID,
           channel_id:str='',day:date|None=None,unassigned_only:bool=False,
           group_id:str='',period:str='',conflicts_only:bool=False,
           missing_only:bool=False,inherited_only:bool=False,overlap_only:bool=False,override_only:bool=False,restricted_only:bool=False,overdue_only:bool=False,late_only:bool=False,master_version:str='',validity:str='',object_id:str='',revision:str='',request_no:str='',parent_version:str='',range_id:str='',leaf_key:str='',level_id:str='',responsibility:str='',template_id:str='',rule_item:str='',version_type:str='',bucket:str='',role:str='',cycle_id:str='',stage:str='',bu:str='',mfg_week:str='',location:str='',fiscal_month:str='',post:str='',measure_kind:str='',origin:str='',demand_type:str='',unit:str='',unknown_only:bool=False,orphan_only:bool=False,
           sku:str='',code:str='',as_at:AwareDatetime|None=None,check_id:UUID|None=None,
           offset:int=Query(0,ge=0),limit:int=Query(50,ge=1,le=200)):
    region = partition(region)
    with transaction() as cur:
        g = access(cur,scope_id,region,user)
        f = Filter(version_id=version_id,report=number,master_version=master_version,validity=validity,object_id=object_id,revision=revision,request_no=request_no,missing_only=missing_only,inherited_only=inherited_only,parent_version=parent_version,range_id=range_id,leaf_key=leaf_key,overlap_only=overlap_only,level_id=level_id,responsibility=responsibility,override_only=override_only,template_id=template_id,rule_item=rule_item,restricted_only=restricted_only,version_type=version_type,bucket=bucket,role=role,overdue_only=overdue_only,late_only=late_only,cycle_id=cycle_id,stage=stage,bu=bu,mfg_week=mfg_week,location=location,fiscal_month=fiscal_month,post=post,orphan_only=orphan_only,origin=origin,demand_type=demand_type,unit=unit,
                   measure_kind=measure_kind,unknown_only=unknown_only,group_id=group_id,period=period,
                   conflicts_only=conflicts_only,channel_id=channel_id,day=day,unassigned_only=unassigned_only,sku=sku,code=code,as_at=as_at,check_id=check_id)
        result = report_data(cur,g,scope_id,region,f)
        if 'rows' in result:
            result['rows']=result['rows'][offset:offset+limit]
        return result


FIELDS = {'01':'row source_ref field code reason raw','02':'country region sku day first last channel previous result_value source_ref',
          '03':'event_id target seq status created'}


@shared.post('/exports',status_code=202)
def export(scope_id:Code,region:Code,user:Actor,body:Filter,key:Key):
    region = partition(region)
    with transaction() as cur:
        g = access(cur,scope_id,region,user)
        ensure(g['metrics'] and g['download'],'E101')
        filters = body.model_dump(mode='json')
        cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s),hashtext(%s))",(scope_id,region))
        if body.report!='03' and not body.check_id:
            v = version(cur,scope_id,region,body.version_id)
            filters['check_id']=v['doc'].get('report_id')
            body=Filter(**filters)
        cur.execute("""SELECT x.id,r.filters,jsonb_array_length(r.rows) AS count FROM dp.report_snapshot r JOIN dp.report_export x ON x.report_id=r.id
            WHERE model=%s AND region=%s AND actor=%s AND idem=%s""",(scope_id,region,user,key))
        old = cur.fetchone()
        if old:
            ensure(old['filters']==filters,'E108')
            return dict(id=old['id'],count=old['count'])
        data = report_data(cur,g,scope_id,region,body)
        xid = uuid4()
        rid = uuid4()
        rows = jsonable_encoder(data['rows'])
        fields = FIELDS[body.report].split()
        if namespace.get()==channels.PREFIX and body.report=='02':
            fields = ('day ticket_id transaction_line store_id transaction_type channel_id previous result_value '
                      'reason source_ref source_id original_version original_line path').split()
        if is_customer() and body.report=='02':
            fields = ('sold_to_id group_id period day unit children coverage group_target result_value previous '
                      'cross_group reason source_ref source_id upstream snapshot').split()
        if is_quality() and body.report=='02':
            fields = quality.FIELDS + ['missing_keys','multiple_keys','reason','code']
        if is_trace() and body.report=='02':
            fields = trace.FIELDS + ['before_value','after_value','result_value','reason','code']
        if is_comparison() and body.report=='02':
            fields = comparison.FIELDS + ['reason','code','conflict','raw']
        if is_submission() and body.report=='02':
            fields = submission.FIELDS + ['previous','reason','code','conflict','merged_into','escalate_to','raw']
        if is_template() and body.report=='02':
            fields = templates.FIELDS + ['previous','reason','code','conflict','raw']
        if is_freeze() and body.report=='02':
            fields = freeze.FIELDS + ['previous','code','raw']
        if is_cycle() and body.report=='02':
            fields = cycle.FIELDS + ['previous','reason','code','status','overdue','recorded_at','raw']
        if is_calendar() and body.report=='02':
            fields = calendar_map.FIELDS + ['previous','previous_source','reason','code','unassigned','manual','raw']
        if is_handover() and body.report=='02':
            fields = handover.FIELDS + ['previous','reason','code','source_id','orphan']
        if is_demand() and body.report=='02':
            fields = demand.FIELDS + ['previous','reason','code','source_id','conversion']
        if namespace.get() and body.report=='03':
            fields = 'event_id task_id round target due completed_at status seq created'.split()
        if (is_comparison() or is_trace() or is_quality()) and body.report=='03':
            fields += ['release_id','payload_digest','retry_seq','receipt']
        checksum = sha256(render(rows,fields)).hexdigest()
        cur.execute("""INSERT INTO dp.report_snapshot(id,actor,model,region,kind,needs_quantity,needs_file,filters,rows,idem)
            VALUES(%s,%s,%s,%s,%s,false,true,%s,%s,%s)""",
            (rid,user,scope_id,region,feature(),Jsonb(filters),Jsonb(rows),key))
        cur.execute("""INSERT INTO dp.report_export(id,report_id,fields,checksum) VALUES(%s,%s,%s,%s)""",
                    (xid,rid,Jsonb(fields),checksum))
        return dict(id=xid,count=len(data['rows']))


def get_export(xid,user,download):
    with transaction() as cur:
        cur.execute("SELECT r.*,x.fields,x.expires_at AS expires,x.expires_at>now() AS valid FROM dp.report_snapshot r JOIN dp.report_export x ON r.id=x.report_id WHERE x.id=%s AND r.actor=%s AND r.kind=%s",(xid,user,feature()))
        job = one(cur)
        try:
            g = access(cur,job['model'],job['region'],user)
            allowed = g['metrics'] and g['download'] and job['valid']
            v = version(cur,job['model'],job['region'],job['filters']['version_id'])
            if not g['roles'] & {'editor','reviewer'}:
                allowed = allowed and v['state']=='CONFIRMED' and (job['filters']['report']=='03'
                    or job['filters']['check_id']==v['doc'].get('report_id'))
        except HTTPException:
            allowed = False
        audit(cur,user,job['model'],'export.'+str(xid),200 if allowed else 403,uuid4())
    ensure(allowed,'E101')
    if not download:
        return dict(status='ready',expires=job['expires'],count=len(job['rows']))
    return Response(render(job['rows'],job['fields']),media_type='text/csv',
                    headers={'Cache-Control':'no-store','Content-Disposition':f'attachment; filename="sale-{xid}.csv"'})


@shared.get('/exports/{xid}')
def export_status(xid:UUID,user:Actor):
    return get_export(xid,user,False)


@shared.get('/exports/{xid}/download')
def download(xid:UUID,user:Actor):
    return get_export(xid,user,True)


def log_trace_read(request:Request,user:Actor,response:Response):
    # No query values or payloads are copied to the access log.
    if request.method=='GET' or request.url.path.endswith(('/preview','/exports','/history')):
        response.headers['Cache-Control']='no-store'
        status=500
        try:
            yield
            status=response.status_code or 200
        except HTTPException as exc:
            status=exc.status_code
            raise
        finally:
            with transaction() as cur:
                params=request.query_params
                ref=digest(request.path_params,params.get('version_id'),params.get('region'),
                           params.get('request_no'),params.get('request_id'))
                audit(cur,user,params.get('scope_id','-')[:64],
                      request.method+'.'+request.scope['route'].name+'.'+ref,status,uuid4())
    else:
        yield


@trace_api.post('/history')
@trace_api.delete('/history')
@trace_api.put('/history')
@trace_api.patch('/history')
def deny_history_edit(scope_id:Code,region:Code,user:Actor):
    with transaction() as cur:
        access(cur,scope_id,partition(region),user)
    raise HTTPException(403,dict(code='E101',rule='R04',reason='历史日志只读，修改尝试已记录'))


for prefix,api in [('',sales_api),(channels.PREFIX,channel_api),(customers.PREFIX,customer_api),(demand.PREFIX,demand_api),(handover.PREFIX,handover_api),(calendar_map.PREFIX,calendar_api),(cycle.PREFIX,cycle_api),(freeze.PREFIX,freeze_api),(templates.PREFIX,template_api),(submission.PREFIX,submission_api),(comparison.PREFIX,comparison_api),(trace.PREFIX,trace_api),(quality.PREFIX,quality_api)]:
    tag = FEATURES[prefix]
    for routes in (api,shared):
        router.include_router(routes,prefix='/api/dp/v1/features/'+tag.lower().replace('-',''),
                              tags=[tag],dependencies=[Depends(bind(prefix))]+([Depends(log_trace_read)] if prefix==trace.PREFIX else []))
