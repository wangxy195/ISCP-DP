"""DP-15-002 API integration checks against platform_smoke's disposable PostgreSQL cluster."""
import csv,json,os,uuid
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
root=os.environ['DP_TEST_CLUSTER']
assert root.startswith('/private/tmp/iscpdp-test.') and root==os.environ['DP_SOCKET']
base='http://127.0.0.1:18084/api/dp/v1/features/dp15002/'
def call(path,data=None,actor='editor',expected=200,query=''):
 req=Request(base+path+'?scope_id=MBG-DEMO&region=CN-E'+query,
  data=None if data is None else json.dumps(data).encode(),
  headers={'X-Demo-Actor':actor,'If-Match':'1','Content-Type':'application/json','Idempotency-Key':str(uuid.uuid4())})
 try:r=urlopen(req,timeout=60)
 except HTTPError as e:r=e
 with r:
  raw=r.read()
  assert r.status==expected,(path,r.status,raw[:300])
  return json.loads(raw) if 'json' in r.headers.get('content-type','') else raw
with Path('tests/fixtures/DP-15-002/normal.csv').open() as f: good=next(csv.DictReader(f))
def preview(row,expected=200):return call('preview',{'scope_id':'MBG-DEMO','region':'CN-E','source_id':'LBLOAD-DEMO-01','line':row},expected=expected)
r=preview(good)
assert r['reserved_qty']=='200' and r['ordinary_base_qty']=='0' and r['decision']=='已核实',r
independent=preview(dict(good,source_ref='S05',included_consensus='否'))
assert independent['increment_qty']=='200' and independent['ordinary_base_qty']=='200',independent
with Path('tests/fixtures/DP-15-002/error.csv').open() as f:
 for row in csv.DictReader(f):
  assert preview(row,422)['detail']['code']=='E104'
assert preview(dict(good,plant_code=''),422)['detail']['code']=='E102'
assert preview(dict(good,largebid_total=201),422)['detail']['code']=='E103'
assert preview(dict(good,business_date='2028-01-01'),422)['detail']['code']=='E104'
assert preview(dict(good,plant_code='PLANT-NO',plant_name='未授权厂'),422)['detail']['code']=='E104'
assert preview(dict(good,plant_name='错误厂'),422)['detail']['code']=='E103'
assert call('records')['sources'][0]['id']=='LBLOAD-DEMO-01'
print('PASS DP-15-002 project snapshot, specified factory qualification, validity, included consensus and independent increment')

v=call('records')
assert v['state']=='CONFIRMED'
assert call('largebid-factory-load',query='&version_id='+v['id'])['reference']['consumer']=='DP-16-003'
print('PASS DP-15-002 confirmed publication for DP-16-003')
