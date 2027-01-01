"""DP-01-005 local ACs. Isolate the API fixtures from interactive MBG-DEMO."""
import asyncio,csv,io,json,os
from pathlib import Path
from datetime import date,timedelta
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
    sql("""INSERT INTO dp.scope VALUES('T-DEMO','MBG','TEST-DEMAND');
        INSERT INTO dp.grant_scope SELECT actor,tenant,bu,'TEST-DEMAND',role,full_scope,quantity
            FROM dp.grant_scope WHERE model='MBG-DEMO';
        INSERT INTO dp.product_version(tenant,bu,model,version_code,snapshot_id,window_from,window_to,is_current)
            SELECT tenant,bu,'TEST-DEMAND',version_code,snapshot_id,window_from,window_to,true
            FROM dp.product_version WHERE model='MBG-DEMO' AND version_code='V08';
        INSERT INTO dp.sale_source SELECT 'DI1','TEST-DEMAND',s.region,v.id,s.config,true,s.expires,s.available
            FROM dp.sale_source s CROSS JOIN dp.product_version v WHERE v.model='TEST-DEMAND' AND s.id='IMPORT-01';
        INSERT INTO dp.sale_source SELECT 'D1','TEST-DEMAND',s.region,v.id,jsonb_set(s.config,'{upstream}','"DI1"'),true,s.expires,s.available
            FROM dp.sale_source s CROSS JOIN dp.product_version v WHERE v.model='TEST-DEMAND' AND s.id='DICT-01';
        INSERT INTO dp.sale_access SELECT 'TEST-DEMAND',region,actor,metrics,download,customer_ids FROM dp.sale_access
            WHERE model='MBG-DEMO' AND region='demand:CN-E'""")
    assets=next(Path('../docs/prd').glob('**/DP-01-005_*/assets/v02'))
    def fixture(name):
        with (assets/name).open(encoding='utf-8-sig') as f:
            return list(csv.DictReader(f))
    evidence_dir=os.getenv('DP_DEMAND_EVIDENCE')
    traces=[]
    good=fixture('valid.csv')[0]
    bad=fixture('error.csv')
    expected=json.loads((assets/'expected.json').read_text())
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test/api/dp/v1/features/dp01005/') as api:
        async def call(path,body=None,actor='editor',rev=1,status=200,key=None,**params):
            r=await api.request('GET' if body is None else 'POST',path,json=body,
                headers={'X-Demo-Actor':actor,'If-Match':str(rev),'Idempotency-Key':key or str(uuid4())},
                params={'scope_id':'TEST-DEMAND','region':'CN-E',**params})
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
            return await call('preview',dict(scope_id='TEST-DEMAND',source_id='D1',line={**good,**values}),status=status)

        await call('records',scope_id='MBG-DEMO',region='CN-S',actor='reviewer',status=404)
        assert await call('regions')==['CN-E']
        await call('records',region='demand:CN-E',status=404)
        other_api='http://test/api/dp/v1/features/dp01002/'
        assert (await api.get(other_api+'records?scope_id=TEST-DEMAND&region=demand:CN-E',
                headers={'X-Demo-Actor':'editor'})).status_code==404
        r=await preview()
        assert r['result_value']==expected['value'] and r['rule']==expected['rule']
        assert r['measure_kind']=='增量' and r['contribution']=='24' and r['raw']['quantity']=='2'
        assert r['conversion']==(await preview())['conversion']==['2027-04-01','2027-07-01','12']
        assert (await preview(business_date='2027-03-31',x02='10'))['result_value']=='20'
        assert (await preview(x01='0.025'))['result_value']=='0.3'
        assert (await preview(k03='件',x02='1',x03='总量'))['contribution']=='2'
        ref=await preview(x03='参考')
        assert ref['contribution']=='0' and ref['result_value']=='24'
        inc=await preview(included=True,parent_ref='TOTAL-01')
        assert inc['parent']['quantity']=='120' and inc['contribution']=='0'
        order=await preview(x03='已接订单')
        assert order['order_quantity']=='24' and order['contribution']=='0'
        for data in (dict(business_date='2027-07-01'),dict(x02='1'),dict(k03='包')):
            failure=(await preview(422,**data))['detail']['evidence']
            assert failure['rule']=='R04' and failure['code']=='E109' and failure['contribution'] is None
        assert (await preview(422,k01=''))['detail']['code']=='E102'
        assert (await preview(422,x03='其他'))['detail']['evidence']['unknown']
        assert (await preview(422,k02='OTHER'))['detail']['code']=='E104'
        assert (await preview(422,k02='REF'))['detail']['field']=='measure_kind'
        assert (await preview(422,included=True))['detail']['code']=='E102'
        assert (await preview(422,included=True,parent_ref='BAD'))['detail']['code']=='E104'
        assert (await preview(422,x03='参考',parent_ref='TOTAL-01'))['detail']['code']=='E104'
        assert (await preview(422,x01='NaN'))['detail']['code']=='E109'
        assert (await preview(422,x01='0.000000001'))['detail']['code']=='E109'
        print('PASS DP-01-005 AC01-07 AC11 IT01 IT03 frozen factor 10 to 12, 24 pieces, zero reference and included increment, isolated order')

        async def save(lines,v=None,rev=1,**kw):
            return await call('save',dict(source_id='D1',lines=lines,version_id=v),rev=rev,**kw)
        initial=await save(bad,key='initial')
        assert await save(bad,key='initial')==initial
        assert (await save([good],key='initial',status=409))['detail']['code']=='E108'
        vid=initial['version_id']
        async def check(vid,rev,fail=False):
            job=await call('checks',dict(version_id=vid),rev=rev,status=202)
            url='checks/'+job['report_id']
            assert (await call(url))['state']=='CHECKING'
            if fail:
                with patch('app.modules.demand.evaluate',side_effect=RuntimeError('forced')):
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
        assert (await call('reports/02',version_id=vid))['unknown_count'] is None
        await save([],vid)
        _,q=await check(vid,2)
        assert (await call('reports/01',version_id=vid))['rate'] is None
        await save([good,dict(good,x01='3')],vid,2)
        _,q=await check(vid,3)
        assert q['errors']==2 and all(x['code']=='E103' and x['conflict']==[2,3] for x in q['rows'])
        await save([good,good],vid,3)
        prior,q=await check(vid,4,True)
        assert q['duplicates']==1 and q['checked']==1 and q['rows'][0]['result_value']=='24'
        assert (await call('reports/01',version_id=vid,check_id=cid))['rate']==50
        print('PASS DP-01-005 AC08-10 AC26-27 AC31 AC34 AC39 error.csv line 3, 50%, conflict, no sample, replay after interruption')

        rev=4
        start=perf_counter()
        for i in range(100):
            results=await asyncio.gather(*(save([dict(good,source_ref=f"S{i}-{j}")],vid,rev,status=None) for j in (1,2)))
            assert sorted(r.status_code for r in results)==[200,409]
            assert next(r for r in results if r.status_code==409).json()['detail']['code']=='E107'
            rev+=1
        print('PASS DP-01-005 AC17 100 two-writer races, one winner per revision, seconds',round(perf_counter()-start,3))
        unknowns=[dict(good,source_ref='M1',k02='X'),dict(good,source_ref='M2',k02='X',business_date='2027-04-02'),
                  dict(good,source_ref='M3',k02='Y')]
        await save(unknowns+[good],vid,rev)
        rev+=1
        check_id,q=await check(vid,rev)
        assert q['errors']==3 and q['passed']==1
        assert (await call('submit',dict(version_id=vid,report_id=check_id),rev=rev,status=409))['detail']['code']=='E107'
        exceptions=await call('reports/02',version_id=vid,unknown_only=True)
        assert exceptions['unknown_count']==2 and exceptions['total']==3
        assert all(x['snapshot'] and x['reason'] and x['conversion'] and x['code']=='E104' for x in exceptions['rows'])
        assert (await call('reports/02',version_id=vid,day='2027-04-02'))['unknown_count']==1
        assert (await call('reports/02',version_id=vid,day='2027-04-03'))['unknown_count'] is None
        print('PASS DP-01-005 IT04 three unknown rows, two distinct types, blocked submit and dated drilldown')
        lines=[dict(good,source_ref=f'S{i+1:02}',business_date=(date(2027,4,1)+timedelta(days=i)).isoformat()) for i in range(61)]
        lines[0].update(included=True,parent_ref='TOTAL-01')
        lines.extend([dict(good,source_ref='REF',x03='参考'),dict(good,source_ref='ORD',x03='订单')])
        await save(lines,vid,rev)
        rev+=1
        cid,q=await check(vid,rev)
        assert (await call('submit',dict(version_id=vid,report_id=prior),rev=rev,status=409))['detail']['code']=='E107'
        assert (await call('records',region='CN-W',status=404))=={'detail':'Not Found'}
        await call('records',scope_id='MBG-DEMO',version_id=vid,status=404)
        assert (await call('records/S01',version_id=vid))['result_value']=='24'
        sql("UPDATE dp.sale_access SET metrics=false WHERE model='TEST-DEMAND' AND actor='editor'")
        assert 'report' not in await call('records')
        await call('records/S01',version_id=vid,status=403)
        sql("UPDATE dp.sale_access SET metrics=true WHERE model='TEST-DEMAND' AND actor='editor'")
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
        sql("UPDATE dp.sale_access SET metrics=false WHERE model='TEST-DEMAND' AND actor=%s",(owner,))
        transfer=await call('tasks/transfer',dict(task,recipient=other,note='岗位失效'),other,rev)
        assert transfer['task']['due']==winner['due'] and transfer['task']['owner']==other
        sql("UPDATE dp.sale_access SET metrics=true WHERE model='TEST-DEMAND' AND actor=%s",(owner,))
        sql("""UPDATE dp.sale_version SET doc=jsonb_set(jsonb_set(doc,'{task,due}',to_jsonb(now()-interval '1 hour')),
            '{task,remind}',to_jsonb(now()-interval '3 hours')) WHERE id=%s""",(vid,))
        sale_reminders()
        sale_reminders()
        assert sql("SELECT count(*) FROM dp.sale_notice WHERE task=%s AND kind='late'",(task['task_id'],)).fetchone()[0]==1
        task['task_rev']=3
        await decide(other,decision='return')
        assert (await decide(other,409))['detail']['code']=='E106'
        print('PASS DP-01-005 AC15-16 AC19 AC21-25 denied scope, stale check, narrowed grant, independent review, transfer and one escalation')
        await save(lines,vid,rev)
        rev+=1
        cid,q=await check(vid,rev)
        task=await submit()
        await call('tasks/claim',task,'reviewer',rev)
        task['task_rev']=2
        sql("UPDATE dp.sale_source SET active=false WHERE id='D1'")
        assert (await decide('reviewer',409))['detail']['code']=='E105'
        sql("UPDATE dp.sale_source SET active=true WHERE id='D1'")
        with patch('app.modules.sales.publish',side_effect=RuntimeError('forced')):
            await decide('reviewer',503)
        assert (await call('records'))['state']=='REVIEW'
        assert not sql("SELECT count(*) FROM dp.sale_event WHERE model='TEST-DEMAND'").fetchone()[0]
        confirmed=await decide('reviewer',key='confirm')
        assert await decide('reviewer',key='confirm')==confirmed
        event=confirmed['event']
        await save([good],vid,rev,status=409)
        assert (await call('records/S01',version_id=vid))['raw']['source_ref']=='S01'
        dictionary=await call('dictionary',version_id=vid)
        spec=json.loads(Path('../contracts/events/dp01005.confirmed.v1.json').read_text())
        assert event['type']==spec['event_type'] and event['region']=='CN-E' and set(event)==set(spec['payload'])
        assert all(set(row)==set(spec['dictionary']['fields']) for row in dictionary['rows'])
        assert len(dictionary['rows'])==63 and dictionary['reference']['consumer']=='DP-07-007'
        by_ref={r['source_ref']:r for r in dictionary['rows']}
        assert by_ref['S01']['parent_ref']=='TOTAL-01' and by_ref['S01']['contribution']=='0'
        assert by_ref['REF']['contribution']=='0' and by_ref['ORD']['order_quantity']=='24'
        assert sum(int(r['contribution']) for r in dictionary['rows'])==60*24
        assert dictionary['reference']['version_id']==vid and dictionary['reference']['report_id']==cid
        sql("UPDATE dp.sale_source SET active=false WHERE id='D1'")
        await call('dictionary',version_id=vid,status=409)
        sql("UPDATE dp.sale_source SET active=true WHERE id='D1'")
        sql("UPDATE dp.sale_source SET active=false WHERE id='DI1'")
        await call('dictionary',version_id=vid,status=409)
        await save([good],rev=2,status=409)
        assert (await call('dictionary',version_id=vid,historical=True))['rows']==dictionary['rows']
        assert not (await call('records'))['valid']
        sql("UPDATE dp.sale_source SET active=true WHERE id='D1'")
        sql("UPDATE dp.sale_source SET active=true WHERE id='DI1'")
        print('PASS DP-01-005 AC12-14 AC20 AC28 AC40 IT02 immutable dictionary, revoked source blocked, rollback and DP-07-007 reference')

        async def notify(ev,target,seq,outcome=None):
            body=dict(version_id=ev['version_id'],event_id=ev['event_id'],target=target,outcome=outcome)
            return await call('demo/receipt' if outcome else 'retry',body,'publisher',seq)
        await notify(event,'TASK-CACHE',1,'acked')
        await notify(event,'DP-07-007',1,'failed')
        cut=sql("SELECT clock_timestamp()").fetchone()[0].isoformat()
        retry=await notify(event,'DP-07-007',2)
        assert retry['event_id']==event['event_id']
        delivery=await call('reports/03',version_id=vid)
        assert delivery['rate']==50 and all(row['task_id']==task['task_id'] for row in delivery['rows'])
        assert sum(bool(row['completed_at']) for row in delivery['rows'])==1
        rpt=await call('reports/02',version_id=vid)
        assert rpt['unknown_count']==0 and rpt['rows'][0]['result_value']=='24'
        assert (await call('records',measure_kind='参考',origin='PLAN',unit='箱'))['total']==1
        assert (await call('reports/02',actor='auditor',version_id=vid))=={'restricted':True}
        job=await call('exports',{'version_id':vid,'report':'02','measure_kind':'增量'},status=202)
        url='exports/'+job['id']+'/download'
        assert len(list(csv.reader(io.StringIO(await call(url)))))==62 and job['count']==61
        bypass=await api.get('http://test/api/dp/v1/exports/'+job['id']+'/download',headers={'X-Demo-Actor':'editor'})
        assert bypass.status_code==403
        assert (await api.get(other_api+url,headers={'X-Demo-Actor':'editor'})).status_code==404
        sql("UPDATE dp.sale_access SET download=false WHERE model='TEST-DEMAND' AND actor='editor'")
        await call(url,status=403)
        assert sql("SELECT count(*) FROM dp.audit WHERE action=%s AND result='403'",('DP-01-005.export.'+job['id'],)).fetchone()[0]==1
        print('PASS DP-01-005 AC29 AC31-33 AC35-37 IT04 only failed target, 50%, converted 24, masked report, 61 exported, revocation audited')
        old=vid
        await call('dictionary',version_id=old,actor='auditor',status=403)
        vid=(await save([dict(good,x01='3')],rev=2))['version_id']
        rev=1
        cid,q=await check(vid,rev)
        task=await submit()
        await call('tasks/claim',task,'reviewer',rev)
        task['task_rev']=2
        rows=(await call('records',actor='reviewer',version_id=vid))['report']['rows']
        assert rows[0]['measure_kind']=='增量' and rows[0]['result_value']=='36'
        latest=(await decide('reviewer'))['event']
        await notify(latest,'DP-07-007',1,'acked')
        await notify(event,'DP-07-007',3,'acked')
        assert (await call('dictionary',version_id=old,historical=True))['consumer_generation']==2
        assert (await call('reports/03',version_id=old,as_at=cut))['rate']==50
        assert (await call('reports/03',version_id=old))['rate']==100
        assert (await call('reports/02',version_id=vid))['rows'][0]['previous']=='24'
        print('PASS DP-01-005 AC14 AC30 exact previous value, delayed ack never regresses generation, historical rate 50 vs 100')

        bulk=[dict(good,source_ref=f'B{i}',k02=f'UNKNOWN-{i}' if i>=2 else ('INC' if i==0 else 'REF'),
                   x03='参考' if i==1 else '增量') for i in range(10000)]
        bulk_id=(await save(bulk,rev=3))['version_id']
        started=perf_counter()
        batch=await call('checks',dict(version_id=bulk_id),status=202)
        accepted=perf_counter()-started
        assert process_sale()
        elapsed=perf_counter()-started
        assert accepted<2 and elapsed<300
        summary=await call('reports/01',version_id=bulk_id)
        assert summary['total']==10000 and summary['passed']==2
        sql("UPDATE dp.sale_source SET active=false WHERE id='D1'")
        sql("""INSERT INTO dp.sale_source SELECT 'D2',model,region,product_id,config,true,expires,available
            FROM dp.sale_source WHERE id='D1'""")
        await call('save',dict(source_id='D2',lines=[good],version_id=bulk_id),rev=1)
        _,recovered=await check(bulk_id,2)
        assert recovered['rows'][0]['source_id']=='D2' and recovered['rows'][0]['result_value']=='24'
        assert (await call('records',version_id=bulk_id,measure_kind='增量',day='2027-04-01'))['total']==1
        assert (await call('records',version_id=bulk_id,day='2027-04-02'))['total']==0
        print('PASS DP-01-005 AC13 revoked input rebound to D2 with new revision and new evidence')
        async def page(i):
            start=perf_counter()
            r=await call('records',version_id=old,limit=50,offset=(i%2)*50,measure_kind='增量')
            assert r['total']==61 and len(r['report']['rows'])==(11 if i%2 else 50)
            return perf_counter()-start
        times=await asyncio.gather(*(page(i) for i in range(20)))
        assert sorted(times)[18]<1
        print(f'PASS DP-01-005 AC38 final smoke 20 concurrent filtered queries, pages 50+11, P95 {sorted(times)[18]:.4f}s')
        sql("UPDATE dp.grant_scope SET quantity=false WHERE model='TEST-DEMAND' AND actor='editor'")
        assert (await call('reports/02',actor='editor',version_id=old))=={'restricted':True}
        sql("UPDATE dp.grant_scope SET quantity=true WHERE model='TEST-DEMAND' AND actor='editor'")
        filters=dict(version_id=old,origin='PLAN',demand_type='REF',unit='箱')
        assert (await call('records',**filters))['total']==1
        assert (await call('reports/02',**filters))['rows'][0]['source_ref']=='REF'
        assert (await call('reports/02',**dict(filters,unit='件')))['total']==0
        sql("UPDATE dp.sale_access SET download=true WHERE model='TEST-DEMAND' AND actor='editor'")
        job=await call('exports',dict(filters,report='02'),status=202)
        output=list(csv.DictReader(io.StringIO(await call('exports/'+job['id']+'/download'))))
        assert len(output)==1 and output[0]['source_ref']=='REF' and output[0]['contribution']=='0'
        print('PASS DP-01-005 AC01 AC37 origin, demand type and unit consistent across records, report and CSV')
        if evidence_dir:
            (Path(evidence_dir)/'requests.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in traces))
        print(f'PASS DP-01-005 10000 rows, accepted {accepted:.3f}s, checked {elapsed:.3f}s, 2 valid and 9998 unknown demand types')


assert os.environ['DP_DATABASE']=='dp_test'
with psycopg.connect(host=os.environ['DP_SOCKET'],port=15432,dbname='dp_test',user='dp_migrate',autocommit=True) as db:
    asyncio.run(run(db))
