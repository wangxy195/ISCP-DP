"""DP-01-001 P04. Isolated model, real PostgreSQL, two reviewers and forced rollback."""
import asyncio,os
from pathlib import Path
from app.modules.imports import process_one,digest
from uuid import uuid4
from unittest.mock import patch
from datetime import datetime
import httpx,psycopg
from app.main import app
from app.modules.approval import SH,deadline,reminders

async def run():
    assert os.environ['DP_DATABASE']=='dp_test'
    assert deadline(datetime(2027,1,8,16,tzinfo=SH),8)==datetime(2027,1,11,16,tzinfo=SH)
    with psycopg.connect(host=os.environ['DP_SOCKET'],port=15432,dbname='dp_test',user='dp_migrate',autocommit=True) as admin:
        assert admin.execute('show cluster_name').fetchone()[0]=='iscp_dp_local'
        sql=admin.execute
        sql("""INSERT INTO dp.scope VALUES('T-DEMO','MBG','P04');
            INSERT INTO dp.grant_scope SELECT actor,tenant,bu,'P04',role FROM dp.grant_scope WHERE model='MBG-DEMO';
            UPDATE dp.grant_scope SET quantity=true WHERE actor='editor' AND model='P04';
            INSERT INTO dp.mapping_policy(model,calendar,facts) SELECT 'P04',calendar,facts FROM dp.mapping_policy WHERE model='MBG-DEMO';
            INSERT INTO dp.product_version(tenant,bu,model,version_code,snapshot_id,window_from,window_to,is_current)
             SELECT tenant,bu,'P04',version_code,snapshot_id,window_from,window_to,true FROM dp.product_version WHERE model='MBG-DEMO' AND version_code='V07';
            INSERT INTO dp.product_path SELECT v.id,p.sku,p.family,p.model_code,p.mtm,p.valid_from,p.valid_to,p.in_scope,p.color,p.memory,p.storage
             FROM dp.product_version v CROSS JOIN dp.product_path p JOIN dp.product_version src ON src.id=p.version_id
             WHERE v.model='P04' AND src.model='MBG-DEMO' AND src.version_code='V07'""")
        def seed(code):
            did=sql("""INSERT INTO dp.mapping_draft(base_id,code,source_ref,rev,catalog)
                SELECT v.id,%s,'M48',11,d.catalog FROM dp.product_version v CROSS JOIN dp.mapping_draft d
                WHERE v.model='P04' AND v.is_current AND d.code='V09' RETURNING id""",(code,)).fetchone()[0]
            sql("""INSERT INTO dp.mapping_revision(draft_id,rev,paths,substitutions,actor,action,request_id,idem,payload)
                SELECT %s,11,paths,substitutions,'editor','copy',gen_random_uuid(),'copy','{}'
                FROM dp.mapping_revision r JOIN dp.mapping_draft d ON d.id=r.draft_id
                WHERE d.code='V09' AND r.rev=11""",(did,))
            return did
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test/api/dp/v1/') as c:
            async def view(user='editor'):
                r=await c.get('mapping-review?scope_id=P04',headers={'X-Demo-Actor':user})
                assert r.status_code==200,r.text
                return r.json()
            async def cmd(v,op,user='editor',expect=200,key=None,**extra):
                d=v['draft'];t=v['task'] or {};report=v['report'] or {}
                body=dict(content_hash=report.get('content_hash',''),report_id=report.get('id'),task_id=t.get('id'),
                    task_rev=t.get('task_rev',0),round_no=t.get('round_no',0),note='已核对',base_id=d['base_id'],
                    generation=v['generation'],acknowledge=True)
                url='versions/'+str(d['id'])+'/'+op
                if op in ['claim','transfer']:
                    url='tasks/'+t['id']+'/'+op
                if op in ['approve','return','revoke','reopen','withdraw']:
                    body['decision']=op
                    url='versions/'+str(d['id'])+('/review' if op in ['approve','return'] else '/transition')
                r=await c.post(url,params={'scope_id':'P04','version_id':d['id']},
                    headers={'X-Demo-Actor':user,'If-Match':str(d['rev']),'Idempotency-Key':key or str(uuid4())},
                    json={**body,**extra})
                if expect is not None:
                    assert r.status_code==expect,(op,r.status_code,r.text)
                return r
            async def race(v,op,actors):
                results=await asyncio.gather(*(cmd(v,op,a,None) for a in actors))
                assert sorted(r.status_code for r in results)==[200,409],[(x.status_code,x.text) for x in results]
                return await view()
            assert (await c.get('mapping-review?scope_id=PRIVATE',headers={'X-Demo-Actor':'editor'})).status_code==404
            first=seed('V08')
            sql("INSERT INTO dp.grant_scope VALUES('partial','T-DEMO','MBG','P04','editor',false)")
            os.environ['DP_PRODUCT_READER']='partial'
            req=await c.post(f'versions/{first}/imports',params=dict(scope_id='P04',template='MAP-V1',
                mode='replace',filename='test.csv'),content=b'only a test',
                headers={'Content-Type':'text/csv','If-Match':'11','Idempotency-Key':'forbidden'})
            assert req.status_code==403,req.text
            other=await c.get('mapping-review?scope_id=MBG-DEMO',headers={'X-Demo-Actor':'partial'})
            assert other.status_code==404 and other.json()=={'detail':'Not Found'}
            os.environ['DP_PRODUCT_READER']='editor'
            print('PASS T09 AC16 partial editor blocked from full replacement, other model hidden')
            # G1 follows the exact V07 -> V08 example, independently of the V09 browser demo.
            def history_digest():
                return digest(sql("""SELECT v.snapshot_id,p.* FROM dp.product_path p JOIN dp.product_version v
                    ON v.id=p.version_id WHERE v.model='P04' AND v.version_code='V07' ORDER BY p.sku,p.valid_from""").fetchall(),
                    sql("SELECT facts FROM dp.mapping_policy WHERE model='P04'").fetchone())
            original = history_digest()
            assets = next(Path('../docs/prd').glob('**/DP-01-001_*/assets/v02'))
            url = f'versions/{first}/imports'
            for filename in ['mapping_overlap.csv','mapping_valid.csv']:
                h = {'If-Match':'11','Idempotency-Key':filename}
                upload = await c.post(url,params=dict(scope_id='P04',template='MAP-V1',mode='replace',filename=filename),
                    headers={**h,'Content-Type':'text/csv'},content=(assets/filename).read_bytes())
                assert upload.status_code==202 and process_one()
                batch = upload.json()['id']
                b = (await c.get('batches/'+batch)).json()
                apply = await c.post(url+'/'+batch+'/apply',headers=h,
                    json=dict(digest=b['digest'],confirm=True,acknowledge_w201=True))
                if filename=='mapping_overlap.csv':
                    assert b['report']['metrics']['unique']==361 and apply.status_code==409
                    assert (await view())['draft']['rev']==11
                else:
                    assert b['report']['metrics']['unique']==362 and apply.json()['rev']==12
            await cmd(await view(),'checks')
            v=await view()
            await cmd(v,'submit','auditor',403)
            sql("DELETE FROM dp.grant_scope WHERE model='P04' AND actor IN ('reviewer','reviewer2')")
            assert 'E114' in (await cmd(v,'submit',expect=409)).text
            assert (await view())['task'] is None
            sql("""INSERT INTO dp.grant_scope SELECT actor,tenant,bu,'P04',role FROM dp.grant_scope
               WHERE model='MBG-DEMO' AND actor IN ('reviewer','reviewer2')""")
            await cmd(v,'submit')
            v=await view()
            await cmd(v,'claim','editor',403)
            assert 'E108' in (await cmd(v,'approve','editor',403)).text
            assert sql("SELECT count(*) FROM dp.audit WHERE model='P04' AND action='DP-01-001.approve' AND result='403'").fetchone()[0]==1
            claimed=await race(v,'claim',['reviewer','reviewer2'])
            owner=claimed['task']['owner_name']
            sql("UPDATE dp.mapping_task SET due_at=now()+interval '20 minutes',remind_at=now()-interval '1 hour' WHERE id=%s",(claimed['task']['id'],))
            claimed=await view()
            reminders();reminders()
            assert sql("SELECT count(*) FROM dp.mapping_notice WHERE kind='due-soon'").fetchone()[0]==1
            await cmd(claimed,'transfer',owner,403,recipient='editor')
            assert (await view())['task']==claimed['task']
            sql("UPDATE dp.mapping_task SET due_at=now()-interval '1 minute' WHERE id=%s",(claimed['task']['id'],))
            reminders();reminders()
            assert sql("SELECT count(*) FROM dp.mapping_notice WHERE kind='overdue'").fetchone()[0]==2
            assert (await view())['task']['status']=='claimed'
            print('PASS T09 AC33 duplicate reminder windows suppressed, overdue remains claimed')
            await cmd(claimed,'return',owner,422,issue='',note='')
            await cmd(claimed,'return',owner,issue='K01',note='核对归属')
            returned=await view()
            assert returned['draft']['state']=='returned' and returned['task']['issue']=='K01'
            await cmd(returned,'reopen')
            v=await view()
            assert v['report'] is None and v['draft']['rev']==13
            assert 'E107' in (await cmd(v,'submit',expect=409,report_id=returned['report']['id'],
                      content_hash=returned['report']['content_hash'])).text
            await cmd(v,'checks')
            await cmd(await view(),'submit')
            v=await view()
            assert v['task']['round_no']==2
            await cmd(v,'claim','reviewer')
            v=await race(await view(),'approve',['reviewer','reviewer'])
            assert v['draft']['state']=='approved'
            print('PASS T09 AC15/17/30/31/32: self-review denied and audited, no eligible reviewer, concurrent claims, transfer, return, stale check, resubmit, concurrent decisions')
            async def current():
                r=await c.get('versions?scope_id=P04')
                return [x['version_code'] for x in r.json()['items'] if x['is_current']]
            assert await current()==['V07']
            frozen=sql('SELECT evidence FROM dp.mapping_check WHERE id=%s',(v['report']['id'],)).fetchone()[0]
            sql("UPDATE dp.mapping_policy SET facts='[]' WHERE model='P04'")
            assert (await view())['report']['evidence']==frozen
            sql("UPDATE dp.mapping_policy SET facts=(SELECT facts FROM dp.mapping_policy WHERE model='MBG-DEMO') WHERE model='P04'")
            sql("UPDATE dp.mapping_draft SET catalog=catalog || jsonb_build_object('revoked',true) WHERE id=%s",(first,))
            assert 'E110' in (await cmd(v,'publish','publisher',409)).text
            sql("UPDATE dp.mapping_draft SET catalog=catalog - 'revoked' WHERE id=%s",(first,))
            assert await current()==['V07'] and not sql('SELECT count(*) FROM dp.mapping_publication').fetchone()[0]
            print('PASS DP-01-001 AC25 revoked source E110, no publication')
            with patch('app.modules.approval.emit',side_effect=RuntimeError('forced event failure')):
                await cmd(v,'publish','publisher',503,key='release')
            assert await current()==['V07'] and (await view())['task']==v['task']
            assert sql('SELECT count(*) FROM dp.mapping_publication').fetchone()[0]==0
            assert sql('SELECT count(*) FROM dp.mapping_outbox').fetchone()[0]==0
            assert sql("SELECT generation FROM dp.mapping_policy WHERE model='P04'").fetchone()[0]==1
            seed('CANDIDATE-B')
            await cmd(await view(),'checks')
            await cmd(await view(),'submit')
            await cmd(await view(),'claim','reviewer2')
            await cmd(await view(),'approve','reviewer2')
            second=await view()
            await cmd(v,'publish','publisher',409,content_hash='wrong')
            result=await cmd(v,'publish','publisher',key='release')
            assert result.json()==(await cmd(v,'publish','publisher',key='release')).json()
            assert 'E107' in (await cmd(second,'publish','publisher',409)).text
            assert await current()==['V08']
            assert sql('SELECT count(*) FROM dp.mapping_outbox').fetchone()[0]==2
            assert sql("SELECT generation FROM dp.mapping_policy WHERE model='P04'").fetchone()[0]==2
            for vid,family in [(v['draft']['base_id'],'FA'),(result.json()['version_id'],'FB')]:
                r=await c.get(f'versions/{vid}/tree?scope_id=P04&as_of=2027-04-08&q=K01')
                assert r.json()['items'][0]['family']==family
            assert history_digest()==original
            assert frozen['before']=={'FA':150} and frozen['after']=={'FA':30,'FB':120} and frozen['moved']==120
            print('PASS DP-01-001 G1 AC01/03/18/21/22 V07 -> V08 via CSV, 361 rejected, 362 accepted, V07 and D04 digest stable',original)
            print('PASS T09 AC18/19/21: forced outbox failure rollback, retry once, stale competing base rejected, current and historical trees')
asyncio.run(run())
