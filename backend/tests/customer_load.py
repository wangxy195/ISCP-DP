"""DP-01-004 AC38. 20 local ASGI users, 50 rows per page, 15 minutes."""
import asyncio,os,time,statistics,platform
from uuid import uuid4
import httpx,psycopg
from psycopg.types.json import Jsonb
from app.main import app

async def run():
    assert os.environ['DP_DATABASE']=='dp_test'
    with psycopg.connect(host=os.environ['DP_SOCKET'],port=15432,dbname='dp_test',user='dp_migrate',autocommit=True) as db:
        assert db.execute('show cluster_name').fetchone()[0]=='iscp_dp_local'
        vid=uuid4()
        doc=dict(lines=[dict(source_ref=f'S{i}',sold_to_id='001',group_id='G1',group_key='G1',
                             child_a='60',child_b='40',period='2027-04',business_date=f'2027-04-{i%30+1:02}')
                        for i in range(50)],source_hash='load-only',base=0,editors=['editor'])
        db.execute("""INSERT INTO dp.sale_version VALUES(%s,'MBG-DEMO','customer:CN-E','CU-01',1,'DRAFT',%s)""",(vid,Jsonb(doc)))
        times=[]
        start=time.monotonic()
        async def reader():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test') as c:
                while time.monotonic()-start<900:
                    t=time.monotonic()
                    r=await c.get('/api/dp/v1/features/dp01004/records?scope_id=MBG-DEMO&region=CN-E&limit=50',
                                  headers={'X-Demo-Actor':'editor'})
                    assert r.status_code==200 and len(r.json()['lines'])==50,r.text[:100]
                    times.append(time.monotonic()-t)
                    await asyncio.sleep(2)
        await asyncio.gather(*(reader() for _ in range(20)))
        p95=statistics.quantiles(times,n=100)[94]
        print('DP-01-004 AC38',platform.machine(),platform.python_version(),db.info.server_version,
              '20 users, 2s think time, 50 rows, requests',len(times),'seconds',round(time.monotonic()-start,2),
              'p95 seconds',round(p95,4),'max',round(max(times),4),flush=True)
        assert p95<=1
        print('PASS DP-01-004 AC38')
asyncio.run(run())
