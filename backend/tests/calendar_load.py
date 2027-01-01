"""DP-01-012 AC38. 20 local ASGI users, 50 rows per page, 15 minutes."""
import asyncio,os,time,statistics,platform
from uuid import uuid4
import httpx,psycopg
from app.modules.sales import process_sale
from app.main import app

async def run():
    assert os.environ['DP_DATABASE']=='dp_test'
    with psycopg.connect(host=os.environ['DP_SOCKET'],port=15432,dbname='dp_test',user='dp_migrate',autocommit=True) as db:
        assert db.execute('show cluster_name').fetchone()[0]=='iscp_dp_local'
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                base_url='http://test/api/dp/v1/features/dp01012/') as client:
            async def submit(op,body):
                r=await client.post(op,params=dict(scope_id='MBG-DEMO',region='CN-E'),json=body,
                    headers={'X-Demo-Actor':'editor','If-Match':'1','Idempotency-Key':str(uuid4())})
                r.raise_for_status()
                return r.json()
            from datetime import date,timedelta
            lines=[]
            for i in range(1,51):
                start=date(2027,3,29)+timedelta(weeks=i)
                n=sum((start+timedelta(days=j)).month==start.month for j in range(5))
                lines.append(dict(source_ref=f'S{i}',business_date=start.isoformat(),bu='MBG',mfg_week=start.strftime('%G-W%V'),
                                  fiscal_month=start.strftime('%Y-%m'),days_a=str(n),days_b=str(5-n),week_qty='50'))
            saved=await submit('save',dict(source_id='ROL-01',lines=lines))
            await submit('checks',dict(version_id=saved['version_id']))
            assert process_sale()
        times=[]
        start=time.monotonic()
        async def reader():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test') as c:
                while time.monotonic()-start<900:
                    t=time.monotonic()
                    r=await c.get('/api/dp/v1/features/dp01012/records?scope_id=MBG-DEMO&region=CN-E&limit=50',
                                  headers={'X-Demo-Actor':'editor'})
                    assert r.status_code==200 and r.json()['state']=='READY' and len(r.json()['report']['rows'])==50,r.text[:100]
                    times.append(time.monotonic()-t)
                    await asyncio.sleep(2)
        await asyncio.gather(*(reader() for _ in range(20)))
        p95=statistics.quantiles(times,n=100)[94]
        print('DP-01-012 AC38',platform.machine(),platform.python_version(),db.info.server_version,
              '20 users, 2s think time, 50 rows, requests',len(times),'seconds',round(time.monotonic()-start,2),
              'p95 seconds',round(p95,4),'max',round(max(times),4),flush=True)
        assert p95<=1
        print('PASS DP-01-012 AC38')
asyncio.run(run())
