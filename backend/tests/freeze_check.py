"""DP-01-008 local ACs. Isolate the API fixtures from interactive MBG-DEMO."""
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
    sql("""INSERT INTO dp.scope VALUES('T-DEMO','MBG','TEST-FREEZE');
        INSERT INTO dp.grant_scope SELECT actor,tenant,bu,'TEST-FREEZE',role,full_scope,quantity
            FROM dp.grant_scope WHERE model='MBG-DEMO';
        INSERT INTO dp.product_version(tenant,bu,model,version_code,snapshot_id,window_from,window_to,is_current)
            SELECT tenant,bu,'TEST-FREEZE',version_code,snapshot_id,window_from,window_to,true
            FROM dp.product_version WHERE model='MBG-DEMO' AND version_code='V08';
        INSERT INTO dp.sale_source SELECT 'FRZW','TEST-FREEZE',s.region,v.id,s.config,true,s.expires,s.available
            FROM dp.sale_source s CROSS JOIN dp.product_version v WHERE v.model='TEST-FREEZE' AND s.id='WAVE-E1';
        INSERT INTO dp.sale_source SELECT 'FRZR','TEST-FREEZE',s.region,v.id,jsonb_set(s.config,'{upstream}','"FRZW"'),true,s.expires,s.available
            FROM dp.sale_source s CROSS JOIN dp.product_version v WHERE v.model='TEST-FREEZE' AND s.id='ROL-01';
        INSERT INTO dp.sale_source SELECT 'FRZS','TEST-FREEZE',s.region,v.id,jsonb_set(s.config,'{upstream}','"FRZR"'),true,s.expires,s.available
            FROM dp.sale_source s CROSS JOIN dp.product_version v WHERE v.model='TEST-FREEZE' AND s.id='SOP-01';
        INSERT INTO dp.sale_source SELECT name,'TEST-FREEZE',s.region,v.id,jsonb_set(s.config,'{upstream}','"FRZS"'),true,s.expires,s.available
            FROM dp.sale_source s CROSS JOIN dp.product_version v CROSS JOIN (VALUES('FRZ1'),('FRZ2')) names(name)
            WHERE v.model='TEST-FREEZE' AND s.id='WIN-01';
        INSERT INTO dp.sale_access SELECT 'TEST-FREEZE',region,actor,metrics,download,customer_ids FROM dp.sale_access
            WHERE model='MBG-DEMO' AND region='freeze:CN-E'""")
    assets=next(Path('../docs/prd').glob('**/DP-01-008_*/assets/v02'))
    def fixture(name):
        with (assets/name).open(encoding='utf-8-sig') as f:
            return list(csv.DictReader(f))
    evidence_dir=os.getenv('DP_FREEZE_EVIDENCE')
    traces=[]
    good=fixture('valid.csv')[0]
    bad=fixture('error.csv')
    expected=json.loads((assets/'expected.json').read_text())
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test/api/dp/v1/features/dp01008/') as api:
        async def call(path,body=None,actor='editor',rev=1,status=200,key=None,**params):
            r=await api.request('GET' if body is None else 'POST',path,json=body,
                headers={'X-Demo-Actor':actor,'If-Match':str(rev),'Idempotency-Key':key or str(uuid4())},
                params={'scope_id':'TEST-FREEZE','region':'CN-E',**params})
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

        async def preview(status=200,source="FRZ1",**values):
            return await call('preview',dict(scope_id='TEST-FREEZE',source_id=source,line={**good,**values}),status=status)

        await call('records',scope_id='MBG-DEMO',region='CN-S',actor='reviewer',status=404)
        assert await call('regions')==['CN-E']
        await call('records',region='freeze:CN-E',status=404)
        other_api='http://test/api/dp/v1/features/dp01002/'
        assert (await api.get(other_api+'records?scope_id=TEST-FREEZE&region=freeze:CN-E',
                headers={'X-Demo-Actor':'editor'})).status_code==404
        r=await preview()
        assert r['result_value']==expected['value'] and r['rule']==expected['rule']
        assert r['segment']=='APR+' and r['first_open']=='B02' and r['freeze_band']=='冻结'
        assert (await preview())['result_value']==r['result_value']
        assert (await preview(business_date='2027-03-31',k02='B02'))['segment']=='MAR'
        assert (await preview(k02='B05',x01='4'))['actions']==['edit']
        published=await preview(k01='发布版',k02='B05',x01='4')
        assert published['rule']=='R04' and published['actions']==['derive'] and published['result_value']=='只读'
        assert not (await preview(k03='观察员',x03='观察员',x02='0'))['actions']
        for args,code in [(dict(k01=''),'E102'),(dict(x03='其他'),'E101'),(dict(k02='B02'),'E109'),
                          (dict(x01='0'),'E109'),(dict(x02='-1'),'E109'),(dict(x02='1',quantity='3'),'E109')]:
            assert (await preview(403 if code=='E101' else 422,**args))['detail']['code']==code
        print('PASS DP-01-008 AC01-07 AC11 IT01 open bucket shift, role intersection, immutable published forecast')

        async def save(lines,v=None,rev=1,**kw):
            return await call('save',dict(source_id='FRZ1',lines=lines,version_id=v),rev=rev,**kw)
        initial=await save(bad,key='initial')
        assert await save(bad,key='initial')==initial
        assert (await save([good],key='initial',status=409))['detail']['code']=='E108'
        vid=initial['version_id']
        async def check(vid,rev,fail=False):
            job=await call('checks',dict(version_id=vid),rev=rev,status=202)
            url='checks/'+job['report_id']
            assert (await call(url))['state']=='CHECKING'
            if fail:
                with patch('app.modules.freeze.evaluate',side_effect=RuntimeError('forced')):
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
        assert (await call('reports/02',version_id=vid))['restricted_count'] is None
        await save([],vid)
        _,q=await check(vid,2)
        assert (await call('reports/01',version_id=vid))['rate'] is None
        await save([good,dict(good,x02='1')],vid,2)
        _,q=await check(vid,3)
        assert q['errors']==2 and all(x['code']=='E103' and x['conflict']==[2,3] for x in q['rows'])
        await save([good,good],vid,3)
        prior,q=await check(vid,4,True)
        assert q['duplicates']==1 and q['checked']==1 and q['rows'][0]['result_value']=='只读'
        assert (await call('reports/01',version_id=vid,check_id=cid))['rate']==50
        print('PASS DP-01-008 AC08-10 AC26-27 AC31 AC34 AC39 error.csv line 3, 50%, conflict, no sample, replay after interruption')

        rev=4
        start=perf_counter()
        for i in range(100):
            results=await asyncio.gather(*(save([dict(good,source_ref=f"S{i}-{j}")],vid,rev,status=None) for j in (1,2)))
            assert sorted(r.status_code for r in results)==[200,409]
            assert next(r for r in results if r.status_code==409).json()['detail']['code']=='E107'
            rev+=1
        print('PASS DP-01-008 AC17 100 two-writer races, one winner per revision, seconds',round(perf_counter()-start,3))
        from datetime import datetime,timedelta
        until=sql("SELECT clock_timestamp()+interval '1 day'").fetchone()[0]
        def node(i):
            return dict(good,source_ref=f'N{i}',k02=f'B{i+3:02}',x01=str(i+2))
        limited=dict(node(1),object_id='MBG-E',quantity='5',expires_at=until.isoformat())
        await save([dict(limited,expires_at='')],vid,rev)
        rev+=1
        check_id,q=await check(vid,rev)
        assert q['errors']==1 and q['rows'][0]['field']=='expires_at'
        await call('submit',dict(version_id=vid,report_id=check_id),rev=rev,status=409)
        lines=[good,limited,dict(node(2),k01='发布版'),dict(node(3),k01='已确认')]+[node(i) for i in range(4,61)]
        await save(lines,vid,rev)
        rev+=1
        cid,q=await check(vid,rev)
        assert (await call('submit',dict(version_id=vid,report_id=prior),rev=rev,status=409))['detail']['code']=='E107'
        assert (await call('records',region='CN-W',status=404))=={'detail':'Not Found'}
        await call('records',scope_id='MBG-DEMO',version_id=vid,status=404)
        assert (await call('records/S01',version_id=vid))['result_value']=='只读'
        sql("UPDATE dp.sale_access SET metrics=false WHERE model='TEST-FREEZE' AND actor='editor'")
        assert 'report' not in await call('records')
        await call('records/S01',version_id=vid,status=403)
        sql("UPDATE dp.sale_access SET metrics=true WHERE model='TEST-FREEZE' AND actor='editor'")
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
        sql("UPDATE dp.sale_access SET metrics=false WHERE model='TEST-FREEZE' AND actor=%s",(owner,))
        transfer=await call('tasks/transfer',dict(task,recipient=other,note='岗位失效'),other,rev)
        assert transfer['task']['due']==winner['due'] and transfer['task']['owner']==other
        sql("UPDATE dp.sale_access SET metrics=true WHERE model='TEST-FREEZE' AND actor=%s",(owner,))
        sql("""UPDATE dp.sale_version SET doc=jsonb_set(jsonb_set(doc,'{task,due}',to_jsonb(now()-interval '1 hour')),
            '{task,remind}',to_jsonb(now()-interval '3 hours')) WHERE id=%s""",(vid,))
        sale_reminders()
        sale_reminders()
        assert sql("SELECT count(*) FROM dp.sale_notice WHERE task=%s AND kind='late'",(task['task_id'],)).fetchone()[0]==1
        task['task_rev']=3
        await decide(other,decision='return')
        assert (await decide(other,409))['detail']['code']=='E106'
        print('PASS DP-01-008 AC15-16 AC19 AC21-25 denied scope, stale check, narrowed grant, independent review, transfer and one escalation')
        await save(lines,vid,rev)
        rev+=1
        cid,q=await check(vid,rev)
        task=await submit()
        await call('tasks/claim',task,'reviewer',rev)
        task['task_rev']=2
        sql("UPDATE dp.sale_source SET active=false WHERE id='FRZ1'")
        assert (await decide('reviewer',409))['detail']['code']=='E105'
        sql("UPDATE dp.sale_source SET active=true WHERE id='FRZ1'")
        with patch('app.modules.cycle.server_time',return_value=until):
            assert (await decide('reviewer',409))['detail']['code']=='E105'
        with patch('app.modules.sales.publish',side_effect=RuntimeError('forced')):
            await decide('reviewer',503)
        assert (await call('records'))['state']=='REVIEW'
        assert not sql("SELECT count(*) FROM dp.sale_event WHERE model='TEST-FREEZE'").fetchone()[0]
        confirmed=await decide('reviewer',key='confirm')
        assert await decide('reviewer',key='confirm')==confirmed
        event=confirmed['event']
        await save([good],vid,rev,status=409)
        assert (await call('records/S01',version_id=vid))['raw']['source_ref']=='S01'
        transitions=await call('transitions',version_id=vid)
        spec=json.loads(Path('../contracts/events/dp01008.confirmed.v1.json').read_text())
        assert event['type']==spec['event_type'] and event['region']=='CN-E' and set(event)==set(spec['payload'])
        assert all(set(row)==set(spec['transitions']['fields']) for row in transitions['rows'])
        assert len(transitions['rows'])==61 and transitions['reference']['consumer']=='DP-05-004'
        by_ref={r['source_ref']:r for r in transitions['rows']}
        assert by_ref['S01']['result_value']=='只读'
        assert (await call('records',version_type='工作版',bucket='B03'))['total']==1
        assert transitions['reference']['version_id']==vid and transitions['reference']['report_id']==cid
        sql("UPDATE dp.sale_source SET active=false WHERE id='FRZ1'")
        await call('transitions',version_id=vid,status=409)
        sql("UPDATE dp.sale_source SET active=true WHERE id='FRZ1'")
        sql("UPDATE dp.sale_source SET active=false WHERE id='FRZW'")
        await call('transitions',version_id=vid,status=409)
        await save([good],rev=2,status=409)
        assert (await call('transitions',version_id=vid,historical=True))['rows']==transitions['rows']
        assert not (await call('records'))['valid']
        sql("UPDATE dp.sale_source SET active=true WHERE id='FRZ1'")
        sql("UPDATE dp.sale_source SET active=true WHERE id='FRZW'")
        print('PASS DP-01-008 AC12-14 AC20 AC28 AC40 IT02 immutable transitions, revoked source blocked, rollback and DP-05-004 reference')

        async def notify(ev,target,seq,outcome=None):
            body=dict(version_id=ev['version_id'],event_id=ev['event_id'],target=target,outcome=outcome)
            return await call('demo/receipt' if outcome else 'retry',body,'publisher',seq)
        await notify(event,'TASK-CACHE',1,'acked')
        await notify(event,'DP-05-004',1,'failed')
        cut=sql("SELECT clock_timestamp()").fetchone()[0].isoformat()
        retry=await notify(event,'DP-05-004',2)
        assert retry['event_id']==event['event_id']
        delivery=await call('reports/03',version_id=vid)
        assert delivery['rate']==50 and all(row['task_id']==task['task_id'] for row in delivery['rows'])
        assert sum(bool(row['completed_at']) for row in delivery['rows'])==1
        rpt=await call('reports/02',version_id=vid)
        assert rpt['restricted_count']==2 and rpt['rows'][0]['result_value']=='只读'
        assert (await call('records',bucket='B03'))['total']==1
        assert (await call('reports/02',actor='auditor',version_id=vid))=={'restricted':True}
        job=await call('exports',{'version_id':vid,'report':'02','role':'销售'},status=202)
        url='exports/'+job['id']+'/download'
        assert len(list(csv.reader(io.StringIO(await call(url)))))==62 and job['count']==61
        bypass=await api.get('http://test/api/dp/v1/exports/'+job['id']+'/download',headers={'X-Demo-Actor':'editor'})
        assert bypass.status_code==403
        assert (await api.get(other_api+url,headers={'X-Demo-Actor':'editor'})).status_code==404
        sql("UPDATE dp.sale_access SET download=false WHERE model='TEST-FREEZE' AND actor='editor'")
        await call(url,status=403)
        assert sql("SELECT count(*) FROM dp.audit WHERE action=%s AND result='403'",('DP-01-008.export.'+job['id'],)).fetchone()[0]==1
        print('PASS DP-01-008 AC29 AC31-33 AC35-37 IT04 only failed target, 50%, read-only, masked report, 61 exported, revocation audited')
        assert (await call('records'))['report']['impact']==[dict(unit='MBG-E',batch='FB-04')]
        def change(ref,**kw):
            return dict(version_id=vid,source_ref=ref,object_id='MBG-E',action='edit',**kw)
        await call('forecast',change('S01',quantity=1),status=409)
        await call('forecast',change('N2',quantity=1),status=409)
        await call('forecast',change('N3',quantity=1),status=409)
        await call('forecast',change('N1',quantity=6),status=422)
        await call('forecast',{**change('N1',quantity=1),'object_id':'OTHER'},status=403)
        await call('forecast',change('N4',quantity=1),actor='reviewer',status=403)
        saved=await call('forecast',change('N1',quantity=5),key='limit')
        assert saved==await call('forecast',change('N1',quantity=5),key='limit')
        with patch('app.modules.cycle.server_time',return_value=until):
            await call('forecast',change('N1',quantity=1,forecast_id=saved['forecast_id']),rev=2,status=409)
            assert not next(r for r in (await call('transitions',version_id=vid))['rows'] if r['source_ref']=='N1')['actions']
        for ref in ('N2','N3'):
            derived=await call('forecast',{**change(ref),'action':'derive'})
            assert derived['parent']['source_ref']==ref and derived['version_type']=='工作版'
            await call('forecast',change(ref,quantity=1),rev=2,status=409)
            revised=await call('forecast',change(ref,quantity=7,forecast_id=derived['forecast_id']),rev=2)
            assert revised['quantity']==7 and revised['parent']==derived['parent']
        assert (await call('forecast',change('N4',quantity=3)))['quantity']==3
        assert (await call('forecast',version_id=vid,source_ref='N4'))['quantity']==3
        assert (await call('transitions',version_id=vid))['rows']==transitions['rows']
        cells=await call('reports/02',version_id=vid,restricted_only=True)
        assert cells['total']==2 and all(r['reason'] and r['snapshot']=='FRZS' for r in cells['rows'])
        assert (await call('reports/02',version_id=vid,role='OTHER'))['restricted_count'] is None
        print('PASS DP-01-008 IT03 IT04 approved object, cap, expiry, published and confirmed derivation, read-only parent, two restricted cells')
        old=vid
        await call('transitions',version_id=old,actor='auditor',status=403)
        vid=(await call('save',dict(source_id='FRZ2',lines=[dict(good,x02='0')]),rev=2))['version_id']
        rev=1
        cid,q=await check(vid,rev)
        task=await submit()
        await call('tasks/claim',task,'reviewer',rev)
        task['task_rev']=2
        rows=(await call('records',actor='reviewer',version_id=vid))['report']['rows']
        assert rows[0]['source_id']=='FRZ2' and rows[0]['result_value']=='可编辑'
        latest=(await decide('reviewer'))['event']
        await notify(latest,'DP-05-004',1,'acked')
        await notify(event,'DP-05-004',3,'acked')
        assert (await call('transitions',version_id=old,historical=True))['consumer_generation']==2
        assert (await call('reports/03',version_id=old,as_at=cut))['rate']==50
        assert (await call('reports/03',version_id=old))['rate']==100
        assert (await call('reports/02',version_id=vid))['rows'][0]['previous']=='只读'
        print('PASS DP-01-008 AC14 AC30 exact previous value, delayed ack never regresses generation, historical rate 50 vs 100')

        assert (await call('transitions',version_id=old,historical=True))['rows']==transitions['rows']
        assert (await call('transitions',version_id=vid))['rows'][0]['result_value']=='可编辑'
        await call('forecast',dict(version_id=old,source_ref='N4',action='edit',quantity=4,object_id='MBG-E'),status=409)
        bulk=[good,node(1)]+[dict(good,source_ref=f'B{i}',k02=f'UNKNOWN-{i}',x01='1') for i in range(9998)]
        bulk_id=(await save(bulk,rev=3))['version_id']
        started=perf_counter()
        batch=await call('checks',dict(version_id=bulk_id),status=202)
        accepted=perf_counter()-started
        assert process_sale()
        elapsed=perf_counter()-started
        assert accepted<2 and elapsed<300
        summary=await call('reports/01',version_id=bulk_id)
        assert summary['total']==10000 and summary['passed']==2
        sql("UPDATE dp.sale_source SET active=false WHERE id='FRZ1'")
        await call('save',dict(source_id='FRZ2',lines=[dict(good,x02='0')],version_id=bulk_id),rev=1)
        _,recovered=await check(bulk_id,2)
        assert recovered['rows'][0]['source_id']=='FRZ2' and recovered['rows'][0]['result_value']=='可编辑'
        assert (await call('records',version_id=bulk_id,bucket='B03',day='2027-04-01'))['total']==1
        assert (await call('records',version_id=bulk_id,day='2027-04-02'))['total']==0
        print('PASS DP-01-008 AC13 revoked input rebound to FRZ2 with new revision and new evidence')
        async def page(i):
            start=perf_counter()
            r=await call('records',version_id=old,limit=50,offset=(i%2)*50,role='销售')
            assert r['total']==61 and len(r['report']['rows'])==(11 if i%2 else 50)
            return perf_counter()-start
        times=await asyncio.gather(*(page(i) for i in range(20)))
        assert sorted(times)[18]<1
        print(f'PASS DP-01-008 AC38 final smoke 20 concurrent filtered queries, pages 50+11, P95 {sorted(times)[18]:.4f}s')
        sql("UPDATE dp.grant_scope SET quantity=false WHERE model='TEST-FREEZE' AND actor='editor'")
        assert (await call('reports/02',actor='editor',version_id=old))=={'restricted':True}
        sql("UPDATE dp.grant_scope SET quantity=true WHERE model='TEST-FREEZE' AND actor='editor'")
        filters=dict(version_id=old,bucket='B03',day='2027-04-01')
        assert (await call('records',**filters))['total']==1
        assert (await call('reports/02',**filters))['rows'][0]['source_ref']=='S01'
        sql("UPDATE dp.sale_access SET download=true WHERE model='TEST-FREEZE' AND actor='editor'")
        job=await call('exports',dict(filters,report='02'),status=202)
        output=list(csv.DictReader(io.StringIO(await call('exports/'+job['id']+'/download'))))
        assert len(output)==1 and output[0]['source_ref']=='S01' and output[0]['result_value']=='只读'
        print('PASS DP-01-008 AC01 AC37 bucket and day consistent across records, report and CSV')
        assert (await call('records',version_id=old,role='OTHER'))['total']==0
        job=await call('exports',dict(version_id=old,report='02',restricted_only=True),status=202)
        output=list(csv.DictReader(io.StringIO(await call('exports/'+job['id']+'/download'))))
        assert len(output)==2 and {x['freeze_band'] for x in output}=={'冻结','半冻结'}
        print('PASS DP-01-008 IT04 restricted cells export')
        if evidence_dir:
            (Path(evidence_dir)/'requests.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in traces))
        print(f'PASS DP-01-008 10000 rows, accepted {accepted:.3f}s, checked {elapsed:.3f}s, 2 valid and 9998 invalid buckets')


assert os.environ['DP_DATABASE']=='dp_test'
with psycopg.connect(host=os.environ['DP_SOCKET'],port=15432,dbname='dp_test',user='dp_migrate',autocommit=True) as db:
    asyncio.run(run(db))
