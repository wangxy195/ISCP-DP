"""DP-01-001 F07. Only released paths participate in plan resolution."""
from collections import defaultdict
from datetime import date, timedelta
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Header, HTTPException, Response
from psycopg.types.json import Jsonb
from pydantic import Field

from app.modules.approval import Actor, authorize, require
from app.modules.imports import transaction
from app.modules.mapping import Code, Data, reject

router = APIRouter(prefix='/api/dp/v1', tags=['DP-01-001'])


class InputRow(Data):
    row: int = Field(gt=0, strict=True)
    sku_code: Code | None = None
    product_level: Code = 'SKU'
    product_code: Code | None = None
    as_of: date
    end_exclusive: date | None = None


class Resolution(Data):
    scope_code: Code
    version_code: Code
    batch: Code | None = None
    rows: list[InputRow] = Field(min_length=1, max_length=1000)


def resolve_row(item, version, paths):
    def failure(code, **details):
        return dict(row=item.row, status='ERROR', code=code, **details)

    start = item.as_of
    if not version['window_from'] <= start < version['window_to']:
        return failure('E102')
    end = item.end_exclusive or start + timedelta(days=1)
    if not start < end <= version['window_to']:
        return failure('E102')
    if item.product_level != 'SKU' or not item.sku_code or item.product_code not in (None,item.sku_code):
        return failure('E112')

    cursor = start
    hits = []
    for path in paths:
        a,b = max(start,path['valid_from']), min(end,path['valid_to'])
        if a >= b:
            continue
        if a != cursor:
            return failure('E103' if a < cursor else 'E112')
        hits.append(path)
        cursor = b
    if cursor != end:
        return failure('E112')
    if len(hits)>1:
        return failure('E111', split_dates=[p['valid_from'].isoformat() for p in hits[1:]])
    p = hits[0]
    return dict(row=item.row, status='OK', sku_code=item.sku_code, family_code=p['family'],
                model_code=p['model_code'], mtm_code=p['mtm'],
                path_ref=f"{version['id']}/{item.sku_code}/{p['valid_from']}")


@router.post('/resolve')
def resolve(body: Resolution, user: Actor, response: Response,
            request_id: Annotated[UUID | None, Header(alias='X-Request-ID')] = None):
    scope = body.scope_code
    rid = request_id or uuid4()
    inputs = body.model_dump(mode='json')
    with transaction() as cur:
        authorize(cur,scope,user)
        cur.execute("""SELECT id,window_from,window_to,snapshot_id FROM dp.product_version
            WHERE tenant='T-DEMO' AND bu='MBG' AND model=%s AND version_code=%s""",(scope,body.version_code))
        version = cur.fetchone()
        if not version:
            raise HTTPException(404)
        if len({r.row for r in body.rows}) != len(body.rows):
            reject('E109')
        cur.execute("""SELECT sku,family,model_code,mtm,valid_from,valid_to FROM dp.product_path
            WHERE version_id=%s AND in_scope AND sku=ANY(%s) ORDER BY sku,valid_from""",
            (version['id'],list({r.sku_code for r in body.rows if r.sku_code})))
        paths = defaultdict(list)
        for path in cur:
            paths[path['sku']].append(path)
        rows = [resolve_row(r,version,paths[r.sku_code]) for r in body.rows]
        ok = sum(r['status']=='OK' for r in rows)
        status = 200 if ok else 422
        result = dict(request_id=str(rid),version_code=body.version_code,snapshot_id=version['snapshot_id'],
                      batch=body.batch,rows=rows,ok=ok,failed=len(rows)-ok,deliverable=ok==len(rows))
        cur.execute("""INSERT INTO dp.audit(request_id,actor,model,action,result)
            VALUES(%s,%s,%s,'DP-01-001.resolve',%s) ON CONFLICT DO NOTHING""",(rid,user,scope,str(status)))
        if cur.rowcount:
            cur.execute("""INSERT INTO dp.resolution(request_id,version_id,actor,batch,inputs,result)
                VALUES(%s,%s,%s,%s,%s,%s)""",(rid,version['id'],user,body.batch,Jsonb(inputs),Jsonb(result)))
        else:
            cur.execute("SELECT inputs,result FROM dp.resolution WHERE request_id=%s AND actor=%s",(rid,user))
            saved = cur.fetchone()
            require(saved and saved['inputs']==inputs,'E109')
            result = saved['result']
        response.status_code = 200 if result['ok'] else 422
        response.headers.update({'Cache-Control':'no-store','X-Request-ID':str(rid)})
        return result


@router.post('/demo/resolutions/{request_id}/deliver')
def deliver(request_id: UUID, scope_code: Code, user: Actor):
    """Simulated consumer accepts only complete, server-held batches."""
    with transaction() as cur:
        roles,_ = authorize(cur,scope_code,user)
        require('publisher' in roles,'E108')
        cur.execute("""SELECT r.batch,r.result FROM dp.resolution r JOIN dp.product_version v ON v.id=r.version_id
            WHERE r.request_id=%s AND v.model=%s AND v.tenant='T-DEMO' AND v.bu='MBG'""",(request_id,scope_code))
        saved = cur.fetchone()
        if not saved:
            raise HTTPException(404)
        require(saved['batch'] and saved['result']['deliverable'] and not saved['result']['failed'],'E112')
        cur.execute("""INSERT INTO dp.plan_receipt(model,batch,request_id)
            VALUES(%s,%s,%s) ON CONFLICT DO NOTHING""",(scope_code,saved['batch'],request_id))
        cur.execute("SELECT * FROM dp.plan_receipt WHERE model=%s AND batch=%s",(scope_code,saved['batch']))
        receipt = cur.fetchone()
        require(receipt['request_id']==request_id,'E109')
        return receipt
