"""DP-01-011 local ACs. Isolate the API fixtures from interactive MBG-DEMO."""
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
    sql("""INSERT INTO dp.scope VALUES('T-DEMO','MBG','TEST-SUBMISSION');
        INSERT INTO dp.grant_scope SELECT actor,tenant,bu,'TEST-SUBMISSION',role,full_scope,quantity
            FROM dp.grant_scope WHERE model='MBG-DEMO';
        INSERT INTO dp.product_version(tenant,bu,model,version_code,snapshot_id,window_from,window_to,is_current)
            SELECT tenant,bu,'TEST-SUBMISSION',version_code,snapshot_id,window_from,window_to,true
            FROM dp.product_version WHERE model='MBG-DEMO' AND version_code='V08';
        INSERT INTO dp.sale_source SELECT 'FLOWTW','TEST-SUBMISSION',s.region,v.id,s.config,true,s.expires,s.available
            FROM dp.sale_source s CROSS JOIN dp.product_version v WHERE v.model='TEST-SUBMISSION' AND s.id='WAVE-E1';
        INSERT INTO dp.sale_source SELECT 'FLOWTR','TEST-SUBMISSION',s.region,v.id,jsonb_set(s.config,'{upstream}','"FLOWTW"'),true,s.expires,s.available
            FROM dp.sale_source s CROSS JOIN dp.product_version v WHERE v.model='TEST-SUBMISSION' AND s.id='ROL-01';
        INSERT INTO dp.sale_source SELECT 'FLOWTS','TEST-SUBMISSION',s.region,v.id,jsonb_set(s.config,'{upstream}','"FLOWTR"'),true,s.expires,s.available
            FROM dp.sale_source s CROSS JOIN dp.product_version v WHERE v.model='TEST-SUBMISSION' AND s.id='SOP-01';
        INSERT INTO dp.sale_source SELECT name,'TEST-SUBMISSION',s.region,v.id,jsonb_set(s.config,'{upstream}','"FLOWTS"'),true,s.expires,s.available
            FROM dp.sale_source s CROSS JOIN dp.product_version v CROSS JOIN (VALUES('FLOWT1'),('FLOWT2')) names(name)
            WHERE v.model='TEST-SUBMISSION' AND s.id='FLOW-01';
        INSERT INTO dp.sale_access SELECT 'TEST-SUBMISSION',region,actor,metrics,download,customer_ids FROM dp.sale_access
            WHERE model='MBG-DEMO' AND region='submission:CN-E'""")
    assets=next(Path('../docs/prd').glob('**/DP-01-011_*/assets/v02'))
    def fixture(name):
        with (assets/name).open(encoding='utf-8-sig') as f:
            return list(csv.DictReader(f))
    evidence_dir=os.getenv('DP_SUBMISSION_EVIDENCE')
    traces=[]
    good=fixture('valid.csv')[0]
    bad=fixture('error.csv')
    expected=json.loads((assets/'expected.json').read_text())
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test/api/dp/v1/features/dp01011/') as api:
        async def call(path,body=None,actor='editor',rev=1,status=200,key=None,**params):
            r=await api.request('GET' if body is None else 'POST',path,json=body,
                headers={'X-Demo-Actor':actor,'If-Match':str(rev),'Idempotency-Key':key or str(uuid4())},
                params={'scope_id':'TEST-SUBMISSION','region':'CN-E',**params})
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

        async def preview(status=200,source="FLOWT1",**values):
            return await call('preview',dict(scope_id='TEST-SUBMISSION',source_id=source,line={**good,**values}),status=status)

        await call('records',scope_id='MBG-DEMO',region='CN-S',actor='reviewer',status=404)
        assert await call('regions')==['CN-E']
        await call('records',region='submission:CN-E',status=404)
        other_api='http://test/api/dp/v1/features/dp01002/'
        assert (await api.get(other_api+'records?scope_id=TEST-SUBMISSION&region=submission:CN-E',
                headers={'X-Demo-Actor':'editor'})).status_code==404
        r=await preview()
        assert r['result_value']==expected['value'] and r['rule']==expected['rule']
        assert r['segment']=='APR+' and r['submit_level']=='机型' and r['snapshot']=='FLOWTS'
        assert r['unit']=='2027-04/C1/M1' and len(r['configs'])==3
        assert (await preview())['unit']==r['unit']
        assert (await preview(business_date='2027-03-31',k01='2027-03'))['segment']=='MAR'
        assert (await preview(mode='只读汇总',k02='CUSTOMER',x02='客户'))['result_value']=='0'
        for args,code in [(dict(k01=''),'E102'),(dict(k03='INVALID'),'E104'),(dict(x03='-1'),'E109'),
                          (dict(x02='客户'),'E109'),(dict(submitter=''),'E102'),(dict(auditor=''),'E102'),
                          (dict(auditor='SALES-A'),'E109'),(dict(k01='2027-03'),'E104')]:
            assert (await preview(422,**args))['detail']['code']==code
        print('PASS DP-01-011 AC01-07 AC11 IT01 IT03 cycle boundary, three references, read-only and role separation')

        async def save(lines,v=None,rev=1,**kw):
            return await call('save',dict(source_id='FLOWT1',lines=lines,version_id=v),rev=rev,**kw)
        initial=await save(bad,key='initial')
        assert await save(bad,key='initial')==initial
        assert (await save([good],key='initial',status=409))['detail']['code']=='E108'
        vid=initial['version_id']
        async def check(vid,rev,fail=False):
            job=await call('checks',dict(version_id=vid),rev=rev,status=202)
            url='checks/'+job['report_id']
            assert (await call(url))['state']=='CHECKING'
            if fail:
                with patch('app.modules.submission.evaluate',side_effect=RuntimeError('forced')):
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
        assert (await call('reports/02',version_id=vid))['overlap_count'] is None
        await save([],vid)
        _,q=await check(vid,2)
        assert (await call('reports/01',version_id=vid))['rate'] is None
        await save([good,dict(good,submitter='SALES-B')],vid,2)
        _,q=await check(vid,3)
        assert q['errors']==2 and all(x['code']=='E103' and x['conflict']==[2,3] for x in q['rows'])
        await save([good,good],vid,3)
        prior,q=await check(vid,4,True)
        assert q['duplicates']==1 and q['checked']==1 and q['rows'][0]['result_value']=='1'
        assert (await call('reports/01',version_id=vid,check_id=cid))['rate']==50
        print('PASS DP-01-011 AC08-10 AC26-27 AC31 AC34 AC39 error.csv line 3, 50%, conflict, no sample, replay after interruption')

        rev=4
        start=perf_counter()
        for i in range(100):
            results=await asyncio.gather(*(save([dict(good,source_ref=f"S{i}-{j}")],vid,rev,status=None) for j in (1,2)))
            assert sorted(r.status_code for r in results)==[200,409]
            assert next(r for r in results if r.status_code==409).json()['detail']['code']=='E107'
            rev+=1
        print('PASS DP-01-011 AC17 100 two-writer races, one winner per revision, seconds',round(perf_counter()-start,3))
        def node(i):
            return dict(good,source_ref=f'N{i}',k03=f'E{i+1}')
        await save([good,dict(good,source_ref='S02',x02='客户',k02='CUSTOMER'),node(1)],vid,rev)
        rev+=1
        check_id,q=await check(vid,rev)
        assert q['errors']==2 and q['passed']==1
        conflicts=await call('reports/02',version_id=vid,overlap_only=True)
        assert conflicts['overlap_count']==1 and conflicts['total']==2
        assert all(r['rule']=='R04' and r['snapshot']=='FLOWTS' and r['field']=='submit_level' and r['reason'] for r in conflicts['rows'])
        await call('submit',dict(version_id=vid,report_id=check_id),rev=rev,status=409)
        await save([dict(good,submitter=''),dict(node(1),auditor='SALES-A')],vid,rev)
        rev+=1
        failed,q=await check(vid,rev)
        assert q['errors']==2 and all(r['rule']=='R04' for r in q['rows'])
        notices=await call('escalations',actor='reviewer')
        assert len(notices)==1 and len(notices[0]['items'])==2 and notices[0]['report_id']==failed
        assert await call('escalations',actor='reviewer2')==[]
        await call('escalations',actor='auditor',status=403)
        await call('submit',dict(version_id=vid,report_id=failed),rev=rev,status=409)
        lines=[good,dict(good,source_ref='REF'),dict(good,source_ref='TOTAL',mode='只读汇总',k02='CUSTOMER',x02='客户')]+[node(i) for i in range(3,61)]
        await save(lines,vid,rev)
        rev+=1
        cid,q=await check(vid,rev)
        assert not await call('escalations',actor='reviewer')
        assert sum(int(r['result_value']) for r in q['rows'])==59
        assert (await call('submit',dict(version_id=vid,report_id=prior),rev=rev,status=409))['detail']['code']=='E107'
        assert (await call('records',region='CN-W',status=404))=={'detail':'Not Found'}
        await call('records',scope_id='MBG-DEMO',version_id=vid,status=404)
        assert (await call('records/S01',version_id=vid))['result_value']=='1'
        sql("UPDATE dp.sale_access SET metrics=false WHERE model='TEST-SUBMISSION' AND actor='editor'")
        assert 'report' not in await call('records')
        await call('records/S01',version_id=vid,status=403)
        sql("UPDATE dp.sale_access SET metrics=true WHERE model='TEST-SUBMISSION' AND actor='editor'")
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
        sql("UPDATE dp.sale_access SET metrics=false WHERE model='TEST-SUBMISSION' AND actor=%s",(owner,))
        transfer=await call('tasks/transfer',dict(task,recipient=other,note='岗位失效'),other,rev)
        assert transfer['task']['due']==winner['due'] and transfer['task']['owner']==other
        sql("UPDATE dp.sale_access SET metrics=true WHERE model='TEST-SUBMISSION' AND actor=%s",(owner,))
        sql("""UPDATE dp.sale_version SET doc=jsonb_set(jsonb_set(doc,'{task,due}',to_jsonb(now()-interval '1 hour')),
            '{task,remind}',to_jsonb(now()-interval '3 hours')) WHERE id=%s""",(vid,))
        sale_reminders()
        sale_reminders()
        assert sql("SELECT count(*) FROM dp.sale_notice WHERE task=%s AND kind='late'",(task['task_id'],)).fetchone()[0]==1
        task['task_rev']=3
        await decide(other,decision='return')
        assert (await decide(other,409))['detail']['code']=='E106'
        print('PASS DP-01-011 AC15-16 AC19 AC21-25 denied scope, stale check, narrowed grant, independent review, transfer and one escalation')
        await save(lines,vid,rev)
        rev+=1
        cid,q=await check(vid,rev)
        task=await submit()
        await call('tasks/claim',task,'reviewer',rev)
        task['task_rev']=2
        sql("UPDATE dp.sale_source SET active=false WHERE id='FLOWT1'")
        assert (await decide('reviewer',409))['detail']['code']=='E105'
        sql("UPDATE dp.sale_source SET active=true WHERE id='FLOWT1'")
        with patch('app.modules.sales.publish',side_effect=RuntimeError('forced')):
            await decide('reviewer',503)
        assert (await call('records'))['state']=='REVIEW'
        assert not sql("SELECT count(*) FROM dp.sale_event WHERE model='TEST-SUBMISSION'").fetchone()[0]
        confirmed=await decide('reviewer',key='confirm')
        assert await decide('reviewer',key='confirm')==confirmed
        event=confirmed['event']
        await save([good],vid,rev,status=409)
        assert (await call('records/S01',version_id=vid))['raw']['source_ref']=='S01'
        dispatch=await call('submission-templates',version_id=vid)
        spec=json.loads(Path('../contracts/events/dp01011.confirmed.v1.json').read_text())
        assert event['type']==spec['event_type'] and event['region']=='CN-E' and set(event)==set(spec['payload'])
        assert all(set(row)==set(spec['submission_templates']['fields']) for row in dispatch['rows'])
        assert len(dispatch['rows'])==59 and dispatch['reference']['consumer']=='DP-13-001'
        by_ref={r['source_ref']:r for r in dispatch['rows']}
        assert by_ref['S01']['result_value']=='1'
        assert (await call('records',level_id='MODEL',responsibility='E4'))['total']==1
        assert dispatch['reference']['version_id']==vid and dispatch['reference']['report_id']==cid
        sql("UPDATE dp.sale_source SET active=false WHERE id='FLOWT1'")
        await call('submission-templates',version_id=vid,status=409)
        sql("UPDATE dp.sale_source SET active=true WHERE id='FLOWT1'")
        sql("UPDATE dp.sale_source SET active=false WHERE id='FLOWTW'")
        await call('submission-templates',version_id=vid,status=409)
        await save([good],rev=2,status=409)
        assert (await call('submission-templates',version_id=vid,historical=True))['rows']==dispatch['rows']
        assert not (await call('records'))['valid']
        sql("UPDATE dp.sale_source SET active=true WHERE id='FLOWT1'")
        sql("UPDATE dp.sale_source SET active=true WHERE id='FLOWTW'")
        print('PASS DP-01-011 AC12-14 AC20 AC28 AC40 IT02 immutable submission templates, revoked source blocked, rollback and DP-13-001 reference')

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
        rpt=await call('reports/02',version_id=vid,limit=100)
        assert rpt['overlap_count']==0 and next(r for r in rpt['rows'] if r['source_ref']=='N3')['result_value']=='1'
        assert (await call('records',responsibility='E4'))['total']==1
        assert (await call('reports/02',actor='auditor',version_id=vid))=={'restricted':True}
        job=await call('exports',{'version_id':vid,'report':'02','cycle_id':'2027-04'},status=202)
        url='exports/'+job['id']+'/download'
        assert len(list(csv.reader(io.StringIO(await call(url)))))==62 and job['count']==61
        bypass=await api.get('http://test/api/dp/v1/exports/'+job['id']+'/download',headers={'X-Demo-Actor':'editor'})
        assert bypass.status_code==403
        assert (await api.get(other_api+url,headers={'X-Demo-Actor':'editor'})).status_code==404
        sql("UPDATE dp.sale_access SET download=false WHERE model='TEST-SUBMISSION' AND actor='editor'")
        await call(url,status=403)
        assert sql("SELECT count(*) FROM dp.audit WHERE action=%s AND result='403'",('DP-01-011.export.'+job['id'],)).fetchone()[0]==1
        print('PASS DP-01-011 AC29 AC31-33 AC35-37 IT04 only failed target, 50%, 1 task, masked report, 61 exported, revocation audited')
        assert len((await call('records'))['report']['impact'])==60
        assert by_ref['S01']['source_refs']==['S01','REF'] and len(by_ref['S01']['configs'])==3
        assert 'TOTAL' not in by_ref and 'REF' not in by_ref
        assert (await call('reports/02',version_id=vid,responsibility='OTHER'))['overlap_count'] is None
        print('PASS DP-01-011 IT03 IT04 merged unit, no read-only tasks, overlap evidence and escalation inbox')

        old=vid
        await call('submission-templates',version_id=old,actor='auditor',status=403)
        vid=(await call('save',dict(source_id='FLOWT2',lines=[dict(good,submitter='SALES-B')]),rev=2))['version_id']
        rev=1
        cid,q=await check(vid,rev)
        task=await submit()
        await call('tasks/claim',task,'reviewer2',rev)
        task['task_rev']=2
        await call('tasks/transfer',dict(task,recipient='reviewer',note='复核提报范围'),'reviewer2',rev)
        task['task_rev']=3
        rows=(await call('records',actor='reviewer',version_id=vid))['report']['rows']
        assert rows[0]['source_id']=='FLOWT2' and rows[0]['submitter']=='SALES-B'
        latest=(await decide('reviewer'))['event']
        await notify(latest,'DP-13-001',1,'acked')
        await notify(event,'DP-13-001',3,'acked')
        assert (await call('submission-templates',version_id=old,historical=True))['consumer_generation']==2
        assert (await call('reports/03',version_id=old,as_at=cut))['rate']==50
        assert (await call('reports/03',version_id=old))['rate']==100
        assert (await call('reports/02',version_id=vid))['rows'][0]['previous']=='1'
        print('PASS DP-01-011 AC14 AC30 exact previous value, delayed ack never regresses generation, historical rate 50 vs 100')

        assert (await call('submission-templates',version_id=old,historical=True))['rows']==dispatch['rows']
        assert (await call('submission-templates',version_id=vid))['rows'][0]['submitter']=='SALES-B'
        bulk=[good,node(1)]+[dict(good,source_ref=f'B{i}',k02=f'UNKNOWN-{i}') for i in range(9998)]
        bulk_id=(await save(bulk,rev=3))['version_id']
        started=perf_counter()
        batch=await call('checks',dict(version_id=bulk_id),status=202)
        accepted=perf_counter()-started
        assert process_sale()
        elapsed=perf_counter()-started
        assert accepted<2 and elapsed<300
        summary=await call('reports/01',version_id=bulk_id)
        assert summary['total']==10000 and summary['passed']==2
        sql("UPDATE dp.sale_source SET active=false WHERE id='FLOWT1'")
        await call('save',dict(source_id='FLOWT2',lines=[dict(good,submitter='SALES-B')],version_id=bulk_id),rev=1)
        _,recovered=await check(bulk_id,2)
        assert recovered['rows'][0]['source_id']=='FLOWT2' and recovered['rows'][0]['submitter']=='SALES-B'
        assert (await call('records',version_id=bulk_id,responsibility='E1',day='2027-04-01'))['total']==1
        assert (await call('records',version_id=bulk_id,day='2027-04-02'))['total']==0
        print('PASS DP-01-011 AC13 revoked input rebound to FLOWT2 with new revision and new evidence')
        async def page(i):
            start=perf_counter()
            r=await call('records',version_id=old,limit=50,offset=(i%2)*50,cycle_id='2027-04')
            assert r['total']==61 and len(r['report']['rows'])==(11 if i%2 else 50)
            return perf_counter()-start
        times=await asyncio.gather(*(page(i) for i in range(20)))
        assert sorted(times)[18]<1
        print(f'PASS DP-01-011 AC38 final smoke 20 concurrent filtered queries, pages 50+11, P95 {sorted(times)[18]:.4f}s')
        sql("UPDATE dp.grant_scope SET quantity=false WHERE model='TEST-SUBMISSION' AND actor='editor'")
        assert (await call('reports/02',actor='editor',version_id=old))=={'restricted':True}
        sql("UPDATE dp.grant_scope SET quantity=true WHERE model='TEST-SUBMISSION' AND actor='editor'")
        filters=dict(version_id=old,responsibility='E4',day='2027-04-01')
        assert (await call('records',**filters))['total']==1
        assert (await call('reports/02',**filters))['rows'][0]['source_ref']=='N3'
        sql("UPDATE dp.sale_access SET download=true WHERE model='TEST-SUBMISSION' AND actor='editor'")
        job=await call('exports',dict(filters,report='02'),status=202)
        output=list(csv.DictReader(io.StringIO(await call('exports/'+job['id']+'/download'))))
        assert len(output)==1 and output[0]['source_ref']=='N3' and output[0]['result_value']=='1'
        print('PASS DP-01-011 AC01 AC37 item and day consistent across records, report and CSV')
        assert (await call('records',version_id=old,cycle_id='OTHER'))['total']==0
        job=await call('exports',dict(version_id=old,check_id=check_id,report='02',overlap_only=True),status=202)
        output=list(csv.DictReader(io.StringIO(await call('exports/'+job['id']+'/download'))))
        assert len(output)==2 and all(x['code']=='E103' and x['reason'] for x in output)
        print('PASS DP-01-011 IT04 historical conflict export and role escalation')
        stats=await call('reports/02',version_id=old,limit=1,offset=50)
        assert len(stats['rows'])==1 and stats['task_count']==59 and stats['total']==61
        assert (await call('reports/02',version_id=old,level_id='CUSTOMER'))['task_count']==0
        assert (await call('reports/02',version_id=old,responsibility='E1'))['task_count']==1
        assert (await call('reports/02',version_id=old,check_id=check_id))['task_count'] is None
        print('PASS DP-01-011 AC32 IT03 total before paging 59, read-only 0, merged 1, overlap unverified')
        if evidence_dir:
            (Path(evidence_dir)/'requests.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in traces))
        print(f'PASS DP-01-011 10000 rows, accepted {accepted:.3f}s, checked {elapsed:.3f}s, 2 valid and 9998 invalid levels')


assert os.environ['DP_DATABASE']=='dp_test'
with psycopg.connect(host=os.environ['DP_SOCKET'],port=15432,dbname='dp_test',user='dp_migrate',autocommit=True) as db:
    asyncio.run(run(db))
