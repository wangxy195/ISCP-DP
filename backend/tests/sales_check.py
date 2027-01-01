"""DP-01-002 local ACs. Isolate the API fixtures from interactive MBG-DEMO."""
import asyncio,csv,io,json,os
from datetime import date,timedelta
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
    sql("""INSERT INTO dp.scope VALUES('T-DEMO','MBG','REGION');
        INSERT INTO dp.grant_scope SELECT actor,tenant,bu,'REGION',role,full_scope,quantity
            FROM dp.grant_scope WHERE model='MBG-DEMO';
        INSERT INTO dp.product_version(tenant,bu,model,version_code,snapshot_id,window_from,window_to,is_current)
            SELECT tenant,bu,'REGION',version_code,snapshot_id,window_from,window_to,true
            FROM dp.product_version WHERE model='MBG-DEMO' AND version_code='V08';
        INSERT INTO dp.product_path SELECT v.id,p.sku,p.family,p.model_code,p.mtm,p.valid_from,p.valid_to,
            p.in_scope,p.color,p.memory,p.storage FROM dp.product_path p JOIN dp.sale_source s ON s.product_id=p.version_id
            CROSS JOIN dp.product_version v WHERE s.id='WAVE-E1' AND v.model='REGION';
        INSERT INTO dp.sale_source SELECT 'R1','REGION',s.region,v.id,s.config,true,s.expires,s.available
            FROM dp.sale_source s CROSS JOIN dp.product_version v WHERE v.model='REGION' AND s.id='WAVE-E1';
        INSERT INTO dp.sale_access SELECT 'REGION',region,actor,metrics,download FROM dp.sale_access WHERE model='MBG-DEMO' AND region='CN-E'""")
    assets=next(Path('../docs/prd').glob('**/DP-01-002_*/assets/v02'))
    def fixture(name):
        with (assets/name).open(encoding='utf-8-sig') as f:
            return list(csv.DictReader(f))
    evidence_dir=os.getenv('DP_SALES_EVIDENCE')
    traces=[]
    good=fixture('valid.csv')[0]
    bad=fixture('error.csv')
    expected=json.loads((assets/'expected.json').read_text())
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test/api/dp/v1/features/dp01002/') as api:
        async def call(path,body=None,actor='editor',rev=1,status=200,key=None,**params):
            r=await api.request('GET' if body is None else 'POST',path,json=body,
                headers={'X-Demo-Actor':actor,'If-Match':str(rev),'Idempotency-Key':key or str(uuid4())},
                params={'scope_id':'REGION','region':'CN-E',**params})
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
            return await call('preview',dict(scope_id='REGION',source_id='R1',line={**good,**values}),status=status)

        await call('records',scope_id='MBG-DEMO',region='CN-S',actor='reviewer',status=404)
        south=await call('preview',dict(scope_id='MBG-DEMO',region='CN-S',source_id='WAVE-S1',
            line=dict(good,x01='CN-S',x02='2027-04-15',dc='DC-SG')))
        assert south['result_value']=='未上市'
        r=await preview()
        assert r['sale_eligible'] and r['result_value']==expected['value'] and r['rule']==expected['rule']
        assert (r['country'],r['region'],r['sku'],r['day'])==('CN','CN-E','K01','2027-04-11')
        assert r['path']['family']=='FB' and r['raw']['source_ref']=='S01'
        assert r['path']==(await preview())['path']
        for dc in ('DC-SG','DC-CN'):
            assert (await preview(dc=dc,x03='2027-04-09'))['result_value']=='未上市'
            assert (await preview(dc=dc,x03='2027-04-10'))['sale_eligible']
            assert (await preview(dc=dc,x03='2027-06-20'))['sale_eligible']
            assert (await preview(dc=dc,x03='2027-06-21'))['result_value']=='已末销'
        assert (await preview(channel='RETAIL',x03='2027-04-01'))['permit']['allow']
        assert (await preview(channel='RETAIL',x03='2027-03-31'))['permit']['allow'] is False
        assert (await preview(channel='RETAIL',x03='2027-05-01'))['result_value']=='渠道禁售'
        assert (await preview(channel='RETAIL',x03='2027-06-01'))['sale_eligible']
        assert (await preview(422,k03=''))['detail']['code']=='E102'
        assert (await preview(422,k03='K99'))['detail']['code']=='E104'
        assert (await preview(422,x03='2027-02-30'))['detail']['code']=='E109'
        print('PASS DP-01-002 AC01-07 AC11 IT01 IT03 S01, launch/last sale inclusive, DC independent, exact denial and adjacent permits')

        async def save(lines,v=None,rev=1,**kw):
            return await call('save',dict(source_id='R1',lines=lines,version_id=v),rev=rev,**kw)
        initial=await save(bad,key='initial')
        assert await save(bad,key='initial')==initial
        assert (await save([good],key='initial',status=409))['detail']['code']=='E108'
        vid=initial['version_id']
        async def check(vid,rev,fail=False):
            job=await call('checks',dict(version_id=vid),rev=rev,status=202)
            url='checks/'+job['report_id']
            assert (await call(url))['state']=='CHECKING'
            if fail:
                with patch('app.modules.sales.evaluate',side_effect=RuntimeError('forced')):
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
        await save([],vid)
        _,q=await check(vid,2)
        assert (await call('reports/01',version_id=vid))['rate'] is None
        await save([good,dict(good,x03='2027-04-09')],vid,2)
        _,q=await check(vid,3)
        assert q['errors']==2 and all(x['code']=='E103' and x['conflict']==[2,3] for x in q['rows'])
        await save([good,good],vid,3)
        prior,q=await check(vid,4,True)
        assert q['duplicates']==1 and q['checked']==1 and q['rows'][0]['sale_eligible']
        assert (await call('reports/01',version_id=vid,check_id=cid))['rate']==50
        print('PASS DP-01-002 AC08-10 AC26-27 AC31 AC34 AC39 error.csv line 3, 50%, conflict, no sample, replay after interruption')

        rev=4
        start=perf_counter()
        for i in range(100):
            results=await asyncio.gather(*(save([dict(good,source_ref=f"S{i}-{j}")],vid,rev,status=None) for j in (1,2)))
            assert sorted(r.status_code for r in results)==[200,409]
            assert next(r for r in results if r.status_code==409).json()['detail']['code']=='E107'
            rev+=1
        print('PASS DP-01-002 AC17 100 two-writer races, one winner per revision, seconds',round(perf_counter()-start,3))
        lines=[dict(good,source_ref=f'S{i+1:02}',x03=(date(2027,4,11)+timedelta(days=i)).isoformat()) for i in range(60)]
        lines.append(dict(good,source_ref='EARLY',x03='2027-04-09'))
        await save(lines,vid,rev)
        rev+=1
        cid,q=await check(vid,rev)
        assert (await call('submit',dict(version_id=vid,report_id=prior),rev=rev,status=409))['detail']['code']=='E107'
        assert (await call('records',region='CN-W',status=404))=={'detail':'Not Found'}
        await call('records',scope_id='MBG-DEMO',version_id=vid,status=404)
        assert (await call('records/S01',version_id=vid))['sale_eligible']
        sql("UPDATE dp.sale_access SET metrics=false WHERE model='REGION' AND actor='editor'")
        assert 'report' not in await call('records')
        await call('records/S01',version_id=vid,status=403)
        sql("UPDATE dp.sale_access SET metrics=true WHERE model='REGION' AND actor='editor'")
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
        sql("UPDATE dp.sale_access SET metrics=false WHERE model='REGION' AND actor=%s",(owner,))
        transfer=await call('tasks/transfer',dict(task,recipient=other,note='岗位失效'),other,rev)
        assert transfer['task']['due']==winner['due'] and transfer['task']['owner']==other
        sql("UPDATE dp.sale_access SET metrics=true WHERE model='REGION' AND actor=%s",(owner,))
        sql("""UPDATE dp.sale_version SET doc=jsonb_set(jsonb_set(doc,'{task,due}',to_jsonb(now()-interval '1 hour')),
            '{task,remind}',to_jsonb(now()-interval '3 hours')) WHERE id=%s""",(vid,))
        sale_reminders()
        sale_reminders()
        assert sql("SELECT count(*) FROM dp.sale_notice WHERE task=%s AND kind='late'",(task['task_id'],)).fetchone()[0]==1
        task['task_rev']=3
        await decide(other,decision='return')
        assert (await decide(other,409))['detail']['code']=='E106'
        print('PASS DP-01-002 AC15-16 AC19 AC21-25 denied scope, stale check, narrowed grant, independent review, transfer and one escalation')
        await save(lines,vid,rev)
        rev+=1
        cid,q=await check(vid,rev)
        task=await submit()
        await call('tasks/claim',task,'reviewer',rev)
        task['task_rev']=2
        sql("UPDATE dp.sale_source SET active=false WHERE id='R1'")
        assert (await decide('reviewer',409))['detail']['code']=='E105'
        sql("UPDATE dp.sale_source SET active=true WHERE id='R1'")
        with patch('app.modules.sales.publish',side_effect=RuntimeError('forced')):
            await decide('reviewer',503)
        assert (await call('records'))['state']=='REVIEW'
        assert not sql("SELECT count(*) FROM dp.sale_event").fetchone()[0]
        confirmed=await decide('reviewer',key='confirm')
        assert await decide('reviewer',key='confirm')==confirmed
        event=confirmed['event']
        await save([good],vid,rev,status=409)
        assert (await call('records/S01',version_id=vid))['raw']['source_ref']=='S01'
        matrix=await call('matrix',version_id=vid)
        assert len(matrix['rows'])==60 and matrix['reference']['consumer']=='DP-15-001'
        assert matrix['reference']['version_id']==vid and matrix['reference']['report_id']==cid
        sql("UPDATE dp.sale_source SET active=false WHERE id='R1'")
        await call('matrix',version_id=vid,status=409)
        assert (await call('matrix',version_id=vid,historical=True))['rows']==matrix['rows']
        assert not (await call('records'))['valid']
        sql("UPDATE dp.sale_source SET active=true WHERE id='R1'")
        print('PASS DP-01-002 AC12-14 AC20 AC28 AC40 IT02 immutable matrix, revoked source blocked, rollback and Box reference')

        async def notify(ev,target,seq,outcome=None):
            body=dict(version_id=ev['version_id'],event_id=ev['event_id'],target=target,outcome=outcome)
            return await call('demo/receipt' if outcome else 'retry',body,'publisher',seq)
        await notify(event,'TASK-CACHE',1,'acked')
        await notify(event,'DP-15-001',1,'failed')
        cut=sql("SELECT clock_timestamp()").fetchone()[0].isoformat()
        retry=await notify(event,'DP-15-001',2)
        assert retry['event_id']==event['event_id']
        assert (await call('reports/03',version_id=vid))['rate']==50
        rpt=await call('reports/02',version_id=vid)
        assert rpt['banned']==1 and rpt['rows'][1]['result_value']=='通过'
        assert rpt['rows'][0]['source_ref']=='EARLY' and rpt['rows'][0]['rule']=='R04'
        assert (await call('reports/02',actor='auditor',version_id=vid))=={'restricted':True}
        job=await call('exports',{'version_id':vid,'report':'02','sku':'K01'},status=202)
        url='exports/'+job['id']+'/download'
        assert len(list(csv.reader(io.StringIO(await call(url)))))==62 and job['count']==61
        bypass=await api.get('http://test/api/dp/v1/exports/'+job['id']+'/download',headers={'X-Demo-Actor':'editor'})
        assert bypass.status_code==403
        sql("UPDATE dp.sale_access SET download=false WHERE model='REGION' AND actor='editor'")
        await call(url,status=403)
        assert sql("SELECT count(*) FROM dp.audit WHERE action=%s AND result='403'",('DP-01-002.export.'+job['id'],)).fetchone()[0]==1
        print('PASS DP-01-002 AC29 AC31-33 AC35-37 IT04 only failed target, 50%, banned 1, masked report, 61 exported, revocation audited')
        old=vid
        vid=(await save([good],rev=2))['version_id']
        rev=1
        cid,q=await check(vid,rev)
        task=await submit()
        await call('tasks/claim',task,'reviewer',rev)
        task['task_rev']=2
        latest=(await decide('reviewer'))['event']
        await notify(latest,'DP-15-001',1,'acked')
        await notify(event,'DP-15-001',3,'acked')
        assert (await call('matrix',version_id=old,historical=True))['consumer_generation']==2
        assert (await call('reports/03',version_id=old,as_at=cut))['rate']==50
        assert (await call('reports/03',version_id=old))['rate']==100
        assert (await call('reports/02',version_id=vid))['rows'][0]['previous']=='通过'
        print('PASS DP-01-002 AC14 AC30 exact previous value, delayed ack never regresses generation, historical rate 50 vs 100')

        # 10,000 distinct source keys, two products and intentionally missing product evidence.
        bulk=[dict(good,source_ref=f'B{i}',k03=f'TEST-{i}' if i>=2 else f'K0{i+1}') for i in range(10000)]
        bulk_id=(await save(bulk,rev=3))['version_id']
        started=perf_counter()
        batch=await call('checks',dict(version_id=bulk_id),status=202)
        accepted=perf_counter()-started
        assert process_sale()
        elapsed=perf_counter()-started
        assert accepted<2 and elapsed<300
        summary=await call('reports/01',version_id=bulk_id)
        assert summary['total']==10000 and summary['passed']==2
        sql("UPDATE dp.sale_source SET active=false WHERE id='R1'")
        sql("""INSERT INTO dp.sale_source SELECT 'R2',model,region,product_id,config,true,expires,available
            FROM dp.sale_source WHERE id='R1'""")
        await call('save',dict(source_id='R2',lines=[good],version_id=bulk_id),rev=1)
        _,recovered=await check(bulk_id,2)
        assert recovered['rows'][0]['source_id']=='R2' and recovered['rows'][0]['sale_eligible']
        assert (await call('records',version_id=bulk_id,sku='K01',day='2027-04-11'))['total']==1
        assert (await call('records',version_id=bulk_id,day='2027-04-12'))['total']==0
        print('PASS DP-01-002 AC13 revoked input rebound to R2 with new revision and new evidence')
        async def page(i):
            start=perf_counter()
            r=await call('records',version_id=old,limit=50,offset=(i%2)*50,sku='K01')
            assert r['total']==61 and len(r['report']['rows'])==(11 if i%2 else 50)
            return perf_counter()-start
        times=await asyncio.gather(*(page(i) for i in range(20)))
        assert sorted(times)[18]<1
        print(f'PASS DP-01-002 AC38 final smoke 20 concurrent filtered queries, pages 50+11, P95 {sorted(times)[18]:.4f}s')
        if evidence_dir:
            (Path(evidence_dir)/'requests.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in traces))
        print(f'PASS DP-01-002 10000 rows, accepted {accepted:.3f}s, checked {elapsed:.3f}s, 2 valid and 9998 missing paths')


assert os.environ['DP_DATABASE']=='dp_test'
with psycopg.connect(host=os.environ['DP_SOCKET'],port=15432,dbname='dp_test',user='dp_migrate',autocommit=True) as db:
    asyncio.run(run(db))
