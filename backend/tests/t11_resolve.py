"""DP-01-001 G1. DP-05 supplies the authorized distribution in this fixture only."""
import asyncio
import json
import os
from collections import Counter
from datetime import date,timedelta
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import httpx
import psycopg

def client():
    if os.getenv('DP_TEST_CLUSTER'):
        return httpx.AsyncClient(base_url='http://127.0.0.1:18084/api/dp/v1/',timeout=60)
    from app.main import app
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test/api/dp/v1/')


def dp05_children(parent, quantity, weights):
    """Demo caller, no default allocation or rounding policy."""
    start = date.fromisoformat(parent['as_of'])
    days = (date.fromisoformat(parent['end_exclusive'])-start).days
    if not weights or len(weights)!=days or min(weights)<0 or not sum(weights):
        raise ValueError('weights required')
    result = []
    for part,w in enumerate(weights,1):
        qty,remainder = divmod(quantity*w,sum(weights))
        if remainder:
            raise ValueError('rounding requires a separate decision')
        result.append(dict(parent=parent['row'],part=part,qty=qty,day=(start+timedelta(days=part-1)).isoformat()))
    assert sum(c['qty'] for c in result)==quantity
    return result


async def run(db):
    assert db.execute('show cluster_name').fetchone()[0]=='iscp_dp_local'
    scope = 'MBG-DEMO'
    async with client() as api:
        async def resolve(rows,version='V08',batch=None,expect=200,rid=None,model=scope,actor='editor'):
            key = str(rid or uuid4())
            r = await api.post('resolve',json=dict(scope_code=model,version_code=version,batch=batch,rows=rows),
                               headers={'X-Demo-Actor':actor,'X-Request-ID':key})
            assert r.status_code==expect,(r.status_code,r.text[:400])
            if expect==200:
                assert r.headers['X-Request-ID']==r.json()['request_id']==key
            return r.json()

        async def deliver(report,expect=200,actor='publisher'):
            r = await api.post('demo/resolutions/'+report['request_id']+'/deliver',
                               params={'scope_code':scope},headers={'X-Demo-Actor':actor})
            assert r.status_code==expect,r.text
            return r.json()

        fixture = Path('../tests/fixtures/DP-01-001/resolve_expected.json')
        for sample in json.loads(fixture.read_text(encoding='utf-8-sig')):
            row = dict(row=1,sku_code=sample['sku_code'],as_of=sample['as_of'])
            r = await resolve([row],sample['version_code'])
            assert r['rows'][0]['family_code']==sample['expected_family']
        week = dict(row=71,sku_code='K01',as_of='2027-03-29',end_exclusive='2027-04-05')
        pending = await resolve([week],batch='W13',expect=422)
        assert pending['rows']==[dict(row=71,status='ERROR',code='E111',split_dates=['2027-04-01'])]
        assert not pending['deliverable']
        await deliver(pending,422)
        for weights in [None,[1]*6,[0]*7]:
            try:
                dp05_children(week,70,weights)
            except ValueError:
                continue
            raise AssertionError('invalid weights accepted')
        children = dp05_children(week,70,[1]*7)
        rows = [dict(row=c['part'],sku_code='K01',as_of=c['day']) for c in children]
        report = await resolve(rows,batch='W13')
        totals = Counter()
        for hit in report['rows']:
            child = children[hit['row']-1]
            assert child['parent']==71
            totals[hit['family_code']] += child['qty']
        assert report['ok']==7 and totals=={'FA':30,'FB':40}
        a,b = await asyncio.gather(deliver(report),deliver(report))
        assert a==b and a['batch']=='W13'
        await deliver(await resolve(rows,batch='W13'),409)
        assert (await resolve([week],'V07'))['rows'][0]['family_code']=='FA'
        assert (await resolve([dict(week,end_exclusive='2027-04-01')]))['rows'][0]['family_code']=='FA'
        print('PASS DP-01-001 AC02/21/23 V08/V07 FA FB FA, E111 split 2027-04-01, DP-05 70=30+40, one receipt')

        mixed = [rows[3],dict(row=8,product_level='CTO',product_code='C01',as_of='2027-04-01')]
        m = await resolve(mixed,batch='CTO')
        assert m['ok']==m['failed']==1 and not m['deliverable']
        assert m['rows'][0]['family_code']=='FB' and m['rows'][1]==dict(row=8,status='ERROR',code='E112')
        assert await resolve(mixed,batch='CTO',rid=m['request_id'])==m
        await resolve(rows,batch='CTO',rid=m['request_id'],expect=409)
        await deliver(m,422)
        await deliver(report,403,'editor')
        assert db.execute("SELECT batch FROM dp.plan_receipt").fetchall()==[('W13',)]
        assert db.execute("SELECT count(*) FROM dp.audit WHERE request_id=%s AND action='DP-01-001.resolve'",
                          (m['request_id'],)).fetchone()==(1,)
        await resolve(mixed,model='PRIVATE',expect=404)
        await resolve(mixed,version='V09',expect=404)
        await resolve(mixed,model='P04',actor='partial',expect=403)
        await resolve([rows[0],rows[0]],expect=409)
        bulk = [dict(row=i+1,sku_code='K01',as_of='2027-07-01' if i%2 else '2027-04-01') for i in range(1001)]
        await resolve(bulk,expect=422)
        start = perf_counter()
        r = await resolve(bulk[:1000])
        assert r['ok']==r['failed']==500 and r['rows'][1]['code']=='E102'
        print('PASS DP-01-001 AC24 K01 OK + CTO E112, blocked batch, scope and replay checks, 1000 mixed rows %.3fs'%
              (perf_counter()-start))


if os.getenv('DP_TEST_CLUSTER'):
    assert os.environ['DP_SOCKET']==os.environ['DP_TEST_CLUSTER']
    assert os.environ['DP_SOCKET'].startswith('/private/tmp/iscpdp-test.')
    with psycopg.connect(host=os.environ['DP_SOCKET'],port=15433,dbname='dp_dev',user='dp_admin') as db:
        db.execute("INSERT INTO dp.scope VALUES ('T-DEMO','MBG','P04') ON CONFLICT DO NOTHING")
        db.execute("""INSERT INTO dp.grant_scope(actor,tenant,bu,model,role,full_scope)
                      VALUES ('partial','T-DEMO','MBG','P04','editor',false) ON CONFLICT DO NOTHING""")
        db.commit()
        asyncio.run(run(db))
else:
    assert os.environ['DP_DATABASE']=='dp_test'
    with psycopg.connect(host=os.environ['DP_SOCKET'],port=15432,dbname='dp_test',user='dp_migrate') as db:
        asyncio.run(run(db))
