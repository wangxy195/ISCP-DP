"""DP-01-001 P03. Durable CSV queue, read-only preflight and explicit full replacement."""
from contextlib import contextmanager
import hashlib
import json
import os
from typing import Literal
from uuid import UUID,uuid4
from fastapi import APIRouter,HTTPException,Request,Response
from fastapi.concurrency import run_in_threadpool
from psycopg import OperationalError
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from app.core.local import connect
from app.modules.mapping import Code,Data,Key,Match,check_edges,reject
from app.modules.preflight import check,export,MAX_BYTES,failed,issue

router=APIRouter(prefix='/api/dp/v1',tags=['DP-01-001'])
RULE='P03-1'

def digest(*values):
    return hashlib.sha256(json.dumps(values,sort_keys=True,default=str).encode()).hexdigest()

def actor():
    if os.getenv('DP_ENV')!='demo':
        raise HTTPException(404)
    return os.getenv('DP_PRODUCT_READER','editor')

@contextmanager
def transaction():
    try:
        with connect() as conn,conn.cursor(row_factory=dict_row) as cur:
            yield cur
    except (OperationalError,RuntimeError,OSError):
        raise HTTPException(503,'Service unavailable') from None

def context(cur,version,user,lock=False):
    if lock:
        # Obtain the draft lock before reading its revision in a fresh statement.
        cur.execute('SELECT id FROM dp.mapping_draft WHERE id=%s FOR UPDATE',(version,))
    cur.execute("""SELECT d.*,v.window_from,v.window_to,v.model,v.is_current,r.paths,r.substitutions
      FROM dp.mapping_draft d JOIN dp.product_version v ON v.id=d.base_id
      JOIN dp.mapping_revision r ON (r.draft_id,r.rev)=(d.id,d.rev)
      WHERE d.id=%s AND v.tenant='T-DEMO' AND v.bu='MBG'""",(version,))
    d=cur.fetchone()
    if not d:
        raise HTTPException(404)
    cur.execute("""SELECT role,full_scope FROM dp.grant_scope WHERE tenant='T-DEMO' AND bu='MBG'
                  AND model=%s AND actor=%s""",(d['model'],user))
    roles={r['role'] if r['full_scope'] else 'limited' for r in cur}
    if not roles:
        raise HTTPException(404)
    if 'editor' not in roles:
        raise HTTPException(403,'E108')
    d['source_hash']=digest(RULE,d['source_ref'],d['catalog'],d['window_from'],d['window_to'])
    return d

def invalid(b,d):
    return (d['rev']!=b['base_rev'] or d['state']!='draft' or not d['is_current']
            or d['source_hash']!=b['source_hash'] or d['catalog'].get('revoked'))

def audit(cur,user,d,action,rid):
    cur.execute("INSERT INTO dp.audit(request_id,actor,model,action,result) VALUES(%s,%s,%s,%s,'200')",
                (rid,user,d['model'],'DP-01-001.'+action))

def enqueue(version,scope,rev,key,name,raw):
    user=actor()
    sha=hashlib.sha256(raw).hexdigest()
    with transaction() as cur:
        d=context(cur,version,user,True)
        if scope!=d['model']:
            raise HTTPException(404)
        cur.execute("SELECT * FROM dp.mapping_import WHERE actor=%s AND draft_id=%s AND idem=%s",(user,version,key))
        old=cur.fetchone()
        if old:
            if (sha,rev,name)!=(old['file_hash'],old['base_rev'],old['filename']):
                reject('E109')
            return {'id':old['id']}
        if d['rev']!=rev or d['state']!='draft' or not d['is_current']:
            reject('E107')
        if d['catalog'].get('revoked'):
            reject('E110')
        batch=uuid4()
        cur.execute("""INSERT INTO dp.mapping_import(id,draft_id,actor,base_rev,source_hash,
          filename,raw_data,file_hash,idem) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
          (batch,version,user,rev,d['source_hash'],name,raw,sha,key))
        audit(cur,user,d,'upload',batch)
        return {'id':batch}

@router.post('/versions/{version_id}/imports',status_code=202,
             openapi_extra={'requestBody':{'required':True,'content':{'text/csv':{'schema':{'type':'string','format':'binary'}}}}})
async def upload(request:Request,version_id:int,scope_id:Code,filename:str,template:Literal['MAP-V1'],
                 mode:Literal['replace'],rev:Match,key:Key):
    actor()
    if (not filename.lower().endswith('.csv') or len(filename)>255 or '\x00' in filename
            or request.headers.get('content-type','').split(';')[0]!='text/csv'):
        raise HTTPException(400,'UTF-8 CSV required')
    raw=bytearray()
    async for part in request.stream():
        if len(raw)+len(part)>MAX_BYTES:
            raise HTTPException(413)
        raw.extend(part)
    return await run_in_threadpool(enqueue,version_id,scope_id,rev,key,filename,bytes(raw))

def signature(b,report):
    return digest(RULE,b['id'],b['file_hash'],b['draft_id'],b['base_rev'],b['source_hash'],report)

def process_one():
    with transaction() as cur:
        cur.execute("""WITH candidate AS (
          SELECT id FROM dp.mapping_import WHERE status='RECEIVED'
          OR (status='CHECKING' AND started<now()-interval '4 minutes')
          ORDER BY created_at LIMIT 1 FOR UPDATE SKIP LOCKED)
          UPDATE dp.mapping_import b SET status='CHECKING',started=clock_timestamp()
          FROM candidate c WHERE b.id=c.id RETURNING b.*""")
        b=cur.fetchone()
        if not b:
            return False
    try:
        with transaction() as cur:
            d=context(cur,b['draft_id'],b['actor'])
        if invalid(b,d):
            report=failed(issue('E110','revision','草稿或来源已变化，请重新预检'))
        else:
            report=check(bytes(b['raw_data']),d)
    except HTTPException as exc:
        if exc.status_code not in (403,404):
            raise
        report=failed(issue('E108','scope','授权已变更'))
    with transaction() as cur:
        cur.execute("""UPDATE dp.mapping_import SET status=%s,report=%s,digest=%s,
          expires_at=clock_timestamp()+interval '30 minutes' WHERE id=%s AND started=%s AND status='CHECKING'""",
          ('REJECTED' if report['issues'] else 'READY',Jsonb(report),signature(b,report),b['id'],b['started']))
    return True

def lookup(cur,batch,lock=False):
    cur.execute("""SELECT *, expires_at<=clock_timestamp() AS expired,
                 octet_length(raw_data) AS bytes FROM dp.mapping_import WHERE id=%s AND actor=%s"""
                 +(' FOR UPDATE' if lock else ''),(batch,actor()))
    b=cur.fetchone()
    if not b:
        raise HTTPException(404)
    return b

@router.get('/batches/{batch_id}')
def read(batch_id:UUID,response:Response):
    response.headers['Cache-Control']='no-store'
    with transaction() as cur:
        b=lookup(cur,batch_id)
        d=context(cur,b['draft_id'],b['actor'])
        if b['status']=='READY' and (b['expired'] or invalid(b,d)):
            b['status']='EXPIRED'
        if b['report']:
            b['report'].pop('paths')
        return {k:b[k] for k in ('id','draft_id','base_rev','status','bytes','filename','expires_at',
                                 'report','digest','receipt','file_hash')}

@router.get('/batches/{batch_id}/errors.csv')
def download(batch_id:UUID):
    with transaction() as cur:
        b=lookup(cur,batch_id)
        d=context(cur,b['draft_id'],b['actor'])
        if b['status']!='REJECTED' or b['expired']:
            reject('E110')
        audit(cur,b['actor'],d,'errors.'+str(batch_id),uuid4())
        return Response(export(b['report']['issues']),media_type='text/csv',
            headers={'Content-Disposition':f'attachment; filename="issues-{batch_id}.csv"','Cache-Control':'no-store'})

class Confirm(Data):
    digest:str
    confirm:Literal[True]
    acknowledge_w201:bool=False

@router.post('/versions/{version_id}/imports/{batch_id}/apply')
def apply(version_id:int,batch_id:UUID,body:Confirm,rev:Match,key:Key):
    user=actor()
    with transaction() as cur:
        b=lookup(cur,batch_id,True)
        if b['draft_id']!=version_id:
            raise HTTPException(404)
        d=context(cur,version_id,user,True)
        payload=dict(batch=str(batch_id),rev=rev,digest=body.digest,acknowledge_w201=body.acknowledge_w201)
        cur.execute("""SELECT payload FROM dp.mapping_revision
              WHERE draft_id=%s AND actor=%s AND action='import' AND idem=%s""",(version_id,user,key))
        prior=cur.fetchone()
        if prior and prior['payload']!=payload:
            reject('E109')
        if b['status']=='APPLIED':
            if b['digest']!=body.digest or rev!=b['base_rev'] or (b['report']['warnings'] and not body.acknowledge_w201):
                reject('E109')
            return b['receipt']
        if b['base_rev']!=rev or d['rev']!=rev:
            reject('E107')
        if (b['status']!='READY' or b['expired'] or invalid(b,d) or b['digest']!=body.digest
            or signature(b,b['report'])!=body.digest or b['report']['issues'] or not b['report']['paths']):
            reject('E110')
        if b['report']['warnings'] and not body.acknowledge_w201:
            raise HTTPException(422,{'code':'W201'})
        check_edges(d['substitutions'],d['catalog']['skus'])
        rid=uuid4()
        paths=b['report']['paths']
        cur.execute("""INSERT INTO dp.mapping_revision
            (draft_id,rev,paths,substitutions,actor,action,request_id,idem,payload)
            VALUES (%s,%s,%s,%s,%s,'import',%s,%s,%s)""",
            (version_id,rev+1,Jsonb(paths),Jsonb(d['substitutions']),user,rid,key,Jsonb(payload)))
        cur.execute("UPDATE dp.mapping_draft SET rev=rev+1 WHERE id=%s AND rev=%s",(version_id,rev))
        if cur.rowcount!=1:
            reject('E107')
        receipt=dict(rev=rev+1,request_id=str(rid),rows=len(paths))
        cur.execute("""UPDATE dp.mapping_import SET status='APPLIED',receipt=%s
            WHERE id=%s AND expires_at>clock_timestamp()""",(Jsonb(receipt),batch_id))
        if cur.rowcount!=1:
            reject('E110')
        audit(cur,user,d,'import',rid)
        return receipt
