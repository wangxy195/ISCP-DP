"""DP-01-001 P05–08. Local reports and deterministic consumer simulator."""
import csv
import hashlib
import io
from datetime import date
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Response
from fastapi.encoders import jsonable_encoder
from psycopg.types.json import Jsonb
from pydantic import AwareDatetime

from app.modules.approval import Actor, authorize, can_count, require, unique_facts
from app.modules.imports import transaction
from app.modules.mapping import Code, Data, reject
from app.modules.preflight import safe_cell

router = APIRouter(prefix='/api/dp/v1', tags=['DP-01-001'])
COLUMNS = {
    'quality': 'report sku start end code group rows field advice',
    'movement': 'sample id part sku day before after qty unit status',
    'delivery': 'event_id generation target sent_at acked_at attempts status ack_ref last_error',
}


def one(cur):
    row = cur.fetchone()
    if not row:
        raise HTTPException(404)
    return row


def freeze(cur, user, scope, kind, filters, rows, quantity=False):
    rid = uuid4()
    cur.execute("""INSERT INTO dp.report_snapshot(id,actor,model,kind,needs_quantity,needs_file,filters,rows)
        VALUES(%s,%s,%s,%s,%s,%s,%s,%s)""", (rid,user,scope,kind,quantity,kind=='quality',
        Jsonb(jsonable_encoder(filters)),Jsonb(jsonable_encoder(rows))))
    return dict(report_id=rid, rows=rows, filters=filters)


@router.get('/reports/history')
def history(scope_id: Code, user: Actor):
    with transaction() as cur:
        roles,_ = authorize(cur,scope_id,user)
        cur.execute("""SELECT v.id,v.version_code,v.snapshot_id,v.is_current,v.window_from,v.window_to,
            p.event_id,p.generation,p.published_at,p.published_by,p.snapshot->>'content_hash' AS digest,
            t.draft_id,t.report_id FROM dp.product_version v LEFT JOIN dp.mapping_publication p ON p.version_id=v.id
            LEFT JOIN dp.mapping_task t ON t.id=p.task_id
            WHERE v.tenant='T-DEMO' AND v.bu='MBG' AND v.model=%s ORDER BY v.id DESC""",(scope_id,))
        versions = cur.fetchall()
        for v in versions:
            cur.execute("""SELECT actor,action,request_id,created_at FROM dp.mapping_action WHERE draft_id=%s
                UNION ALL SELECT actor,action,request_id,created_at FROM dp.mapping_revision WHERE draft_id=%s
                ORDER BY created_at""",(v['draft_id'],v['draft_id']))
            v['actions'] = cur.fetchall()
        cur.execute("""SELECT i.id,i.filename,i.base_rev,i.status,i.created_at,i.report->'metrics' AS metrics
            FROM dp.mapping_import i JOIN dp.mapping_draft d ON d.id=i.draft_id
            JOIN dp.product_version v ON v.id=d.base_id WHERE v.model=%s AND v.tenant='T-DEMO' AND v.bu='MBG'
            AND i.report IS NOT NULL AND (i.actor=%s OR %s) ORDER BY i.created_at DESC""",
            (scope_id,user,'reviewer' in roles))
        return dict(versions=versions,batches=cur.fetchall(),publisher='publisher' in roles)


@router.get('/reports/quality')
def quality(scope_id: Code, user: Actor, report_id: UUID, sku: str='', code: str='',
            start: date|None=None, end: date|None=None):
    with transaction() as cur:
        roles,_ = authorize(cur,scope_id,user)
        cur.execute("""SELECT i.report,i.actor,i.base_rev,d.rev,d.code,v.window_from,v.window_to,
            i.expires_at<=now() OR d.rev<>i.base_rev OR d.state<>'draft' OR NOT v.is_current AS stale
            FROM dp.mapping_import i JOIN dp.mapping_draft d ON d.id=i.draft_id
            JOIN dp.product_version v ON v.id=d.base_id WHERE v.model=%s AND v.tenant='T-DEMO' AND v.bu='MBG'
            AND i.id=%s AND i.report IS NOT NULL AND (i.actor=%s OR %s)""",(scope_id,report_id,user,'reviewer' in roles))
        b = one(cur)
        lo,hi = start or b['window_from'],end or b['window_to']
        require(b['window_from']<=lo<hi<=b['window_to'],'E102')
        report = b['report']
        metrics = dict(total=0,unique=0,duplicate=0,missing=0)
        for key,a,z,n in report.get('segments',[]):
            if sku and key!=sku:
                continue
            length = max(0,(min(hi,date.fromisoformat(z))-max(lo,date.fromisoformat(a))).days)
            metrics['total'] += length
            metrics['missing' if n==0 else 'unique' if n==1 else 'duplicate'] += length
        if 'segments' not in report and not sku and not start and not end and report['metrics']:
            metrics = report['metrics']
        coverage = round(100*metrics['unique']/metrics['total'],2) if metrics['total'] else None
        file_access = 'editor' in roles and b['actor']==user
        rows = []
        for i,x in enumerate(report['issues'],1):
            if (sku and x['sku']!=sku) or (code and x['code']!=code):
                continue
            if x['start'] and x['end'] and (x['start']>=str(hi) or x['end']<=str(lo)):
                continue
            row = dict(x,report=str(report_id),group=i)
            if not file_access:
                row.pop('raw')
            rows.append(row)
        filters = dict(batch=report_id,version=b['code'],rev=b['base_rev'],sku=sku,code=code,start=lo,end=hi)
        return dict(**freeze(cur,user,scope_id,'quality',filters,rows),metrics=metrics,
                    coverage=coverage,stale=b['stale'],file_access=file_access)


class Comparison(Data):
    base_id: int
    candidate_id: int
    rev: int|None = None
    facts_ref: Code = 'D04'
    unit: Code = '台'
    family: str = ''
    start: date|None = None
    end: date|None = None


def paths(cur,scope,vid,rev=None):
    if rev is not None:
        cur.execute("""SELECT d.rev,r.paths,d.catalog FROM dp.mapping_draft d
            JOIN dp.product_version v ON v.id=d.base_id JOIN dp.mapping_revision r ON (r.draft_id,r.rev)=(d.id,d.rev)
            WHERE v.tenant='T-DEMO' AND v.bu='MBG' AND v.model=%s AND d.id=%s""",(scope,vid))
        d = one(cur)
        require(d['rev']==rev)
        return [dict(p,**{k:d['catalog']['parents'][p['mtm']][k] for k in ('model_code','family')}) for p in d['paths']]
    cur.execute("""SELECT id FROM dp.product_version WHERE tenant='T-DEMO' AND bu='MBG' AND model=%s AND id=%s""",(scope,vid))
    one(cur)
    cur.execute("""SELECT sku,mtm,family,model_code,valid_from::text,valid_to::text
                   FROM dp.product_path WHERE version_id=%s AND in_scope""",(vid,))
    return cur.fetchall()


def resolve(records,sku,day):
    hits = [p for p in records if p['sku']==sku and p['valid_from']<=day<p['valid_to']]
    if len(hits)==1:
        return [hits[0][k] for k in ('family','model_code','mtm')]


@router.post('/reports/movement')
def movement(scope_id: Code, user: Actor, body: Comparison):
    with transaction() as cur:
        authorize(cur,scope_id,user)
        counted = can_count(cur,scope_id,user)
        require(body.base_id!=body.candidate_id or body.rev is not None,'E102')
        lo,hi = str(body.start or date.min),str(body.end or date.max)
        require(lo<hi,'E102')
        old = paths(cur,scope_id,body.base_id)
        new = paths(cur,scope_id,body.candidate_id,body.rev)
        cur.execute("SELECT facts FROM dp.fact_snapshot WHERE model=%s AND ref=%s AND unit=%s",
                    (scope_id,body.facts_ref,body.unit))
        rows,flows = [],{}
        failures = moved = 0
        for f in unique_facts(one(cur)['facts']):
            sku,day = f['sku'],f['day']
            if not lo<=day<hi:
                continue
            a,b = resolve(old,sku,day),resolve(new,sku,day)
            status = 'E111' if f.get('unsplit') else 'OK' if a and b else 'E112'
            src,dst = a and a[0],b and b[0]
            if status!='OK':
                failures += 1
            elif body.family and body.family not in (src,dst):
                continue
            row = dict(sample=body.facts_ref,id=f['id'],part=f.get('part',1),sku=sku,day=day,
                       before=src,after=dst,old_path=a,new_path=b,status=status,unit=body.unit)
            rows.append(row)
            if not counted or status!='OK':
                continue
            q = row['qty'] = f['qty']
            for family in sorted({src,dst}):
                if body.family and body.family!=family:
                    continue
                v = flows.setdefault(family,dict(original=0,incoming=0,outgoing=0,current=0,net=0))
                if family==src:
                    v['original'] += q
                    v['outgoing'] += q if src!=dst else 0
                if family==dst:
                    v['current'] += q
                    v['incoming'] += q if src!=dst else 0
                v['net'] = v['current']-v['original']
            if src!=dst:
                moved += q
        result = freeze(cur,user,scope_id,'movement',body.model_dump(),rows,counted)
        result.update(failures=failures)
        if counted and flows and not failures:
            before = sum(v['original'] for v in flows.values())
            after = sum(v['current'] for v in flows.values())
            result.update(flows=flows,original=before,current=after,moved=moved,net=after-before,
                          conserved=None if body.family else before==after)
        return result


@router.get('/reports/delivery')
def delivery(scope_id: Code, user: Actor, event_id: UUID, as_at: AwareDatetime|None=None, target: str=''):
    with transaction() as cur:
        authorize(cur,scope_id,user)
        cur.execute("""SELECT generation,published_at,coalesce(%s,clock_timestamp()) AS cutoff
            FROM dp.mapping_publication WHERE model=%s AND event_id=%s""",(as_at,scope_id,event_id))
        pub = one(cur)
        cutoff = pub['cutoff']
        if cutoff<pub['published_at']:
            raise HTTPException(404)
        cur.execute("""SELECT o.target,l.* FROM dp.mapping_outbox o LEFT JOIN LATERAL
            (SELECT seq,observed_at,status,attempts,sent_at,last_error,ack_ref,actor FROM dp.delivery_log
             WHERE event_id=o.event_id AND target=o.target AND observed_at<=%s ORDER BY seq DESC LIMIT 1) l
             ON true WHERE o.event_id=%s""",(cutoff,event_id))
        rows = cur.fetchall()
        for row in rows:
            ack = row['observed_at'] if row['ack_ref'] else None
            row.update(event_id=event_id,generation=pub['generation'],status=row['status'] or 'pending',
                       seq=row['seq'] or 0,attempts=row['attempts'] or 0,acked_at=ack,
                       anomaly=bool(ack and (not row['sent_at'] or ack<row['sent_at'])),
                       seconds=int(((ack or cutoff)-pub['published_at']).total_seconds()))
        rows.sort(key=lambda r: (['suspended','failed','queued','pending','acked'].index(r['status']),-r['seconds']))
        selected = [r for r in rows if not target or target==r['target']]
        filters = dict(event_id=event_id,target=target,as_at=cutoff)
        cur.execute("""SELECT target,actor,seq,status,observed_at,last_error FROM dp.delivery_log
                       WHERE event_id=%s AND observed_at<=%s ORDER BY observed_at,seq""",(event_id,cutoff))
        log = cur.fetchall()
        return dict(**freeze(cur,user,scope_id,'delivery',filters,selected),published_at=pub['published_at'],
                    total=len(rows),acked=sum(bool(r['ack_ref']) for r in rows),
                    log=[r for r in log if not target or target==r['target']])


@router.post('/events/{event_id}/{target}/{operation}')
def dispatch(scope_id: Code, user: Actor, event_id: UUID, target: Code,
             operation: Literal['retry','simulate-ack','simulate-timeout'], seq: int):
    with transaction() as cur:
        roles,_ = authorize(cur,scope_id,user)
        require('publisher' in roles,'E108')
        cur.execute("""SELECT o.status,p.task_id FROM dp.mapping_outbox o JOIN dp.mapping_publication p USING(event_id)
            WHERE p.model=%s AND o.event_id=%s AND o.target=%s FOR UPDATE OF o""",(scope_id,event_id,target))
        out = one(cur)
        cur.execute("""SELECT * FROM dp.delivery_log WHERE event_id=%s AND target=%s ORDER BY seq DESC LIMIT 1""",
                    (event_id,target))
        last = cur.fetchone() or dict(seq=0,attempts=0)
        if operation=='simulate-ack' and out['status']=='acked':
            return last
        require(seq==last['seq'])
        attempts = last['attempts']
        ack = error = None
        if operation=='retry':
            require(out['status'] in ('failed','suspended'))
            status,sent,error = 'queued',last['sent_at'],last['last_error']
        else:
            require(out['status'] in ('pending','queued'))
            attempts += 1
            cur.execute("SELECT clock_timestamp() AS sent")
            sent = one(cur)['sent']
            # The simulated receiver commits once even if the sender loses the reply.
            cur.execute("""INSERT INTO dp.consumer_receipt(event_id,target) VALUES(%s,%s)
                           ON CONFLICT DO NOTHING""",(event_id,target))
            if operation=='simulate-ack':
                cur.execute("SELECT ack_ref FROM dp.consumer_receipt WHERE event_id=%s AND target=%s",(event_id,target))
                ack,status = one(cur)['ack_ref'],'acked'
            else:
                status,error = 'suspended' if attempts>=3 else 'failed','回执超时'
                if status=='suspended' and out['task_id']:
                    cur.execute("""INSERT INTO dp.mapping_notice(task_id,kind,recipient)
                        VALUES(%s,%s,'publisher') ON CONFLICT DO NOTHING""",(out['task_id'],'delivery.'+target))
        cur.execute("UPDATE dp.mapping_outbox SET status=%s WHERE event_id=%s AND target=%s",(status,event_id,target))
        cur.execute("""INSERT INTO dp.delivery_log(event_id,target,seq,actor,status,attempts,sent_at,last_error,ack_ref)
            VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
            (event_id,target,seq+1,user,status,attempts,sent,error,ack))
        return one(cur)


class Export(Data):
    report_id: UUID
    fields: list[Code]|None = None
    format: Literal['csv'] = 'csv'


def render(rows,fields):
    buf = io.StringIO(newline='')
    writer = csv.writer(buf,quoting=csv.QUOTE_ALL)
    writer.writerow(fields)
    for row in rows:
        writer.writerow(safe_cell(row[k] if row.get(k) is not None else '') for k in fields)
    return buf.getvalue().encode('utf-8-sig')


def permit(cur,user,report):
    require(report['kind'] in COLUMNS,'E108')
    roles,_ = authorize(cur,report['model'],user)
    require(not report['needs_file'] or 'editor' in roles,'E108')
    require(not report['needs_quantity'] or can_count(cur,report['model'],user),'E108')


@router.post('/exports',status_code=202)
def create_export(user: Actor, body: Export):
    with transaction() as cur:
        cur.execute("SELECT * FROM dp.report_snapshot WHERE id=%s AND actor=%s",(body.report_id,user))
        report = one(cur)
        permit(cur,user,report)
        allowed = [k for k in COLUMNS[report['kind']].split() if k!='qty' or report['needs_quantity']]
        fields = body.fields if body.fields is not None else allowed
        require(fields and set(fields)<=set(allowed),'E108')
        checksum = hashlib.sha256(render(report['rows'],fields)).hexdigest()
        cur.execute("""INSERT INTO dp.report_export(id,report_id,fields,checksum)
            VALUES(%s,%s,%s,%s) RETURNING id,expires_at""",(uuid4(),body.report_id,Jsonb(fields),checksum))
        return dict(**one(cur),status='ready',checksum=checksum,count=len(report['rows']),filters=report['filters'])


def fetch_export(user,xid,download):
    with transaction() as cur:
        cur.execute("""SELECT r.*,x.fields,x.checksum,x.expires_at,x.expires_at>clock_timestamp() AS valid
            FROM dp.report_export x JOIN dp.report_snapshot r ON r.id=x.report_id WHERE x.id=%s""",(xid,))
        report = one(cur)
        try:
            require(report['actor']==user and report['valid'],'E108')
            permit(cur,user,report)
        except HTTPException:
            allowed = False
        else:
            allowed = True
        cur.execute("INSERT INTO dp.audit(request_id,actor,model,action,result) VALUES(%s,%s,%s,%s,%s)",
                    (uuid4(),user,report['model'],'DP-01-001.export.'+str(xid),'200' if allowed else '403'))
    if not allowed:
        raise HTTPException(403,'E108')
    if not download:
        return dict(id=xid,status='ready',expires_at=report['expires_at'],checksum=report['checksum'],
                    count=len(report['rows']),filters=report['filters'])
    return Response(render(report['rows'],report['fields']),media_type='text/csv',
                    headers={'Content-Disposition':f'attachment; filename="{xid}.csv"','Cache-Control':'no-store'})


@router.get('/exports/{xid}')
def export_status(user: Actor, xid: UUID):
    return fetch_export(user,xid,False)


@router.get('/exports/{xid}/download')
def download(user: Actor, xid: UUID):
    return fetch_export(user,xid,True)
