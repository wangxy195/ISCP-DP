"""P04. Commands serialize on scope then draft. Only local demo identities are accepted."""
import csv
import io
import os
from collections import Counter
from datetime import datetime,timedelta
from typing import Annotated,Literal
from uuid import UUID,uuid4
from zoneinfo import ZoneInfo
from fastapi import APIRouter,Header,HTTPException,Response,Request
from psycopg.types.json import Jsonb
from pydantic import Field
from app.modules.imports import transaction,digest
from app.modules.mapping import Code,Data,Key,Match,reject
from app.modules.preflight import check,HEADER

router=APIRouter(prefix='/api/dp/v1',tags=['DP-01-001'])
Actor=Annotated[str,Header(alias='X-Demo-Actor',pattern='^[a-z0-9]{1,32}$')]
RULE='DP-01-001/P04-1'
SH=ZoneInfo('Asia/Shanghai')

class Command(Data):
    report_id:UUID|None=None
    content_hash:str=''
    task_id:UUID|None=None
    task_rev:int=0
    round_no:int=0
    note:str=Field(default='',max_length=500)
    issue:str=Field(default='',max_length=300)
    acknowledge:bool=False
    decision:Literal['approve','return','withdraw','reopen','revoke']|None=None
    recipient:str=''
    base_id:int|None=None
    generation:int|None=None

def deadline(now,hours):
    # Demo calendar, Monday–Friday, 09:00–17:00 Asia/Shanghai.
    t=now.astimezone(SH)
    remain=timedelta(hours=hours)
    while remain:
        start=t.replace(hour=9,minute=0,second=0,microsecond=0)
        end=start+timedelta(hours=8)
        if t.weekday()>=5 or t>=end:
            t=start+timedelta(days=1)
            continue
        t=max(t,start)
        step=min(remain,end-t)
        t+=step
        remain-=step
    return t

def require(ok,code='E107'):
    if not ok:
        if code=='E108':
            raise HTTPException(403,code)
        if code=='E114':
            raise HTTPException(409,code)
        reject(code)

def fingerprint(d):
    return digest(RULE,d['id'],d['base_id'],d['code'],d['rev'],d['window_from'],d['window_to'],
                  d['catalog'],d['source_ref'],d['paths'],d['substitutions'])

def unique_facts(facts):
    seen = {}
    for i,f in enumerate(facts,1):
        key = (f['id'],f.get('part',1))
        if key in seen:
            if seen[key][1]!=f:
                reject('E113',rows=[seen[key][0],i])
            continue
        seen[key] = (i,f)
    return [f for _,f in seen.values()]


def evidence(cur,d,policy):
    buf=io.StringIO(newline='')
    writer=csv.writer(buf)
    writer.writerow(HEADER)
    for p in d['paths']:
        writer.writerow([p['sku'],p['mtm'],p['valid_from'],p['valid_to'],p.get('reason','基版继承')])
    report=check(buf.getvalue().encode(),d)
    require(not report['issues'] and report['metrics']['unique']==report['metrics']['total'],'E104')
    before,after=Counter(),Counter()
    rows=[]
    for fact in unique_facts(policy['facts']):
        require(not fact.get('unsplit'),'E111')
        day,sku,qty=fact['day'],fact['sku'],fact['qty']
        cur.execute("""SELECT family FROM dp.product_path WHERE version_id=%s AND sku=%s
            AND valid_from<=%s AND valid_to>%s AND in_scope""",(d['base_id'],sku,day,day))
        prior=cur.fetchall()
        new=[p for p in d['paths'] if p['sku']==sku and p['valid_from']<=day<p['valid_to']]
        require(len(prior)==len(new)==1,'E112')
        src=prior[0]['family']
        dst=d['catalog']['parents'][new[0]['mtm']]['family']
        before[src]+=qty
        after[dst]+=qty
        rows.append({**fact,'before':src,'after':dst})
    require(rows and before.total()==after.total(),'E112')
    return dict(rule=RULE,metrics=report['metrics'],warnings=report['warnings'],facts=rows,
                before=dict(before),after=dict(after),total=after.total(),
                moved=sum(r['qty'] for r in rows if r['before']!=r['after']))

def can_count(cur,scope,user):
    cur.execute("""SELECT 1 FROM dp.grant_scope WHERE tenant='T-DEMO' AND bu='MBG'
                   AND model=%s AND actor=%s AND full_scope AND quantity""",(scope,user))
    return bool(cur.fetchone())

def authorize(cur,scope,user,*,allow_partial=False):
    if os.getenv('DP_ENV')!='demo':
        raise HTTPException(404)
    cur.execute("SELECT actor,role,full_scope FROM dp.grant_scope WHERE tenant='T-DEMO' AND bu='MBG' AND model=%s",(scope,))
    grants=cur.fetchall()
    roles={g['role'] for g in grants if g['actor']==user and g['full_scope']}
    if not roles and allow_partial and any(g['actor']==user for g in grants):
        return {'limited'},set()
    if not roles:
        if any(g['actor']==user for g in grants):
            raise HTTPException(403,'E108')
        raise HTTPException(404)
    return roles,{g['actor'] for g in grants if g['role']=='reviewer' and g['full_scope']}

def policy_for(cur,scope,lock=False):
    cur.execute("""SELECT * FROM dp.mapping_policy WHERE tenant='T-DEMO' AND bu='MBG' AND model=%s"""
                +(' FOR UPDATE' if lock else ''),(scope,))
    policy=cur.fetchone()
    require(policy,'E114')
    return policy

def load(cur,scope,version=None,lock=False):
    if lock:
        cur.execute("""SELECT d.id FROM dp.mapping_draft d JOIN dp.product_version v ON v.id=d.base_id
          WHERE d.id=%s AND v.model=%s AND v.tenant='T-DEMO' AND v.bu='MBG' FOR UPDATE OF d""",(version,scope))
        if not cur.fetchone():
            raise HTTPException(404)
    cur.execute("""SELECT d.*,v.is_current,v.version_code AS base_code,v.window_from,v.window_to,
       r.paths,r.substitutions FROM dp.mapping_draft d JOIN dp.product_version v ON v.id=d.base_id
       JOIN dp.mapping_revision r ON (r.draft_id,r.rev)=(d.id,d.rev)
       WHERE v.model=%s AND v.tenant='T-DEMO' AND v.bu='MBG' AND (%s::bigint IS NULL OR d.id=%s)
       ORDER BY d.id DESC LIMIT 1""",(scope,version,version))
    d=cur.fetchone()
    if not d:
        raise HTTPException(404)
    cur.execute("SELECT DISTINCT actor FROM dp.mapping_revision WHERE draft_id=%s",(d['id'],))
    d['editors']={r['actor'] for r in cur}
    return d

def latest(cur,did):
    cur.execute("SELECT * FROM dp.mapping_task WHERE draft_id=%s ORDER BY round_no DESC LIMIT 1",(did,))
    return cur.fetchone()

def report_for(cur,d,task):
    if task and d['state']!='draft':
        cur.execute("SELECT * FROM dp.mapping_check WHERE id=%s",(task['report_id'],))
    else:
        cur.execute("""SELECT * FROM dp.mapping_check WHERE draft_id=%s AND rev=%s
                       ORDER BY created_at DESC LIMIT 1""",(d['id'],d['rev']))
    return cur.fetchone()

@router.get('/mapping-review')
def view(scope_id:Code,user:Actor,response:Response):
    response.headers['Cache-Control']='no-store'
    with transaction() as cur:
        roles,candidates=authorize(cur,scope_id,user)
        policy=policy_for(cur,scope_id)
        d=load(cur,scope_id)
        task=latest(cur,d['id'])
        report=report_for(cur,d,task)
        if report and not can_count(cur,scope_id,user):
            proof=report['evidence']
            for key in ('total','moved','before','after'):
                proof.pop(key,None)
            for row in proof['facts']:
                row.pop('qty',None)
        eligible=candidates-d['editors']-({task['submitter']} if task else set())
        cur.execute("""SELECT event_id,version_id,generation FROM dp.mapping_publication WHERE task_id=%s""",
                    (task['id'] if task else None,))
        publication=cur.fetchone()
        cur.execute("""SELECT round_no,owner_name,status,decision,issue FROM dp.mapping_task
               WHERE draft_id=%s ORDER BY round_no DESC""",(d['id'],))
        return dict(draft={k:d[k] for k in ('id','rev','code','base_id','base_code','source_ref','state')},
                    generation=policy['generation'],roles=sorted(roles),candidates=sorted(eligible),
                    task=task,report=report,publication=publication,history=cur.fetchall())

def notice(cur,task,kind,to):
    cur.execute("""INSERT INTO dp.mapping_notice(task_id,kind,recipient)
                   VALUES(%s,%s,%s) ON CONFLICT DO NOTHING""",(task,kind,to))

def reminders():
    """One internal reminder per task, time window and recipient. Never approves."""
    with transaction() as cur:
        cur.execute("""SELECT id,owner_name,due_at<=now() AS late FROM dp.mapping_task
           WHERE status IN ('waiting','claimed') AND remind_at<=now() FOR UPDATE SKIP LOCKED""")
        for row in cur.fetchall():
            to=row['owner_name'] or 'reviewer-group'
            notice(cur,row['id'],'overdue' if row['late'] else 'due-soon',to)
            if row['late']:
                notice(cur,row['id'],'overdue','review-lead')

def emit(cur,event):
    cur.executemany("INSERT INTO dp.mapping_outbox(event_id,target) VALUES(%s,%s)",
                    [(event,'DP-05'),(event,'SP')])

def publish(cur,d,t,policy,user,scope,report):
    cur.execute("UPDATE dp.product_version SET is_current=false WHERE id=%s AND is_current",(d['base_id'],))
    require(cur.rowcount==1)
    cur.execute("""INSERT INTO dp.product_version(tenant,bu,model,version_code,snapshot_id,window_from,window_to,is_current)
         VALUES('T-DEMO','MBG',%s,%s,%s,%s,%s,true) RETURNING id""",
         (scope,d['code'],d['source_ref'],d['window_from'],d['window_to']))
    version=cur.fetchone()['id']
    for p in d['paths']:
        parent=d['catalog']['parents'][p['mtm']]
        attrs=d['catalog']['attributes'][p['sku']]
        cur.execute("""INSERT INTO dp.product_path(version_id,sku,family,model_code,mtm,valid_from,valid_to,
           in_scope,color,memory,storage) VALUES (%s,%s,%s,%s,%s,%s,%s,true,%s,%s,%s)""",
           (version,p['sku'],parent['family'],parent['model_code'],p['mtm'],p['valid_from'],p['valid_to'],
            attrs['color'],str(attrs['memory_gb'])+' GB',str(attrs['storage_gb'])+' GB'))
    generation=policy['generation']+1
    cur.execute("UPDATE dp.mapping_policy SET generation=%s WHERE model=%s",(generation,scope))
    event=uuid4()
    frozen=dict(paths=d['paths'],substitutions=d['substitutions'],catalog=d['catalog'],
                source=d['source_ref'],rev=d['rev'],content_hash=report['content_hash'])
    cur.execute("""INSERT INTO dp.mapping_publication(event_id,version_id,task_id,model,generation,published_by,snapshot)
        VALUES(%s,%s,%s,%s,%s,%s,%s)""",(event,version,t['id'],scope,generation,user,Jsonb(frozen)))
    cur.execute("UPDATE dp.mapping_task SET status='published',task_rev=task_rev+1 WHERE id=%s",(t['id'],))
    cur.execute("UPDATE dp.mapping_draft SET state='published' WHERE id=%s",(d['id'],))
    emit(cur,event)
    return dict(event_id=str(event),generation=generation,version_id=version)

def execute(cur,scope,user,roles,candidates,policy,d,op,b,key):
    did=d['id']
    t=latest(cur,did)
    report=report_for(cur,d,t)
    if op in ('checks','submit','reopen','withdraw'):
        require('editor' in roles,'E108')
    if op in ('claim','transfer','approve','return','revoke'):
        require('reviewer' in roles and user not in d['editors'] and t and t['submitter']!=user,'E108')
    if op=='publish':
        require('publisher' in roles,'E108')
    if op not in ('return','reopen','withdraw','revoke'):
        require(d['is_current'])
        require(not d['catalog'].get('revoked'),'E110')
    if op=='checks':
        require(d['state']=='draft')
        proof=evidence(cur,d,policy)
        rid=uuid4()
        cur.execute("""INSERT INTO dp.mapping_check(id,draft_id,rev,content_hash,generation,evidence)
          VALUES(%s,%s,%s,%s,%s,%s)""",(rid,did,d['rev'],fingerprint(d),policy['generation'],Jsonb(proof)))
        return dict(report_id=str(rid))
    if op in ('approve','submit','publish'):
        require(report and report['id']==b.report_id and report['rev']==d['rev']
            and report['content_hash']==b.content_hash==fingerprint(d)
            and policy['generation']==report['generation'])
    if op=='submit':
        require(d['state']=='draft')
        require(not report['evidence']['warnings'] or b.acknowledge,'W201')
        eligible=candidates-d['editors']-{user}
        require(eligible and policy['calendar']=='SH-DEMO','E114')
        task=uuid4()
        now=datetime.now(SH)
        n=t['round_no']+1 if t else 1
        cur.execute("""INSERT INTO dp.mapping_task(id,draft_id,round_no,report_id,submitter,status,due_at,remind_at)
           VALUES (%s,%s,%s,%s,%s,'waiting',%s,%s)""",
           (task,did,n,report['id'],user,deadline(now,8),deadline(now,6)))
        cur.execute("UPDATE dp.mapping_draft SET state='in_review' WHERE id=%s",(did,))
        for person in eligible:
            notice(cur,task,'review',person)
        return dict(task_id=str(task),round_no=n)
    require(t and (t['id'],t['round_no'],t['task_rev'])==(b.task_id,b.round_no,b.task_rev))
    if op=='claim':
        require(d['state']=='in_review' and t['status']=='waiting')
        cur.execute("""UPDATE dp.mapping_task SET status='claimed',owner_name=%s,task_rev=task_rev+1
                       WHERE id=%s""",(user,t['id']))
    elif op=='transfer':
        require(t['status']=='claimed' and t['owner_name']==user)
        require(b.recipient in candidates-d['editors']-{user,t['submitter']},'E108')
        require(b.note,'REASON')
        cur.execute("UPDATE dp.mapping_task SET owner_name=%s,task_rev=task_rev+1 WHERE id=%s",(b.recipient,t['id']))
        notice(cur,t['id'],'transfer',b.recipient)
    elif op in ('return','approve','revoke'):
        require(t['owner_name']==user,'E108')
        if op=='revoke':
            require(d['state']=='approved' and t['status']=='approved')
        else:
            require(d['state']=='in_review' and t['status']=='claimed')
        if op!='approve':
            require(b.note and (op=='revoke' or b.issue),'REASON')
        state='approved' if op=='approve' else 'returned'
        cur.execute("""UPDATE dp.mapping_task SET status=%s,decision=%s,issue=%s,decided_at=now(),
           task_rev=task_rev+1 WHERE id=%s""",(state,b.note,b.issue,t['id']))
        cur.execute("UPDATE dp.mapping_draft SET state=%s WHERE id=%s",(state,did))
        notice(cur,t['id'],state,'publisher' if op=='approve' else t['submitter'])
    elif op in ('reopen','withdraw'):
        if op=='withdraw':
            require(d['state']=='in_review' and user==t['submitter'])
            cur.execute("UPDATE dp.mapping_task SET status='withdrawn',task_rev=task_rev+1 WHERE id=%s",(t['id'],))
        else:
            require(d['state']=='returned')
        require(b.note,'REASON')
        cur.execute("""INSERT INTO dp.mapping_revision(draft_id,rev,paths,substitutions,actor,action,request_id,idem,payload)
            VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)""",(did,d['rev']+1,Jsonb(d['paths']),Jsonb(d['substitutions']),
            user,op,uuid4(),key,Jsonb({'note':b.note})))
        cur.execute("UPDATE dp.mapping_draft SET state='draft',rev=rev+1 WHERE id=%s",(did,))
    elif op=='publish':
        require(d['state']=='approved' and t['status']=='approved' and t['owner_name']
                and t['owner_name'] not in d['editors']|{t['submitter']}
                and b.base_id==d['base_id'] and b.generation==policy['generation'])
        return publish(cur,d,t,policy,user,scope,report)
    else:
        raise HTTPException(400)
    return dict(task_id=str(t['id']))

def dispatch(scope,user,version,rev,key,op,b):
    rid=uuid4()
    with transaction() as cur:
        roles,candidates=authorize(cur,scope,user)
        policy=policy_for(cur,scope,True)
        d=load(cur,scope,version,True)
        payload={'rev':rev,**b.model_dump(mode='json')}
        cur.execute("""SELECT payload,result FROM dp.mapping_action WHERE draft_id=%s AND actor=%s
                    AND action=%s AND idem=%s""",(version,user,op,key))
        prior=cur.fetchone()
        if prior:
            require(prior['payload']==payload,'E109')
            return prior['result']
        require(d['rev']==rev)
        try:
            with cur.connection.transaction():
                result=execute(cur,scope,user,roles,candidates,policy,d,op,b,key)
        except HTTPException as exc:
            if exc.status_code!=403:
                raise
            denial=exc
            status='403'
        else:
            status='200'
            result['request_id']=str(rid)
            cur.execute("""INSERT INTO dp.mapping_action(request_id,draft_id,actor,action,idem,payload,result)
               VALUES(%s,%s,%s,%s,%s,%s,%s)""",(rid,version,user,op,key,Jsonb(payload),Jsonb(result)))
        cur.execute("INSERT INTO dp.audit(request_id,actor,model,action,result) VALUES(%s,%s,%s,%s,%s)",
                    (rid,user,scope,'DP-01-001.'+op,status))
    if status=='403':
        raise denial
    return result

@router.post('/versions/{version_id}/checks')
def checks(version_id:int,scope_id:Code,user:Actor,rev:Match,key:Key):
    return dispatch(scope_id,user,version_id,rev,key,'checks',Command())

@router.post('/versions/{version_id}/submit')
def submit(version_id:int,scope_id:Code,user:Actor,rev:Match,key:Key,body:Command):
    return dispatch(scope_id,user,version_id,rev,key,'submit',body)

@router.post('/tasks/{task_id}/claim')
@router.post('/tasks/{task_id}/transfer')
def task(task_id:UUID,version_id:int,scope_id:Code,user:Actor,rev:Match,key:Key,body:Command,request:Request):
    require(task_id==body.task_id)
    return dispatch(scope_id,user,version_id,rev,key,request.url.path.split('/')[-1],body)

@router.post('/versions/{version_id}/review')
def review(version_id:int,scope_id:Code,user:Actor,rev:Match,key:Key,body:Command):
    require(body.decision in ('approve','return'))
    return dispatch(scope_id,user,version_id,rev,key,body.decision,body)

@router.post('/versions/{version_id}/transition')
def transition(version_id:int,scope_id:Code,user:Actor,rev:Match,key:Key,body:Command):
    require(body.decision in ('withdraw','reopen','revoke'))
    return dispatch(scope_id,user,version_id,rev,key,body.decision,body)

@router.post('/versions/{version_id}/publish')
def publish_version(version_id:int,scope_id:Code,user:Actor,rev:Match,key:Key,body:Command):
    return dispatch(scope_id,user,version_id,rev,key,'publish',body)
