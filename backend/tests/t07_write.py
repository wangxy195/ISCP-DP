"""DP-01-001 T07 integration tests. Use only scripts/verify-db.sh."""
import asyncio, os
import httpx
from app.main import app
from app.core.local import connect

async def run():
    assert os.environ['DP_DATABASE']=='dp_test'
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test/api/dp/v1/') as c:
        async def fetch():
            r=await c.get('mapping-draft?scope_id=MBG-DEMO')
            assert r.status_code==200,r.text
            return r.json()
        d=await fetch()
        assert d['code']=='T07-TEST' and d['rev']==11
        base=f"versions/{d['id']}/"
        async def call(op,data,rev=11,key='A',status=200,scope='MBG-DEMO'):
            r=await c.request('PUT' if op=='substitutions' else 'POST',base+op,
                params={'scope_id':scope},json=data,headers={'If-Match':str(rev),'Idempotency-Key':key})
            if status is None:
                return r
            assert r.status_code==status,(op,r.text,status)
            return r.json()
        change=dict(path_id='P1',target_mtm='TB',effective_date='2027-04-01',reason='演示迁移')
        preview='paths/preview'
        save='paths/split'
        links='substitutions'
        await call(preview,change,status=404,scope='PRIVATE')
        os.environ['DP_PRODUCT_READER']='reviewer'
        await call(preview,change,status=403)
        os.environ['DP_PRODUCT_READER']='editor'
        assert (await call(preview,dict(change,target_mtm='TA')))['unchanged']
        assert (await call(preview,dict(change,target_mtm='TC'),status=422))['detail']['day']=='2027-05-01'
        assert (await call(preview,dict(change,effective_date='2027-07-01'),status=422))['detail']['code']=='E102'
        await call(preview,dict(change,reason='  '),status=422)
        async def plan(body,rev=11):
            result=await call(preview,body,rev)
            return dict(body,preview_token=result['preview_token'])
        a=await plan(change)
        b=await plan(dict(change,reason='另一个修改'))
        assert await fetch()==d
        assert (await call(save,dict(a,reason='修改'),status=409))['detail']['code']=='E110'
        results=await asyncio.gather(call(save,a,key='a',status=None),call(save,b,key='b',status=None))
        assert sorted(r.status_code for r in results)==[200,409],[r.text for r in results]
        for body,key,r in zip([a,b],['a','b'],results):
            if r.status_code==409:
                assert r.json()['detail']['code']=='E107' and r.json()['detail']['current']['rev']==12
            else:
                assert await call(save,body,key=key)==r.json()
                assert (await call(save,dict(body,reason='changed'),key=key,status=409))['detail']['code']=='E109'
        p=(await fetch())['paths']
        assert [(x['mtm'],x['valid_from'],x['valid_to']) for x in p[:2]]==[
         ('TA','2027-01-01','2027-04-01'),('TB','2027-04-01','2027-07-01')]
        whole=await plan(dict(change,path_id='P2',effective_date='2027-01-01'),12)
        await call(save,whole,12,'whole')
        paths=(await fetch())['paths']
        assert len(paths)==3 and paths[-1]['mtm']=='TB' and paths[-1]['valid_from']=='2027-01-01'
        print('PASS T07 AC14 AC27 AC28 AC29: concurrent writers, boundaries, preview binding, idempotency and authorization')
        def edge(a,b,start='2027-01-01',end='2027-07-01'):
            return dict(from_sku=a,to_sku=b,valid_from=start,valid_to=end,approval_ref='DOC-1')
        first=edge('K01','K03',end='2027-04-01')
        await call(links,dict(substitutions=[first]),13,'first')
        now=await fetch()
        assert now['paths']==paths and now['substitutions']==[first]
        for group in [[first,first],[edge('K01','K01')],[first,edge('K03','K01','2027-03-01')],
                      [first,edge('K03','K02'),edge('K02','K01','2027-03-01')]]:
            info=(await call(links,dict(substitutions=group),14,'bad',422))['detail']
            assert info['code']=='E106'
            if group[-1]['valid_from']=='2027-03-01':
                assert (info['start'],info['end'])==('2027-03-01','2027-04-01')
                assert info['chain'][0]==info['chain'][-1]
        for e in [edge('K01','K99'),edge('K01','K02','2026-12-31'),edge('K01','K02','2027-07-01')]:
            await call(links,dict(substitutions=[e]),14,'invalid',422)
        assert await fetch()==now
        await call(links,dict(substitutions=[first,edge('K03','K01','2027-04-01')]),14,'adjacent')
        await call(links,dict(substitutions=[]),15,'clear')
        assert (await fetch())['paths']==paths
        with connect() as conn:
            assert conn.execute("SELECT count(*) FROM dp.mapping_revision WHERE draft_id=%s",(d['id'],)).fetchone()[0]==6
            assert conn.execute("SELECT count(*) FROM dp.product_path WHERE sku='K01'").fetchone()[0]==3
        print('PASS T07 AC09 AC10: separate relations, self, duplicate, 2/3-node cycle intersection, adjacent dates, removal, immutable releases')
asyncio.run(run())
