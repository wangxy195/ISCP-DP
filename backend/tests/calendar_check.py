"""DP-01-012 local ACs. Isolate the API fixtures from interactive MBG-DEMO."""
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
    sql("""INSERT INTO dp.scope VALUES('T-DEMO','MBG','TEST-CALENDAR');
        INSERT INTO dp.grant_scope SELECT actor,tenant,bu,'TEST-CALENDAR',role,full_scope,quantity
            FROM dp.grant_scope WHERE model='MBG-DEMO';
        INSERT INTO dp.product_version(tenant,bu,model,version_code,snapshot_id,window_from,window_to,is_current)
            SELECT tenant,bu,'TEST-CALENDAR',version_code,snapshot_id,window_from,window_to,true
            FROM dp.product_version WHERE model='MBG-DEMO' AND version_code='V08';
        INSERT INTO dp.sale_source SELECT 'CALW','TEST-CALENDAR',s.region,v.id,s.config,true,s.expires,s.available
            FROM dp.sale_source s CROSS JOIN dp.product_version v WHERE v.model='TEST-CALENDAR' AND s.id='WAVE-E1';
        INSERT INTO dp.sale_source SELECT 'CAL'||right(s.id,1),'TEST-CALENDAR',s.region,v.id,jsonb_set(s.config,'{upstream}','"CALW"'),true,s.expires,s.available
            FROM dp.sale_source s CROSS JOIN dp.product_version v WHERE v.model='TEST-CALENDAR' AND s.id IN ('ROL-01','ROL-02','ROL-GAP');
        INSERT INTO dp.sale_access SELECT 'TEST-CALENDAR',region,actor,metrics,download,customer_ids FROM dp.sale_access
            WHERE model='MBG-DEMO' AND region='calendar:CN-E'""")
    assets=next(Path('../docs/prd').glob('**/DP-01-012_*/assets/v02'))
    def fixture(name):
        with (assets/name).open(encoding='utf-8-sig') as f:
            return list(csv.DictReader(f))
    evidence_dir=os.getenv('DP_CALENDAR_EVIDENCE')
    traces=[]
    good=fixture('valid.csv')[0]
    bad=fixture('error.csv')
    expected=json.loads((assets/'expected.json').read_text())
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test/api/dp/v1/features/dp01012/') as api:
        async def call(path,body=None,actor='editor',rev=1,status=200,key=None,**params):
            r=await api.request('GET' if body is None else 'POST',path,json=body,
                headers={'X-Demo-Actor':actor,'If-Match':str(rev),'Idempotency-Key':key or str(uuid4())},
                params={'scope_id':'TEST-CALENDAR','region':'CN-E',**params})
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

        async def preview(status=200,source="CAL1",**values):
            return await call('preview',dict(scope_id='TEST-CALENDAR',source_id=source,line={**good,**values}),status=status)

        await call('records',scope_id='MBG-DEMO',region='CN-S',actor='reviewer',status=404)
        assert await call('regions')==['CN-E']
        await call('records',region='calendar:CN-E',status=404)
        other_api='http://test/api/dp/v1/features/dp01002/'
        assert (await api.get(other_api+'records?scope_id=TEST-CALENDAR&region=calendar:CN-E',
                headers={'X-Demo-Actor':'editor'})).status_code==404
        r=await preview()
        assert r['result_value']==expected['value'] and r['rule']==expected['rule']
        assert r['fiscal_slice']==(await preview())['fiscal_slice']
        assert len(r['days'])==7 and {d['mfg_week'] for d in r['days']}=={'2027-W13'}
        assert [d['month'] for d in r['days']]==['2027-03']*3+['2027-04']*4
        assert r['days'][3]['quarter']=='2027-Q2' and r['days'][5]['work']
        assert (await preview(x03='0.025'))['result_value']=='0.01及0.015'
        manual=(await preview(422,location='DC-SG',x01='0',x02='0'))['detail']['evidence']
        assert manual['manual'] and manual['rule']=='R04' and not manual['fiscal_slice']
        revised=await preview(source='CAL2',x01='3',x02='2')
        assert revised['result_value']=='30及20' and revised['days'][3]['month']=='2027-03'
        assert (await preview(409,k02='2028-W18',k03='2028-05',business_date='2028-05-01'))['detail']['code']=='E105'
        for args,code in [(dict(k01=''),'E102'),(dict(k01='OTHER'),'E101'),(dict(location='OTHER'),'E101'),
                          (dict(x01='3'),'E109'),(dict(x03='-1'),'E109'),(dict(k02='BAD'),'E109'),
                          (dict(business_date='2027-04-05'),'E109'),(dict(k03='2027-04'),'E104')]:
            assert (await preview(403 if code=='E101' else 422,**args))['detail']['code']==code
        print('PASS DP-01-012 AC01-07 AC11 IT01 IT03 2:3, 20+30, zero workdays, site, closed period and fiscal revision')

        async def save(lines,v=None,rev=1,**kw):
            return await call('save',dict(source_id='CAL1',lines=lines,version_id=v),rev=rev,**kw)
        initial=await save(bad,key='initial')
        assert await save(bad,key='initial')==initial
        assert (await save([good],key='initial',status=409))['detail']['code']=='E108'
        vid=initial['version_id']
        async def check(vid,rev,fail=False):
            job=await call('checks',dict(version_id=vid),rev=rev,status=202)
            url='checks/'+job['report_id']
            assert (await call(url))['state']=='CHECKING'
            if fail:
                with patch('app.modules.calendar_map.evaluate',side_effect=RuntimeError('forced')):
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
        assert (await call('reports/02',version_id=vid))['unassigned_days'] is None
        await save([],vid)
        _,q=await check(vid,2)
        assert (await call('reports/01',version_id=vid))['rate'] is None
        await save([good,dict(good,x03='60')],vid,2)
        _,q=await check(vid,3)
        assert q['errors']==2 and all(x['code']=='E103' and x['conflict']==[2,3] for x in q['rows'])
        await save([good,good],vid,3)
        prior,q=await check(vid,4,True)
        assert q['duplicates']==1 and q['checked']==1 and q['rows'][0]['result_value']=='20及30'
        assert (await call('reports/01',version_id=vid,check_id=cid))['rate']==50
        print('PASS DP-01-012 AC08-10 AC26-27 AC31 AC34 AC39 error.csv line 3, 50%, conflict, no sample, replay after interruption')

        rev=4
        start=perf_counter()
        for i in range(100):
            results=await asyncio.gather(*(save([dict(good,source_ref=f"S{i}-{j}")],vid,rev,status=None) for j in (1,2)))
            assert sorted(r.status_code for r in results)==[200,409]
            assert next(r for r in results if r.status_code==409).json()['detail']['code']=='E107'
            rev+=1
        print('PASS DP-01-012 AC17 100 two-writer races, one winner per revision, seconds',round(perf_counter()-start,3))
        from datetime import date,timedelta
        def week(i,location='DC-CN'):
            start=date(2027,3,29)+timedelta(weeks=i)
            n=sum((start+timedelta(days=j)).month==start.month for j in range(5))
            return dict(good,source_ref=f'{location}-{i}',business_date=start.isoformat(),location=location,
                        k02=start.strftime('%G-W%V'),k03=start.strftime('%Y-%m'),x01=str(n),x02=str(5-n))
        gap_version=vid
        await call('save',dict(source_id='CALP',lines=[good,week(1)],version_id=vid),rev=rev)
        rev+=1
        check_id,q=await check(vid,rev)
        assert q['passed']==1 and q['errors']==1
        exceptions=await call('reports/02',version_id=vid,unassigned_only=True)
        assert exceptions['unassigned_days']==1 and exceptions['total']==1
        issue=exceptions['rows'][0]
        assert issue['snapshot']=='CALW' and issue['reason'] and issue['unassigned']==['2027-04-01']
        assert (await call('reports/02',version_id=vid,day='2027-04-02'))['unassigned_days'] is None
        await call('submit',dict(version_id=vid,report_id=check_id),rev=rev,status=409)
        print('PASS DP-01-012 IT04 missing day, cause, authorized week and region snapshot')
        lines=[good]+[week(i) for i in range(1,55)]+[week(i,'DC-SG') for i in range(1,7)]
        await save(lines,vid,rev)
        rev+=1
        cid,q=await check(vid,rev)
        assert (await call('submit',dict(version_id=vid,report_id=prior),rev=rev,status=409))['detail']['code']=='E107'
        assert (await call('records',region='CN-W',status=404))=={'detail':'Not Found'}
        await call('records',scope_id='MBG-DEMO',version_id=vid,status=404)
        assert (await call('records/S01',version_id=vid))['result_value']=='20及30'
        sql("UPDATE dp.sale_access SET metrics=false WHERE model='TEST-CALENDAR' AND actor='editor'")
        assert 'report' not in await call('records')
        await call('records/S01',version_id=vid,status=403)
        sql("UPDATE dp.sale_access SET metrics=true WHERE model='TEST-CALENDAR' AND actor='editor'")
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
        sql("UPDATE dp.sale_access SET metrics=false WHERE model='TEST-CALENDAR' AND actor=%s",(owner,))
        transfer=await call('tasks/transfer',dict(task,recipient=other,note='岗位失效'),other,rev)
        assert transfer['task']['due']==winner['due'] and transfer['task']['owner']==other
        sql("UPDATE dp.sale_access SET metrics=true WHERE model='TEST-CALENDAR' AND actor=%s",(owner,))
        sql("""UPDATE dp.sale_version SET doc=jsonb_set(jsonb_set(doc,'{task,due}',to_jsonb(now()-interval '1 hour')),
            '{task,remind}',to_jsonb(now()-interval '3 hours')) WHERE id=%s""",(vid,))
        sale_reminders()
        sale_reminders()
        assert sql("SELECT count(*) FROM dp.sale_notice WHERE task=%s AND kind='late'",(task['task_id'],)).fetchone()[0]==1
        task['task_rev']=3
        await decide(other,decision='return')
        assert (await decide(other,409))['detail']['code']=='E106'
        print('PASS DP-01-012 AC15-16 AC19 AC21-25 denied scope, stale check, narrowed grant, independent review, transfer and one escalation')
        await save(lines,vid,rev)
        rev+=1
        cid,q=await check(vid,rev)
        task=await submit()
        await call('tasks/claim',task,'reviewer',rev)
        task['task_rev']=2
        sql("UPDATE dp.sale_source SET active=false WHERE id='CAL1'")
        assert (await decide('reviewer',409))['detail']['code']=='E105'
        sql("UPDATE dp.sale_source SET active=true WHERE id='CAL1'")
        with patch('app.modules.sales.publish',side_effect=RuntimeError('forced')):
            await decide('reviewer',503)
        assert (await call('records'))['state']=='REVIEW'
        assert not sql("SELECT count(*) FROM dp.sale_event WHERE model='TEST-CALENDAR'").fetchone()[0]
        confirmed=await decide('reviewer',key='confirm')
        assert await decide('reviewer',key='confirm')==confirmed
        event=confirmed['event']
        await save([good],vid,rev,status=409)
        assert (await call('records/S01',version_id=vid))['raw']['source_ref']=='S01'
        calendar=await call('calendar',version_id=vid)
        spec=json.loads(Path('../contracts/events/dp01012.confirmed.v1.json').read_text())
        assert event['type']==spec['event_type'] and event['region']=='CN-E' and set(event)==set(spec['payload'])
        assert all(set(row)==set(spec['calendar']['fields']) for row in calendar['rows'])
        assert len(calendar['rows'])==61 and calendar['reference']['consumer']=='DP-05-002'
        by_ref={r['source_ref']:r for r in calendar['rows']}
        assert by_ref['S01']['result_value']=='20及30'
        assert all(len(x['days'])==7 and sum(int(a['quantity']) for a in x['fiscal_slice'])==50 for x in calendar['rows'])
        assert (await call('records',fiscal_month='2027-04',mfg_week='2027-W13'))['total']==1
        assert calendar['reference']['version_id']==vid and calendar['reference']['report_id']==cid
        sql("UPDATE dp.sale_source SET active=false WHERE id='CAL1'")
        await call('calendar',version_id=vid,status=409)
        sql("UPDATE dp.sale_source SET active=true WHERE id='CAL1'")
        sql("UPDATE dp.sale_source SET active=false WHERE id='CALW'")
        await call('calendar',version_id=vid,status=409)
        await save([good],rev=2,status=409)
        assert (await call('calendar',version_id=vid,historical=True))['rows']==calendar['rows']
        assert not (await call('records'))['valid']
        sql("UPDATE dp.sale_source SET active=true WHERE id='CAL1'")
        sql("UPDATE dp.sale_source SET active=true WHERE id='CALW'")
        print('PASS DP-01-012 AC12-14 AC20 AC28 AC40 IT02 immutable calendar, revoked source blocked, rollback and DP-05-002 reference')

        async def notify(ev,target,seq,outcome=None):
            body=dict(version_id=ev['version_id'],event_id=ev['event_id'],target=target,outcome=outcome)
            return await call('demo/receipt' if outcome else 'retry',body,'publisher',seq)
        await notify(event,'TASK-CACHE',1,'acked')
        await notify(event,'DP-05-002',1,'failed')
        cut=sql("SELECT clock_timestamp()").fetchone()[0].isoformat()
        retry=await notify(event,'DP-05-002',2)
        assert retry['event_id']==event['event_id']
        delivery=await call('reports/03',version_id=vid)
        assert delivery['rate']==50 and all(row['task_id']==task['task_id'] for row in delivery['rows'])
        assert sum(bool(row['completed_at']) for row in delivery['rows'])==1
        rpt=await call('reports/02',version_id=vid)
        assert rpt['unassigned_days']==0 and rpt['rows'][0]['result_value']=='20及30'
        assert (await call('records',mfg_week='2027-W13'))['total']==1
        assert (await call('reports/02',actor='auditor',version_id=vid))=={'restricted':True}
        job=await call('exports',{'version_id':vid,'report':'02','bu':'MBG'},status=202)
        url='exports/'+job['id']+'/download'
        assert len(list(csv.reader(io.StringIO(await call(url)))))==62 and job['count']==61
        bypass=await api.get('http://test/api/dp/v1/exports/'+job['id']+'/download',headers={'X-Demo-Actor':'editor'})
        assert bypass.status_code==403
        assert (await api.get(other_api+url,headers={'X-Demo-Actor':'editor'})).status_code==404
        sql("UPDATE dp.sale_access SET download=false WHERE model='TEST-CALENDAR' AND actor='editor'")
        await call(url,status=403)
        assert sql("SELECT count(*) FROM dp.audit WHERE action=%s AND result='403'",('DP-01-012.export.'+job['id'],)).fetchone()[0]==1
        print('PASS DP-01-012 AC29 AC31-33 AC35-37 IT04 only failed target, 50%, 20+30, masked report, 61 exported, revocation audited')
        old=vid
        await call('calendar',version_id=old,actor='auditor',status=403)
        vid=(await call('save',dict(source_id='CAL2',lines=[dict(good,x01='3',x02='2')]),rev=2))['version_id']
        rev=1
        cid,q=await check(vid,rev)
        task=await submit()
        await call('tasks/claim',task,'reviewer',rev)
        task['task_rev']=2
        rows=(await call('records',actor='reviewer',version_id=vid))['report']['rows']
        assert rows[0]['source_id']=='CAL2' and rows[0]['result_value']=='30及20'
        latest=(await decide('reviewer'))['event']
        await notify(latest,'DP-05-002',1,'acked')
        await notify(event,'DP-05-002',3,'acked')
        assert (await call('calendar',version_id=old,historical=True))['consumer_generation']==2
        assert (await call('reports/03',version_id=old,as_at=cut))['rate']==50
        assert (await call('reports/03',version_id=old))['rate']==100
        assert (await call('reports/02',version_id=vid))['rows'][0]['previous']=='20及30'
        print('PASS DP-01-012 AC14 AC30 exact previous value, delayed ack never regresses generation, historical rate 50 vs 100')

        assert (await call('calendar',version_id=old,historical=True))['rows']==calendar['rows']
        assert (await call('calendar',version_id=vid))['rows'][0]['result_value']=='30及20'
        print('PASS DP-01-012 IT03 revised fiscal calendar preserves original seven-day mapping')
        bulk=[good,week(1)]+[dict(good,source_ref=f'B{i}',k02=f'UNKNOWN-{i}') for i in range(9998)]
        bulk_id=(await save(bulk,rev=3))['version_id']
        started=perf_counter()
        batch=await call('checks',dict(version_id=bulk_id),status=202)
        accepted=perf_counter()-started
        assert process_sale()
        elapsed=perf_counter()-started
        assert accepted<2 and elapsed<300
        summary=await call('reports/01',version_id=bulk_id)
        assert summary['total']==10000 and summary['passed']==2
        sql("UPDATE dp.sale_source SET active=false WHERE id='CAL1'")
        await call('save',dict(source_id='CAL2',lines=[dict(good,x01='3',x02='2')],version_id=bulk_id),rev=1)
        _,recovered=await check(bulk_id,2)
        assert recovered['rows'][0]['source_id']=='CAL2' and recovered['rows'][0]['result_value']=='30及20'
        assert (await call('records',version_id=bulk_id,mfg_week='2027-W13',day='2027-04-01'))['total']==1
        assert (await call('records',version_id=bulk_id,day='2027-04-02'))['total']==0
        print('PASS DP-01-012 AC13 revoked input rebound to CAL2 with new revision and new evidence')
        async def page(i):
            start=perf_counter()
            r=await call('records',version_id=old,limit=50,offset=(i%2)*50,bu='MBG')
            assert r['total']==61 and len(r['report']['rows'])==(11 if i%2 else 50)
            return perf_counter()-start
        times=await asyncio.gather(*(page(i) for i in range(20)))
        assert sorted(times)[18]<1
        print(f'PASS DP-01-012 AC38 final smoke 20 concurrent filtered queries, pages 50+11, P95 {sorted(times)[18]:.4f}s')
        sql("UPDATE dp.grant_scope SET quantity=false WHERE model='TEST-CALENDAR' AND actor='editor'")
        assert (await call('reports/02',actor='editor',version_id=old))=={'restricted':True}
        sql("UPDATE dp.grant_scope SET quantity=true WHERE model='TEST-CALENDAR' AND actor='editor'")
        filters=dict(version_id=old,mfg_week='2027-W13',day='2027-04-01')
        assert (await call('records',**filters))['total']==1
        assert (await call('reports/02',**filters))['rows'][0]['source_ref']=='S01'
        sql("UPDATE dp.sale_access SET download=true WHERE model='TEST-CALENDAR' AND actor='editor'")
        job=await call('exports',dict(filters,report='02'),status=202)
        output=list(csv.DictReader(io.StringIO(await call('exports/'+job['id']+'/download'))))
        assert len(output)==1 and output[0]['source_ref']=='S01' and output[0]['result_value']=='20及30'
        print('PASS DP-01-012 AC01 AC37 week and day consistent across records, report and CSV')
        gap=dict(version_id=gap_version,check_id=check_id,unassigned_only=True,mfg_week='2027-W13')
        export=await call('exports',dict(gap,report='02'),status=202)
        issues=list(csv.DictReader(io.StringIO(await call('exports/'+export['id']+'/download'))))
        assert len(issues)==1 and '2027-04-01' in issues[0]['unassigned'] and issues[0]['code']=='E104'
        assert issues[0]['source_id']=='CALP' and issues[0]['reason']==issue['reason']
        assert (await call('records',version_id=old,bu='OTHER'))['total']==0
        assert (await call('reports/02',version_id=old,location='DC-SG'))['total']==6
        print('PASS DP-01-012 IT04 historical gap export, BU and location filters')
        idle=dict(good,location='DC-SG',x01='0',x02='0')
        await call('save',dict(source_id='CAL2',lines=[idle],version_id=bulk_id),rev=2)
        assert (await call('records',version_id=bulk_id,fiscal_month='2027-04'))['total']==1
        job_id,held=await check(bulk_id,3)
        assert held['errors']==1 and held['rows'][0]['manual'] and held['rows'][0]['result_value']=='未核实'
        await call('submit',dict(version_id=bulk_id,report_id=job_id),rev=3,status=409)
        print('PASS DP-01-012 AC04 secondary month draft lookup and manual submission block')
        if evidence_dir:
            (Path(evidence_dir)/'requests.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in traces))
        print(f'PASS DP-01-012 10000 rows, accepted {accepted:.3f}s, checked {elapsed:.3f}s, 2 valid and 9998 unknown weeks')


assert os.environ['DP_DATABASE']=='dp_test'
with psycopg.connect(host=os.environ['DP_SOCKET'],port=15432,dbname='dp_test',user='dp_migrate',autocommit=True) as db:
    asyncio.run(run(db))
