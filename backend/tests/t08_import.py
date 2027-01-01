"""DP-01-001 T08 verifies the delivered files against a disposable PostgreSQL database."""
import asyncio,os,copy
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
import httpx,psycopg
from app.main import app
from app.modules.imports import process_one
from app.modules.preflight import check,safe_cell,MAX_BYTES
from app.core.local import connect

async def run():
    assert os.environ['DP_DATABASE']=='dp_test'
    folder=next(Path('../docs/prd').glob('**/DP-01-001_*/assets/v02'))
    valid=(folder/'mapping_valid.csv').read_bytes()
    bad=(folder/'mapping_overlap.csv').read_bytes()
    scope='MBG-DEMO'
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test/api/dp/v1/') as client:
        async def draft():
            return (await client.get('mapping-draft',params={'scope_id':scope})).json()
        d=await draft()
        assert d['code']=='T08-TEST'
        url=f"versions/{d['id']}/imports"
        def headers(rev,key):
            return {'If-Match':str(rev),'Idempotency-Key':key}
        edge=dict(from_sku='K01',to_sku='K03',valid_from='2027-01-01',valid_to='2027-07-01',approval_ref='AP-001')
        r=await client.put(f"versions/{d['id']}/substitutions",params={'scope_id':scope},headers=headers(11,'edge'),json={'substitutions':[edge]})
        assert r.status_code==200,r.text
        original=await draft()
        assert original['rev']==12
        async def upload(data,key=None,status=202,model=scope,rev=12):
            r=await client.post(url,params=dict(scope_id=model,template='MAP-V1',mode='replace',filename='test.csv'),
              headers={**headers(rev,key or str(uuid4())),'Content-Type':'text/csv'},content=data)
            assert r.status_code==status,(r.status_code,r.text)
            return r.json().get('id')
        async def get(bid):
            return (await client.get('batches/'+bid)).json()
        async def batch(data):
            bid=await upload(data)
            assert process_one()
            return await get(bid)
        async def apply(b,key='ok',status=200,token=None):
            r=await client.post(url+'/'+b['id']+'/apply',headers=headers(b['base_rev'],key),
                 json={'digest':token or b['digest'],'confirm':True,'acknowledge_w201':True})
            assert r.status_code==status,(r.status_code,r.text)
            return r.json()
        await upload(valid,model='PRIVATE',status=404)
        await upload(b'x'*(MAX_BYTES+1),status=413)
        a=await upload(valid,key='upload')
        assert await upload(valid,key='upload')==a
        await upload(bad,key='upload',status=409)
        assert process_one()
        good=await get(a)
        assert good['status']=='READY' and good['report']['count']==3 and good['report']['skus']==2,good
        assert good['report']['metrics']==dict(total=362,unique=362,missing=0,duplicate=0)
        assert [x['kind'] for x in good['report']['changes']].count('新增')==1
        fail=await batch(bad)
        report=fail['report']
        assert report['metrics']==dict(total=362,unique=361,missing=0,duplicate=1)
        error=report['issues'][0]
        assert (error['code'],error['rows'],error['start'],error['end'])==('E103',[2,3],'2027-04-01','2027-04-02')
        await apply(fail,'bad',409)
        download='batches/'+fail['id']+'/errors.csv'
        assert 'E103' in (await client.get(download)).text
        os.environ['DP_PRODUCT_READER']='reviewer'
        assert (await client.get(download)).status_code==404
        os.environ['DP_PRODUCT_READER']='editor'
        gap=await batch(valid.replace(b'TB,2027-04-01',b'TB,2027-04-02'))
        assert gap['report']['metrics']['missing']==1 and gap['report']['issues'][0]['start']=='2027-04-01'
        missing=await batch(valid[:valid.index(b'K02')])
        assert missing['report']['metrics']['missing']==181 and missing['report']['metrics']['total']==362
        assert any(x['kind']=='删除' and x['before']['sku']=='K02' for x in missing['report']['changes'])
        assert await draft()==original
        print('PASS T08 AC01/03/04/05: valid, overlap lines 2+3, gap, missing SKU, fixed 362, zero draft writes, download ACL')
        sample={**original,'window_from':'2027-01-01','window_to':'2027-07-01'}
        broken=copy.deepcopy(sample)
        del broken['catalog']['parents']['TB']['model_code']
        issue=check(valid,broken)['issues'][0]
        assert issue['code']=='E101' and 'TB' in issue['raw'] and issue['start']=='2027-04-01'
        assert check(valid.replace(b'TA,2027-01-01,2027-04-01',b'TA,2027-04-01,2027-04-01'),sample)['issues'][0]['code']=='E102'
        assert check(valid.replace(b'TB,2027-04-01',b'TB,2027-07-01'),sample)['issues'][0]['code']=='E102'
        for data in [b'\xff',b'wrong',valid.replace(b'K01,TA',b'K01,,TA'),valid.replace(b'K01',b'K03')]:
            assert check(data,sample)['issues']
        assert safe_cell(' =1').startswith("'")
        print('PASS T08 AC06/07: missing model, zero interval, encoding, extra field and source eligibility')
        expired=await batch(valid)
        with psycopg.connect(host=os.environ['DP_SOCKET'],port=15432,dbname='dp_test',user='dp_migrate') as admin:
            assert admin.execute('show cluster_name').fetchone()[0]=='iscp_dp_local'
            admin.execute("UPDATE dp.mapping_import SET expires_at=now()-interval '1 minute' WHERE id=%s",(expired['id'],))
        assert (await get(expired['id']))['status']=='EXPIRED'
        assert (await apply(expired,'expired',409))['detail']['code']=='E110'
        await apply(good,'bad-digest',409,'tamper')
        assert good['report']['warnings'][0]['skus']==['K01','K02']
        no_ack=await client.post(url+'/'+a+'/apply',headers=headers(12,'unconfirmed'),
              json={'digest':good['digest'],'confirm':True})
        assert no_ack.status_code==422 and no_ack.json()['detail']['code']=='W201'
        missing_attribute=copy.deepcopy(sample)
        del missing_attribute['catalog']['attributes']['K02']['storage_gb']
        assert check(valid,missing_attribute)['issues'][0]['code']=='E105'
        assert check(valid.splitlines(keepends=True)[0]+valid.splitlines(keepends=True)[1]*50001,sample)['issues'][0]['code']=='LIMIT'
        print('PASS T08 AC08 W201 confirmation enforced, E105 missing attributes and 50001 row limit')
        with patch('app.modules.imports.audit',side_effect=RuntimeError('test rollback')):
            await apply(good,'rollback',503)
        assert await draft()==original and (await get(a))['status']=='READY'
        second=await batch(valid)
        results=await asyncio.gather(apply(good),apply(good))
        assert results[0]==results[1] and results[0]['rev']==13
        assert (await apply(good,'ok',409,'changed'))['detail']['code']=='E109'
        await apply(second,'stale',409)
        after=await draft()
        assert len(after['paths'])==3 and after['substitutions']==[edge] and after['rev']==13
        assert (await get(a))['receipt']==results[0]
        print('PASS T08 AC11/12/13: concurrent replay, changed body, expiry, stale revision, rollback after writes, preserved links')
asyncio.run(run())
