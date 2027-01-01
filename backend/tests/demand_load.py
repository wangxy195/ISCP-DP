"""DP-01-005 AC38. 20 local ASGI users, 50 rows per page, 15 minutes."""
import asyncio,os,time,statistics,platform
from uuid import uuid4
import httpx,psycopg
from datetime import date,timedelta
from app.modules.sales import process_sale
from app.main import app

async def run():
    assert os.environ['DP_DATABASE']=='dp_test'
    with psycopg.connect(host=os.environ['DP_SOCKET'],port=15432,dbname='dp_test',user='dp_migrate',autocommit=True) as db:
        assert db.execute('show cluster_name').fetchone()[0]=='iscp_dp_local'
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                base_url='http://test/api/dp/v1/features/dp01005/') as client:
            async def submit(op,body):
                r=await client.post(op,params=dict(scope_id='MBG-DEMO',region='CN-E'),json=body,
                    headers={'X-Demo-Actor':'editor','If-Match':'1','Idempotency-Key':str(uuid4())})
                r.raise_for_status()
                return r.json()
            lines=[dict(source_ref=f'S{i}',origin='PLAN',demand_type='INC',unit='箱',quantity='2',
                        units_per_box='12',measure_kind='增量',business_date=(date(2027,4,1)+timedelta(days=i)).isoformat())
                   for i in range(50)]
            saved=await submit('save',dict(source_id='DICT-01',lines=lines))
            await submit('checks',dict(version_id=saved['version_id']))
            assert process_sale()
        times=[]
        start=time.monotonic()
        async def reader():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test') as c:
                while time.monotonic()-start<900:
                    t=time.monotonic()
                    r=await c.get('/api/dp/v1/features/dp01005/records?scope_id=MBG-DEMO&region=CN-E&limit=50',
                                  headers={'X-Demo-Actor':'editor'})
                    assert r.status_code==200 and r.json()['state']=='READY' and len(r.json()['report']['rows'])==50,r.text[:100]
                    times.append(time.monotonic()-t)
                    await asyncio.sleep(2)
        await asyncio.gather(*(reader() for _ in range(20)))
        p95=statistics.quantiles(times,n=100)[94]
        print('DP-01-005 AC38',platform.machine(),platform.python_version(),db.info.server_version,
              '20 users, 2s think time, 50 rows, requests',len(times),'seconds',round(time.monotonic()-start,2),
              'p95 seconds',round(p95,4),'max',round(max(times),4),flush=True)
        assert p95<=1
        print('PASS DP-01-005 AC38')
asyncio.run(run())
