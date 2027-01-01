"""T07. Only drafts can change. All business intervals are half-open."""
import os
from datetime import date
from uuid import UUID, uuid4
from typing import Annotated
from fastapi import APIRouter, Header, HTTPException, Response
from psycopg import OperationalError
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from app.core.local import connect

router = APIRouter(prefix='/api/dp/v1', tags=['DP-01-001'])
Code = Annotated[str, StringConstraints(strip_whitespace=True,min_length=1,max_length=64)]
Match = Annotated[int,Header(alias='If-Match',gt=0)]
Key = Annotated[str,Header(alias='Idempotency-Key',min_length=1,max_length=128)]

class Data(BaseModel):
    model_config = ConfigDict(extra='forbid',str_strip_whitespace=True)

class Change(Data):
    path_id: Code
    effective_date: date
    target_mtm: Code
    reason: str = Field(min_length=1,max_length=512)

class Save(Change):
    preview_token: UUID

class Edge(Data):
    from_sku: Code
    to_sku: Code
    valid_from: date
    valid_to: date
    approval_ref: str = Field(min_length=1,max_length=128)

class Links(Data):
    substitutions: list[Edge] = Field(max_length=200)

def reject(code, **info):
    raise HTTPException(409 if code in ('E107','E109','E110') else 422,{'code':code,**info})

def split(paths, parents, change):
    old = next((p for p in paths if p['path_id']==change['path_id']),None)
    if not old:
        reject('E107')
    day, target = change['effective_date'],change['target_mtm']
    if not old['valid_from']<=day<old['valid_to']:
        reject('E102',day=day)
    if old['mtm']==target:
        return [old]
    node=parents.get(target)
    if not node or not node.get('family') or not node.get('model_code') or node['start']>day:
        reject('E101',mtm=target,day=day)
    if node['end']<old['valid_to']:
        reject('E101',mtm=target,day=max(day,node['end']))
    after={**old,'mtm':target,'valid_from':day,'reason':change['reason']}
    if day==old['valid_from']:
        return [after]
    return [{**old,'valid_to':day},{**after,'path_id':old['sku']+'@'+day}]

def check_edges(edges,skus):
    # Only edge start dates can introduce a cycle or a duplicate.
    for edge in edges:
        start,end=edge['valid_from'],edge['valid_to']
        if start>=end:
            reject('E102',day=start)
        for sku in (edge['from_sku'],edge['to_sku']):
            if sku not in skus or not skus[sku][0]<=start<end<=skus[sku][1]:
                reject('E101',sku=sku,day=start if sku not in skus or start<skus[sku][0] else skus[sku][1])
    for day in sorted({e['valid_from'] for e in edges}):
        graph={}
        for e in edges:
            if e['valid_from']<=day<e['valid_to']:
                a,b=e['from_sku'],e['to_sku']
                outgoing=graph.setdefault(a,{})
                if b in outgoing:
                    reject('E106',chain=[a,b],kind='duplicate',start=day,end=min(outgoing[b],e['valid_to']))
                outgoing[b]=e['valid_to']
        done=set()
        def visit(node,stack):
            if node in stack:
                chain=stack[stack.index(node):]+[node]
                reject('E106',chain=chain,kind='cycle',start=day,
                       end=min(graph[a][b] for a,b in zip(chain,chain[1:])))
            if node not in done:
                for child in graph.get(node,{}):
                    visit(child,stack+[node])
                done.add(node)
        for node in graph:
            visit(node,[])

def snapshot(row):
    return {k:row[k] for k in ('id','code','model','source_ref','rev','paths','substitutions','catalog','state')}

def run(response,scope,action='read',version=None,rev=None,data=None,key=None):
    if os.getenv('DP_ENV')!='demo':
        raise HTTPException(404)
    actor=os.getenv('DP_PRODUCT_READER','editor')
    rid=uuid4()
    response.headers['Cache-Control']='no-store'
    try:
        with connect() as conn,conn.cursor(row_factory=dict_row) as cur:
            cur.execute("""SELECT role,full_scope FROM dp.grant_scope WHERE tenant='T-DEMO'
                AND bu='MBG' AND model=%s AND actor=%s""",(scope,actor))
            roles={r['role'] if r['full_scope'] else 'limited' for r in cur}
            if not roles:
                raise HTTPException(404)
            if 'editor' not in roles:
                raise HTTPException(403,'E108')
            cur.execute("""SELECT d.*,v.model,v.is_current FROM dp.mapping_draft d
               JOIN dp.product_version v ON v.id=d.base_id
               WHERE v.tenant='T-DEMO' AND v.bu='MBG' AND v.model=%s
               AND (%s::bigint IS NULL OR d.id=%s)
               ORDER BY d.id DESC LIMIT 1 FOR UPDATE OF d""",(scope,version,version))
            row=cur.fetchone()
            if not row:
                raise HTTPException(404)
            did=row['id']
            cur.execute("SELECT paths,substitutions FROM dp.mapping_revision WHERE draft_id=%s AND rev=%s",(did,row['rev']))
            row.update(cur.fetchone())
            if action=='read':
                return snapshot(row)
            payload={'rev':rev,**data.model_dump(mode='json')}
            if key:
                cur.execute("""SELECT payload,rev,request_id FROM dp.mapping_revision
                   WHERE draft_id=%s AND actor=%s AND action=%s AND idem=%s""",(did,actor,action,key))
                previous=cur.fetchone()
                if previous:
                    if previous.pop('payload')!=payload:
                        reject('E109')
                    return previous
            if row['state']!='draft' or not row['is_current'] or row['rev']!=rev:
                reject('E107',current=snapshot(row))
            if action=='links':
                links=payload['substitutions']
                check_edges(links,row['catalog']['skus'])
                if links==row['substitutions']:
                    return {'rev':rev,'unchanged':True}
                row['substitutions']=links
            else:
                inputs={k:v for k,v in payload.items() if k!='preview_token'}
                patches=split(row['paths'],row['catalog']['parents'],inputs)
                idx=next(i for i,p in enumerate(row['paths']) if p['path_id']==inputs['path_id'])
                old=row['paths'][idx]
                if action=='preview':
                    if patches==[old]:
                        return {'unchanged':True,'before':old,'after':patches}
                    token=uuid4()
                    cur.execute("""INSERT INTO dp.mapping_preview VALUES
                      (%s,%s,%s,%s,%s,%s,clock_timestamp()+interval '5 minutes') RETURNING expires""",
                      (token,did,actor,rev,Jsonb(inputs),Jsonb(patches)))
                    return {'preview_token':token,'before':old,'after':patches,**cur.fetchone()}
                cur.execute("""SELECT payload,proposed FROM dp.mapping_preview
                   WHERE token=%s AND draft_id=%s AND actor=%s AND rev=%s AND expires>clock_timestamp()""",
                   (data.preview_token,did,actor,rev))
                proof=cur.fetchone()
                if not proof or proof['payload']!=inputs or proof['proposed']!=patches:
                    reject('E110')
                row['paths'][idx:idx+1]=patches
            cur.execute("""INSERT INTO dp.mapping_revision
             (draft_id,rev,paths,substitutions,actor,action,request_id,idem,payload)
             VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
             (did,rev+1,Jsonb(row['paths']),Jsonb(row['substitutions']),actor,action,rid,key,Jsonb(payload)))
            cur.execute("UPDATE dp.mapping_draft SET rev=rev+1 WHERE id=%s",(did,))
            cur.execute("INSERT INTO dp.audit(request_id,actor,model,action,result) VALUES(%s,%s,%s,%s,'200')",
                        (rid,actor,scope,'DP-01-001.'+action))
            return {'rev':rev+1,'request_id':rid}
    except (OperationalError,RuntimeError,KeyError,OSError):
        raise HTTPException(503,'Service unavailable') from None

@router.get('/mapping-draft')
def draft(response:Response,scope_id:Code):
    return run(response,scope_id)

@router.post('/versions/{version_id}/paths/preview')
def preview(response:Response,scope_id:Code,version_id:int,body:Change,rev:Match):
    return run(response,scope_id,'preview',version_id,rev,body)

@router.post('/versions/{version_id}/paths/split')
def apply(response:Response,scope_id:Code,version_id:int,body:Save,rev:Match,key:Key):
    return run(response,scope_id,'split',version_id,rev,body,key)

@router.put('/versions/{version_id}/substitutions')
def replace(response:Response,scope_id:Code,version_id:int,body:Links,rev:Match,key:Key):
    return run(response,scope_id,'links',version_id,rev,body,key)
