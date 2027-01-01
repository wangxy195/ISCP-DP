"""DP-01-001 P05–08, isolated PostgreSQL and API."""
import asyncio
import os
import httpx
import psycopg
from app.main import app


async def run(db):
    sql = db.execute
    assert sql('show cluster_name').fetchone()[0]=='iscp_dp_local'
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test/api/dp/v1/') as c:
        async def api(path,body=None,user='editor',expect=200,scope='MBG-DEMO',**params):
            r = await c.request('GET' if body is None else 'POST',path,json=body,
                headers={'X-Demo-Actor':user},params=dict(scope_id=scope,**params))
            assert r.status_code==expect,(path,r.status_code,r.text)
            return r.content.decode('utf-8-sig') if 'text/csv' in r.headers['content-type'] else r.json()

        h = await api('reports/history')
        await api('reports/history',scope='PRIVATE',expect=404)
        versions = {v['version_code']:v for v in h['versions']}
        assert set(versions)=={'V07','V08'}
        batch = next(b for b in h['batches'] if b['metrics'] and b['metrics']['duplicate']==1)
        quality = 'reports/quality'
        q = await api(quality,report_id=batch['id'])
        assert q['coverage']==99.72 and q['rows'][0]['rows']==[2,3] and q['stale']
        assert (await api(quality,report_id=batch['id'],code='E104'))['metrics']==q['metrics']
        assert (await api(quality,report_id=batch['id'],sku='K01',start='2027-04-01',end='2027-04-02'))['coverage']==0
        assert 'raw' not in (await api(quality,report_id=batch['id'],user='reviewer'))['rows'][0]
        print('PASS DP-01-001 AC34 B61 overlap 361/362, 99.72%, lines 2+3, stale evidence and SKU window')
        movement = 'reports/movement'
        args = dict(base_id=versions['V07']['id'],candidate_id=versions['V08']['id'])
        m = await api(movement,args)
        assert m['conserved'] and m['original']==m['current']==150 and m['moved']==120
        assert m['flows']['FB']['incoming']==120 and m['flows']['FA']['net']==-120
        fa = await api(movement,dict(args,family='FA'))
        assert fa['net']==-120 and fa['conserved'] is None
        assert (await api(movement,dict(args,family='FB')))['rows'][0]['id']=='D04-01'
        sql("""INSERT INTO dp.fact_snapshot SELECT model,'DUP',unit,facts||facts FROM dp.fact_snapshot WHERE model='MBG-DEMO';
               INSERT INTO dp.fact_snapshot SELECT model,'CONFLICT',unit,facts||jsonb_set(facts->0,'{qty}','999')
               FROM dp.fact_snapshot WHERE model='MBG-DEMO' AND ref='D04'""")
        assert (await api(movement,dict(args,facts_ref='DUP')))['current']==150
        assert (await api(movement,dict(args,facts_ref='CONFLICT'),expect=422))['detail']==dict(code='E113',rows=[1,3])
        print('PASS DP-01-001 AC22/26/35/39 D04 150=150, moved 120, FA -120, dedup, E113')
        masked = await api(movement,args,user='auditor')
        assert 'moved' not in masked and 'qty' not in str(masked) and 'flows' not in masked
        async def export(report,user='editor'):
            x = await api('exports',dict(report_id=report['report_id']),user,202)
            path = 'exports/'+x['id']
            assert (await api(path,user=user))['checksum']==x['checksum']
            return path+'/download'
        await api('exports',dict(report_id=masked['report_id'],fields=['qty']),user='auditor',expect=403)
        assert 'qty' not in await api(await export(masked,'auditor'),user='auditor')
        path = await export(m)
        assert '120' in await api(path)
        sql("UPDATE dp.grant_scope SET quantity=false WHERE model='MBG-DEMO' AND actor='editor'")
        await api(path,expect=403)
        assert sql("SELECT count(*) FROM dp.audit WHERE action=%s AND result='403'",('DP-01-001.export.'+path.split('/')[1],)).fetchone()[0]==1
        sql("UPDATE dp.grant_scope SET quantity=true WHERE model='MBG-DEMO' AND actor='editor'")
        print('PASS DP-01-001 AC37/38 masked API and CSV, forced field denied, revoked download audited')
        event = versions['V08']['event_id']
        async def report(**params):
            return await api('reports/delivery',event_id=event,**params)
        assert (await report())['acked']==1
        prefix = 'events/'+event+'/'
        await api(prefix+'SP/retry',{},seq=1,expect=403)
        await api(prefix+'DP-05/retry',{},'publisher',409,seq=1)
        # Keep E081 at 1/2 for the interactive browser check. Reuse an independent publication.
        pub = next(v for v in (await api('reports/history',scope='P04'))['versions'] if v['event_id'])
        assert pub['actions']
        async def send(op,seq,target='SP',expect=200):
            return await api('events/'+pub['event_id']+'/'+target+'/'+op,{},'publisher',expect,scope='P04',seq=seq)
        await send('simulate-ack',0,'DP-05')
        await send('simulate-timeout',0)
        prior = sql("SELECT ack_ref FROM dp.consumer_receipt WHERE event_id=%s AND target='SP'",(pub['event_id'],)).fetchone()[0]
        async def check(**params):
            return await api('reports/delivery',event_id=pub['event_id'],scope='P04',**params)
        before = await check()
        assert before['acked']==1
        await send('retry',1)
        assert (await check())['acked']==1
        await send('retry',1,expect=409)
        a,b = await asyncio.gather(send('simulate-ack',2),send('simulate-ack',2))
        assert a==b and a['ack_ref']==str(prior)
        after = await check()
        past = await check(as_at=before['filters']['as_at'])
        assert after['total']==past['total']==after['acked']==2 and past['acked']==1
        assert {r['target']:r['attempts'] for r in after['rows']}=={'DP-05':1,'SP':2}
        print('PASS DP-01-001 AC20/36 replay original receipt, concurrent ack, queue, target-only retry and as_at 1/2 vs 2/2')


assert os.environ['DP_DATABASE']=='dp_test'
with psycopg.connect(host=os.environ['DP_SOCKET'],port=15432,dbname='dp_test',user='dp_migrate',autocommit=True) as db:
    asyncio.run(run(db))
