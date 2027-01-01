"""DP-01-002 export replay, cross-feature isolation and access revocation on the smoke cluster."""
import json
import os
import uuid
from urllib.request import Request, urlopen
from urllib.error import HTTPError

import psycopg

cluster=os.environ['DP_TEST_CLUSTER']
assert cluster.startswith('/private/tmp/iscpdp-test.') and cluster==os.environ['DP_SOCKET']
base='http://127.0.0.1:18084/api/dp/v1/features/'
key=str(uuid.uuid4())

def call(endpoint,body=None,status=200):
    request=Request(base+endpoint+'?scope_id=MBG-DEMO&region=CN-E',
                    data=None if body is None else json.dumps(body).encode(),
                    headers={'X-Demo-Actor':'editor','Content-Type':'application/json','Idempotency-Key':key})
    try:
        response=urlopen(request,timeout=15)
    except HTTPError as error:
        response=error
    with response:
        data=response.read()
        assert response.status==status,(endpoint,response.status,data[:150])
        return data if 'text/csv' in response.headers.get('content-type','') else json.loads(data)

version=call('dp01002/records')['id']
payload=dict(version_id=version,report='02')
job=call('dp01002/exports',payload,202)
assert job==call('dp01002/exports',payload,202)
call('dp01002/exports',dict(payload,sku='K01'),409)
path='dp01002/exports/'+job['id']+'/download'
assert b'sku' in call(path)
call(path.replace('01002','01003'),status=404)
with psycopg.connect(host=cluster,port=15433,dbname='dp_dev',user='dp_admin',autocommit=True) as db:
    assert db.execute('show cluster_name').fetchone()[0]=='iscp_dp_local'
    sql="UPDATE dp.sale_access SET download=%s WHERE model='MBG-DEMO' AND region='CN-E' AND actor='editor'"
    try:
        db.execute(sql,(False,))
        call(path,status=403)
        assert db.execute("SELECT count(*) FROM dp.audit WHERE action=%s AND result='403'",
                          ('DP-01-002.export.'+job['id'],)).fetchone()[0]==1
    finally:
        db.execute(sql,(True,))
print('PASS DP-01-002 Java exports, replay, conflicting filter, DP-01-003 isolation and revoked access')
