"""DP-01-001 T06 / isolated PG HTTP contract."""
import asyncio,os
import httpx
from app.main import app
from app.core.local import connect

async def run():
    assert os.environ['DP_DATABASE']=='dp_test'
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test/api/dp/v1/') as client:
        async def get(url,status=200,**params):
            r=await client.get(url,params=params,headers={'X-Demo-Actor':'publisher'})
            assert r.status_code==status,(r.text,status)
            assert r.headers['cache-control']=='no-store'
            if status==404: assert r.json()=={'detail':'Not found'}
            return r.json().get('items')
        assert await get('product-scopes')==['MBG-DEMO','Z-EMPTY']
        scope='MBG-DEMO'
        versions=await get('versions',scope_id=scope)
        assert [v['snapshot_id'] for v in versions]==['M48','M47']
        current,old=[f"versions/{v['id']}/tree" for v in versions]
        for url,day,sku,family in [(current,'2027-03-31','K01','FA'),(current,'2027-04-01','K01','FB'),
              (old,'2027-04-01','K01','FA'),(current,'2027-04-01','K02','FA')]:
            rows=await get(url,scope_id=scope,as_of=day,q=sku)
            assert len(rows)==1 and rows[0]['family']==family and rows[0]['plannable']
        args=dict(scope_id=scope,as_of='2027-04-01')
        assert await get(current,**args,q='missing')==[]
        assert (await get(current,**args,parent_id='FB/MB/TB'))[0]['sku']=='K01'
        await get(current,422,scope_id=scope,as_of='2027-07-01')
        with connect() as db:
            hidden=db.execute("SELECT id FROM dp.product_version WHERE model='PRIVATE'").fetchone()[0]
        for denied in ('PRIVATE','missing'):
            await get('versions',404,scope_id=denied)
            await get(current,404,scope_id=denied,as_of='2027-04-01')
        await get(f'versions/{hidden}/tree',404,**args)
        os.environ['DP_PRODUCT_READER']='guest'
        assert await get('product-scopes')==[]
        await get(current,404,**args)
        print('PASS T06 AC02, K02, V07 history, expiry, parent drilldown, empty search, scope and actor isolation')
asyncio.run(run())
