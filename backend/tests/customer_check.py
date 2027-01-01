"""DP-01-004 local ACs. Isolate the API fixtures from interactive MBG-DEMO."""
import asyncio,csv,io,json,os
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
from time import perf_counter
import httpx,psycopg
from fastapi import HTTPException
from app.main import app
from app.modules.sales import process_sale,sale_reminders


async def run(db):
    sql=db.execute
    assert sql('show cluster_name').fetchone()[0]=='iscp_dp_local'
    sql("""INSERT INTO dp.scope VALUES('T-DEMO','MBG','TEST-CUSTOMER');
        INSERT INTO dp.grant_scope SELECT actor,tenant,bu,'TEST-CUSTOMER',role,full_scope,quantity
            FROM dp.grant_scope WHERE model='MBG-DEMO';
        INSERT INTO dp.product_version(tenant,bu,model,version_code,snapshot_id,window_from,window_to,is_current)
            SELECT tenant,bu,'TEST-CUSTOMER',version_code,snapshot_id,window_from,window_to,true
            FROM dp.product_version WHERE model='MBG-DEMO' AND version_code='V08';
        INSERT INTO dp.sale_source SELECT 'UW1','TEST-CUSTOMER',s.region,v.id,s.config,true,s.expires,s.available
            FROM dp.sale_source s CROSS JOIN dp.product_version v WHERE v.model='TEST-CUSTOMER' AND s.id='WAVE-E1';
        INSERT INTO dp.sale_source SELECT 'UC1','TEST-CUSTOMER',s.region,v.id,jsonb_set(s.config,'{upstream}','"UW1"'),true,s.expires,s.available
            FROM dp.sale_source s CROSS JOIN dp.product_version v WHERE v.model='TEST-CUSTOMER' AND s.id='CH-01';
        INSERT INTO dp.sale_source SELECT 'U1','TEST-CUSTOMER',s.region,v.id,jsonb_set(s.config,'{upstream}','"UC1"'),true,s.expires,s.available
            FROM dp.sale_source s CROSS JOIN dp.product_version v WHERE v.model='TEST-CUSTOMER' AND s.id='CU-01';
        INSERT INTO dp.sale_access SELECT 'TEST-CUSTOMER',region,actor,metrics,download,customer_ids FROM dp.sale_access
            WHERE model='MBG-DEMO' AND region='customer:CN-E'""")
    cfg=sql("SELECT config FROM dp.sale_source WHERE id='U1'").fetchone()[0]
    for i in range(2,62):
        cfg['sold_to'][f'L{i:02}']=cfg['sold_to']['001']
        cfg['children'][f'L{i:02}']=[f'A{i}',f'B{i}']
    sql("UPDATE dp.sale_source SET config=%s WHERE id='U1'",(json.dumps(cfg),))
    assets=next(Path('../docs/prd').glob('**/DP-01-004_*/assets/v02'))
    def fixture(name):
        with (assets/name).open(encoding='utf-8-sig') as f:
            return list(csv.DictReader(f))
    evidence_dir=os.getenv('DP_CUSTOMER_EVIDENCE')
    traces=[]
    good=fixture('valid.csv')[0]
    bad=fixture('error.csv')
    expected=json.loads((assets/'expected.json').read_text())
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test/api/dp/v1/features/dp01004/') as api:
        async def call(path,body=None,actor='editor',rev=1,status=200,key=None,**params):
            r=await api.request('GET' if body is None else 'POST',path,json=body,
                headers={'X-Demo-Actor':actor,'If-Match':str(rev),'Idempotency-Key':key or str(uuid4())},
                params={'scope_id':'TEST-CUSTOMER','region':'CN-E',**params})
            if evidence_dir:
                data=r.json() if 'application/json' in r.headers['content-type'] else {'bytes':len(r.content)}
                if isinstance(data,dict):
                    for k in ['rows','lines']:
                        if k in data:
                            data[k]=data[k][:2]
                    for k in ['evidence','report']:
                        if data.get(k):
                            data[k]['rows']=data[k]['rows'][:2]
                traces.append(dict(path=path,actor=actor,params=params,rev=rev,
                    body={**body,'lines':body['lines'][:2]} if body and 'lines' in body else body,
                    status=r.status_code,response=data))
            if status is None:
                return r
            assert r.status_code==status,(path,status,r.status_code,r.text[:400])
            return r.json() if 'application/json' in r.headers['content-type'] else r.content.decode('utf-8-sig')

        async def preview(status=200,**values):
            return await call('preview',dict(scope_id='TEST-CUSTOMER',source_id='U1',line={**good,**values}),status=status)

        await call('records',scope_id='MBG-DEMO',region='CN-S',actor='reviewer',status=404)
        assert await call('regions')==['CN-E']
        await call('records',region='customer:CN-E',status=404)
        other_api='http://test/api/dp/v1/features/dp01002/'
        assert (await api.get(other_api+'records?scope_id=TEST-CUSTOMER&region=customer:CN-E',
                headers={'X-Demo-Actor':'editor'})).status_code==404
        r=await preview()
        assert r['result_value']==expected['value'] and r['rule']==expected['rule']
        assert r['sold_to_id']=='001' and r['coverage']==2 and r['raw']['source_ref']=='S01'
        assert r['path']==(await preview())['path']==['2027-04-01','2028-01-01','G1']
        assert (await preview(x01='G0',business_date='2027-03-31'))['path'][2]=='G0'
        target=await preview(group_target='100')
        assert target['rule']=='R04' and target['result_value']=='100' and target['group_target']=='100'
        assert (await preview(x02='0.1',x03='0.2',group_target='900'))['result_value']=='0.3'
        assert (await preview(x02='0',x03='0'))['result_value']=='0'
        assert (await preview(422,k01='003'))['detail']['evidence']['cross_group']
        assert (await preview(422,x01='G0'))['detail']['code']=='E103'
        assert (await preview(422,k01='1'))['detail']['code']=='E104'
        for values in (dict(unit='件'),dict(k03='2027-05'),dict(x02='NaN'),dict(x03='0.000000001')):
            assert (await preview(422,**values))['detail']['code']=='E109'
        assert (await preview(422,k03=''))['detail']['code']=='E102'
        print('PASS DP-01-004 AC01-07 AC11 IT01 S01, 60+40=100, parent excluded, decimals and adjacent nodes')

        async def save(lines,v=None,rev=1,**kw):
            return await call('save',dict(source_id='U1',lines=lines,version_id=v),rev=rev,**kw)
        initial=await save(bad,key='initial')
        assert await save(bad,key='initial')==initial
        assert (await save([good],key='initial',status=409))['detail']['code']=='E108'
        vid=initial['version_id']
        async def check(vid,rev,fail=False):
            job=await call('checks',dict(version_id=vid),rev=rev,status=202)
            url='checks/'+job['report_id']
            assert (await call(url))['state']=='CHECKING'
            if fail:
                with patch('app.modules.customers.evaluate',side_effect=RuntimeError('forced')):
                    try:
                        process_sale()
                    except HTTPException as exc:
                        assert exc.status_code==503
                    else:
                        raise AssertionError('expected rollback')
                assert (await call(url))['state']=='CHECKING'
            assert process_sale()
            report=await call(url)
            return job['report_id'],report['evidence']

        cid,q=await check(vid,1)
        assert q['rate']==50 and q['passed']==1 and q['errors']==1
        err=next(x for x in q['rows'] if x['code'])
        assert (err['row'],err['field'],err['code'])==(3,'source_ref','E102')
        assert (await call('reports/01',version_id=vid))['rate']==50
        assert (await call('reports/02',version_id=vid))['conflicts'] is None
        await save([],vid)
        _,q=await check(vid,2)
        assert (await call('reports/01',version_id=vid))['rate'] is None
        await save([good,dict(good,x03='41')],vid,2)
        _,q=await check(vid,3)
        assert q['errors']==2 and all(x['code']=='E103' and x['conflict']==[2,3] for x in q['rows'])
        await save([good,good],vid,3)
        prior,q=await check(vid,4,True)
        assert q['duplicates']==1 and q['checked']==1 and q['rows'][0]['result_value']=='100'
        assert (await call('reports/01',version_id=vid,check_id=cid))['rate']==50
        print('PASS DP-01-004 AC08-10 AC26-27 AC31 AC34 AC39 error.csv line 3, 50%, conflict, no sample, replay after interruption')

        rev=4
        start=perf_counter()
        for i in range(100):
            results=await asyncio.gather(*(save([dict(good,source_ref=f"S{i}-{j}")],vid,rev,status=None) for j in (1,2)))
            assert sorted(r.status_code for r in results)==[200,409]
            assert next(r for r in results if r.status_code==409).json()['detail']['code']=='E107'
            rev+=1
        print('PASS DP-01-004 AC17 100 two-writer races, one winner per revision, seconds',round(perf_counter()-start,3))
        await save([good,dict(good,source_ref='M2',x01='G2'),dict(good,source_ref='M3',k01='003')],vid,rev)
        rev+=1
        _,q=await check(vid,rev)
        assert q['errors']==3 and all(r['cross_group'] and r['code']=='E103' for r in q['rows'])
        exceptions=await call('reports/02',version_id=vid,period='2027-04',conflicts_only=True)
        assert exceptions['conflicts']==2 and exceptions['total']==3
        assert exceptions['rows'][0]['matches'] and exceptions['rows'][0]['snapshot']
        assert (await call('reports/02',version_id=vid,period='2027-05'))['conflicts'] is None
        print('PASS DP-01-004 IT04 three conflicts, two distinct sold-to periods, causes and snapshot')
        lines=[dict(good,group_target='100')]+[dict(good,source_ref=f'S{i:02}',k01=f'L{i:02}') for i in range(2,62)]
        lines.append(dict(good,source_ref='OTHER',k01='002',x01='G2'))
        await save(lines,vid,rev)
        rev+=1
        cid,q=await check(vid,rev)
        assert (await call('submit',dict(version_id=vid,report_id=prior),rev=rev,status=409))['detail']['code']=='E107'
        assert (await call('records',region='CN-W',status=404))=={'detail':'Not Found'}
        await call('records',scope_id='MBG-DEMO',version_id=vid,status=404)
        assert (await call('records/S01',version_id=vid))['result_value']=='100'
        sql("UPDATE dp.sale_access SET metrics=false WHERE model='TEST-CUSTOMER' AND actor='editor'")
        assert 'report' not in await call('records')
        await call('records/S01',version_id=vid,status=403)
        sql("UPDATE dp.sale_access SET metrics=true WHERE model='TEST-CUSTOMER' AND actor='editor'")
        async def submit():
            res=await call('submit',dict(version_id=vid,report_id=cid),rev=rev)
            return dict(version_id=vid,report_id=cid,task_id=res['task']['id'],task_rev=1)
        task=await submit()
        async def decide(actor,status=200,decision='confirm',**kw):
            return await call('decision',dict(task,decision=decision,note='核对 S01'),actor,rev,status,**kw)
        assert (await decide('editor',403))['detail']['code']=='E101'
        races=await asyncio.gather(*(call('tasks/claim',task,a,rev,None) for a in ['reviewer','reviewer2']))
        assert sorted(x.status_code for x in races)==[200,409]
        winner=next(r.json()['task'] for r in races if r.status_code==200)
        owner=winner['owner']
        other='reviewer2' if owner=='reviewer' else 'reviewer'
        task['task_rev']=2
        sql("UPDATE dp.sale_access SET metrics=false WHERE model='TEST-CUSTOMER' AND actor=%s",(owner,))
        transfer=await call('tasks/transfer',dict(task,recipient=other,note='岗位失效'),other,rev)
        assert transfer['task']['due']==winner['due'] and transfer['task']['owner']==other
        sql("UPDATE dp.sale_access SET metrics=true WHERE model='TEST-CUSTOMER' AND actor=%s",(owner,))
        sql("""UPDATE dp.sale_version SET doc=jsonb_set(jsonb_set(doc,'{task,due}',to_jsonb(now()-interval '1 hour')),
            '{task,remind}',to_jsonb(now()-interval '3 hours')) WHERE id=%s""",(vid,))
        sale_reminders()
        sale_reminders()
        assert sql("SELECT count(*) FROM dp.sale_notice WHERE task=%s AND kind='late'",(task['task_id'],)).fetchone()[0]==1
        task['task_rev']=3
        await decide(other,decision='return')
        assert (await decide(other,409))['detail']['code']=='E106'
        print('PASS DP-01-004 AC15-16 AC19 AC21-25 denied scope, stale check, narrowed grant, independent review, transfer and one escalation')
        await save(lines,vid,rev)
        rev+=1
        cid,q=await check(vid,rev)
        task=await submit()
        await call('tasks/claim',task,'reviewer',rev)
        task['task_rev']=2
        sql("UPDATE dp.sale_source SET active=false WHERE id='U1'")
        assert (await decide('reviewer',409))['detail']['code']=='E105'
        sql("UPDATE dp.sale_source SET active=true WHERE id='U1'")
        with patch('app.modules.sales.publish',side_effect=RuntimeError('forced')):
            await decide('reviewer',503)
        assert (await call('records'))['state']=='REVIEW'
        assert not sql("SELECT count(*) FROM dp.sale_event WHERE model='TEST-CUSTOMER'").fetchone()[0]
        confirmed=await decide('reviewer',key='confirm')
        assert await decide('reviewer',key='confirm')==confirmed
        event=confirmed['event']
        await save([good],vid,rev,status=409)
        assert (await call('records/S01',version_id=vid))['raw']['source_ref']=='S01'
        nodes=await call('nodes',version_id=vid)
        spec=json.loads(Path('../contracts/events/dp01004.confirmed.v1.json').read_text())
        assert event['type']==spec['event_type'] and event['region']=='CN-E' and set(event)==set(spec['payload'])
        assert all(set(row)==set(spec['nodes']['fields']) for row in nodes['rows'])
        assert len({row['customer_id'] for row in nodes['rows']})==124
        assert len(nodes['rows'])==124 and nodes['reference']['consumer']=='DP-13-001'
        assert sum(int(r['quantity']) for r in nodes['rows'] if r['source_ref']=='S01')==100
        assert nodes['reference']['version_id']==vid and nodes['reference']['report_id']==cid
        sql("UPDATE dp.sale_source SET active=false WHERE id='U1'")
        await call('nodes',version_id=vid,status=409)
        sql("UPDATE dp.sale_source SET active=true WHERE id='U1'")
        sql("UPDATE dp.sale_source SET active=false WHERE id='UC1'")
        await call('nodes',version_id=vid,status=409)
        await save([good],rev=2,status=409)
        assert (await call('nodes',version_id=vid,historical=True))['rows']==nodes['rows']
        assert not (await call('records'))['valid']
        sql("UPDATE dp.sale_source SET active=true WHERE id='U1'")
        sql("UPDATE dp.sale_source SET active=true WHERE id='UC1'")
        print('PASS DP-01-004 AC12-14 AC20 AC28 AC40 IT02 immutable nodes, revoked source blocked, rollback and DP-13-001 reference')

        async def notify(ev,target,seq,outcome=None):
            body=dict(version_id=ev['version_id'],event_id=ev['event_id'],target=target,outcome=outcome)
            return await call('demo/receipt' if outcome else 'retry',body,'publisher',seq)
        await notify(event,'TASK-CACHE',1,'acked')
        await notify(event,'DP-13-001',1,'failed')
        cut=sql("SELECT clock_timestamp()").fetchone()[0].isoformat()
        retry=await notify(event,'DP-13-001',2)
        assert retry['event_id']==event['event_id']
        delivery=await call('reports/03',version_id=vid)
        assert delivery['rate']==50 and all(row['task_id']==task['task_id'] for row in delivery['rows'])
        assert sum(bool(row['completed_at']) for row in delivery['rows'])==1
        rpt=await call('reports/02',version_id=vid)
        assert next(g for g in rpt['groups'] if g['group_id']=='G1')==dict(
            group_id='G1',period='2027-04',unit='台',coverage=122,quantity='6100')
        assert rpt['conflicts']==0 and rpt['rows'][0]['result_value']=='100'
        assert (await call('records',sold_to_id='001'))['total']==1
        assert (await call('reports/02',actor='auditor',version_id=vid))=={'restricted':True}
        job=await call('exports',{'version_id':vid,'report':'02','group_id':'G1'},status=202)
        url='exports/'+job['id']+'/download'
        assert len(list(csv.reader(io.StringIO(await call(url)))))==62 and job['count']==61
        bypass=await api.get('http://test/api/dp/v1/exports/'+job['id']+'/download',headers={'X-Demo-Actor':'editor'})
        assert bypass.status_code==403
        assert (await api.get(other_api+url,headers={'X-Demo-Actor':'editor'})).status_code==404
        sql("UPDATE dp.sale_access SET download=false WHERE model='TEST-CUSTOMER' AND actor='editor'")
        await call(url,status=403)
        assert sql("SELECT count(*) FROM dp.audit WHERE action=%s AND result='403'",('DP-01-004.export.'+job['id'],)).fetchone()[0]==1
        print('PASS DP-01-004 AC29 AC31-33 AC35-37 IT04 only failed target, 50%, group quantity 100, masked report, 61 exported, revocation audited')
        old=vid
        manager=await call('records',actor='manager')
        assert manager['total']==1 and manager['partial'] and manager['lines']==[] and not manager['download']
        detail=await call('records/S01',actor='manager',version_id=old)
        assert detail['children']==[{'id':'A','quantity':'60'}] and detail['result_value']=='60'
        assert detail['coverage']==1 and not {'raw','previous','group_target','source_hash'} & detail.keys()
        assert manager['report']['rows']==[detail] and '集团目标' not in json.dumps(manager,ensure_ascii=False)
        for number in ('01','02'):
            visible=await call('reports/'+number,actor='manager',version_id=old)
            assert visible==dict(rows=[detail],total=1,partial=True,
                groups=[dict(group_id='G1',period='2027-04',unit='台',coverage=1,quantity='60')])
        await call('records/OTHER',actor='manager',version_id=old,status=404)
        await call('history',actor='manager',version_id=old,status=403)
        await call('nodes',actor='manager',version_id=old,status=403)
        await call('checks/'+cid,actor='manager',status=403)
        await call('exports',dict(version_id=old,report='02'),actor='manager',status=403)
        await call('save',dict(lines=[good],source_id='U1'),actor='manager',status=403)
        sql("UPDATE dp.sale_access SET customer_ids=ARRAY['B'] WHERE model='TEST-CUSTOMER' AND actor='manager'")
        assert (await call('records/S01',actor='manager',version_id=old))['result_value']=='40'
        print('PASS DP-01-004 IT03 manager sees only child A=60, one covered, no target, no cross-reader details or exports')
        vid=(await save([dict(good,x02='70')],rev=2))['version_id']
        rev=1
        cid,q=await check(vid,rev)
        task=await submit()
        await call('tasks/claim',task,'reviewer',rev)
        task['task_rev']=2
        rows=(await call('records',actor='reviewer',version_id=vid))['report']['rows']
        assert rows[0]['sold_to_id']=='001' and rows[0]['result_value']=='110'
        latest=(await decide('reviewer'))['event']
        await notify(latest,'DP-13-001',1,'acked')
        await notify(event,'DP-13-001',3,'acked')
        assert (await call('nodes',version_id=old,historical=True))['consumer_generation']==2
        assert (await call('reports/03',version_id=old,as_at=cut))['rate']==50
        assert (await call('reports/03',version_id=old))['rate']==100
        assert (await call('reports/02',version_id=vid))['rows'][0]['previous']=='100'
        print('PASS DP-01-004 AC14 AC30 exact previous value, delayed ack never regresses generation, historical rate 50 vs 100')

        bulk=[dict(good,source_ref=f'B{i}',k01=f'UNMAPPED{i}' if i>=2 else ('001' if i==0 else 'L02')) for i in range(10000)]
        bulk_id=(await save(bulk,rev=3))['version_id']
        started=perf_counter()
        batch=await call('checks',dict(version_id=bulk_id),status=202)
        accepted=perf_counter()-started
        assert process_sale()
        elapsed=perf_counter()-started
        assert accepted<2 and elapsed<300
        summary=await call('reports/01',version_id=bulk_id)
        assert summary['total']==10000 and summary['passed']==2
        sql("UPDATE dp.sale_source SET active=false WHERE id='U1'")
        sql("""INSERT INTO dp.sale_source SELECT 'U2',model,region,product_id,config,true,expires,available
            FROM dp.sale_source WHERE id='U1'""")
        await call('save',dict(source_id='U2',lines=[good],version_id=bulk_id),rev=1)
        _,recovered=await check(bulk_id,2)
        assert recovered['rows'][0]['source_id']=='U2' and recovered['rows'][0]['result_value']=='100'
        assert (await call('records',version_id=bulk_id,group_id='G1',day='2027-04-01'))['total']==1
        assert (await call('records',version_id=bulk_id,day='2027-04-02'))['total']==0
        print('PASS DP-01-004 AC13 revoked input rebound to U2 with new revision and new evidence')
        async def page(i):
            start=perf_counter()
            r=await call('records',version_id=old,limit=50,offset=(i%2)*50,group_id='G1')
            assert r['total']==61 and len(r['report']['rows'])==(11 if i%2 else 50)
            return perf_counter()-start
        times=await asyncio.gather(*(page(i) for i in range(20)))
        assert sorted(times)[18]<1
        print(f'PASS DP-01-004 AC38 final smoke 20 concurrent filtered queries, pages 50+11, P95 {sorted(times)[18]:.4f}s')
        sql("UPDATE dp.grant_scope SET quantity=false WHERE model='TEST-CUSTOMER' AND actor='manager'")
        assert (await call('reports/02',actor='manager',version_id=old))=={'restricted':True}
        if evidence_dir:
            (Path(evidence_dir)/'requests.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in traces))
        print(f'PASS DP-01-004 10000 rows, accepted {accepted:.3f}s, checked {elapsed:.3f}s, 2 valid and 9998 unmapped sold-to codes')


assert os.environ['DP_DATABASE']=='dp_test'
with psycopg.connect(host=os.environ['DP_SOCKET'],port=15432,dbname='dp_test',user='dp_migrate',autocommit=True) as db:
    asyncio.run(run(db))
