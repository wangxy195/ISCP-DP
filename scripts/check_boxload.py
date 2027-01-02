"""DP-15-001 integration checks. Runs only against platform_smoke's disposable cluster."""
import csv,json,os,uuid
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
import psycopg
cluster=os.environ['DP_TEST_CLUSTER']
assert cluster.startswith('/private/tmp/iscpdp-test.') and cluster==os.environ['DP_SOCKET']
base='http://127.0.0.1:18084/api/dp/v1/features/dp15001/'
scope='?scope_id=MBG-DEMO&region=CN-E'
def call(path,data=None,rev=1,actor='editor',expected=200,key=None,query=''):
 req=Request(base+path+scope+query,data=None if data is None else json.dumps(data).encode(),
  headers={'X-Demo-Actor':actor,'If-Match':str(rev),'Content-Type':'application/json','Idempotency-Key':key or str(uuid.uuid4())})
 try:r=urlopen(req,timeout=60)
 except HTTPError as e:r=e
 with r:
  raw=r.read()
  if expected is None:return r.status
  assert r.status==expected,(path,r.status,raw[:240])
  return json.loads(raw) if 'json' in r.headers.get('content-type','') else raw

db=psycopg.connect(host=cluster,port=15433,dbname='dp_dev',user='dp_admin',autocommit=True)
assert db.execute('show cluster_name').fetchone()[0]=='iscp_dp_local'
lines=Path('tests/fixtures/DP-15-001/normal.csv')
def fixture(name):
 with (lines.parent/name).open() as f:return list(csv.DictReader(f))
def line(**kw):
 r=dict(source_ref='S01',business_date='2027-04-01',k01='CN-E',k02='MA',k03='2027-04',x01='100',x02='60',x03='CTO')
 r.update(kw);return r
def config(source='BOXLOAD-DEMO-01'):
 return {'source_id':source,'scope_id':'MBG-DEMO'}
def preview(row,source='BOXLOAD-DEMO-01',expected=200):
 return call('preview',dict(scope_id='MBG-DEMO',region='CN-E',source_id=source,line=row),expected=expected)
v=call('records'); assert v['metrics'] and any(s['id']=='BOXLOAD-DEMO-01' for s in v['sources'])
r=preview(fixture('normal.csv')[0])
assert r['result_value']=='100' and r['box_total']=='100' and r['included_ref']=='MAP-01'
assert r['decision']=='计入CTO，MTM仅作构成证据'
assert r['family']=='FA' and r['cross_level'] is True
mtm=preview(line(k02='TA',x01='100',x02='60',x03='MTM'),'BOXLOAD-DEMO-02')
assert mtm['result_value']=='60' and mtm['family']=='FA',mtm
assert preview(line(x03=''),expected=422)['detail']['code']=='E102'
assert preview(line(k02='UNKNOWN'),expected=422)['detail']['code']=='E104'
assert preview(line(k02='TA',x03='UNDECLARED'), 'BOXLOAD-DEMO-03',422)['detail']['code']=='E104'
assert preview(line(x02='61'),expected=422)['detail']['code']=='E103'
def current():return call('records',query='&version_id='+vid)
def save(rows,source='BOXLOAD-DEMO-01',rev=None):
 return call('save',dict(version_id=vid,source_id=source,lines=rows,incremental=False),current()['rev'] if rev is None else rev)
v0=call('records'); confirmed=next(x for x in v0['versions'] if x['state']=='CONFIRMED')
assert call('box-forecast-staging',query='&version_id='+confirmed['id'])['reference']['consumer']=='DP-15-003'
# Full replacement applies only to the explicitly declared SUBGEO and period.
created=call('save',dict(source_id='BOXLOAD-DEMO-01',lines=[line()]),db.execute('select coalesce(max(generation),0) from dp.sale_event where model=\'MBG-DEMO\' and region=\'boxload:CN-E\'').fetchone()[0]+1)
vid=created['version_id']
def check():
 j=call('checks',dict(version_id=vid),current()['rev'],expected=202)
 import time
 for _ in range(300):
  x=current()
  if x['state']!='CHECKING':return x
  time.sleep(.1)
 raise TimeoutError(j)
v=check(); assert v['state']=='READY' and v['report']['passed']==1
assert call('reports/02',query='&version_id='+vid)['cross_level_count']==1
review=call('submit',dict(version_id=vid,report_id=v['report_id']),v['rev'])
task=review['task']
task=call('tasks/claim',dict(version_id=vid,task_id=task['id'],task_rev=task['rev']),current()['rev'],'reviewer')['task']
result=call('decision',dict(version_id=vid,task_id=task['id'],task_rev=task['rev'],report_id=v['report_id'],decision='confirm'),current()['rev'],'reviewer')
assert result['state']=='CONFIRMED'
# Draft edit with mixed levels for one family is blocked.
v=call('records'); created=call('save',dict(source_id='BOXLOAD-DEMO-01',lines=[line(),line(source_ref='S02',k02='TA',x03='MTM')]),db.execute('select coalesce(max(generation),0) from dp.sale_event where model=\'MBG-DEMO\' and region=\'boxload:CN-E\'').fetchone()[0]+1)
vid=created['version_id']; bad=check()
assert bad['report']['errors']==1 and bad['state']!='READY'
assert any(row.get('code')=='E104' for row in bad['report']['rows'])
# Resolve the intentionally invalid draft before testing the next source range.
call('save',dict(version_id=vid,source_id='BOXLOAD-DEMO-01',lines=[line()]),bad['rev'])
good=check(); assert good['state']=='READY' and good['report']['errors']==0
review=call('submit',dict(version_id=vid,report_id=good['report_id']),good['rev'])
task=review['task']
task=call('tasks/claim',dict(version_id=vid,task_id=task['id'],task_rev=task['rev']),current()['rev'],'reviewer')['task']
call('decision',dict(version_id=vid,task_id=task['id'],task_rev=task['rev'],report_id=good['report_id'],decision='confirm'),current()['rev'],'reviewer')
# Source replacement with a different declared SUBGEO preserves the first range.
sql="UPDATE planning.boxload_source SET subgeo='CN-W',product_level='MTM',load_mode='INCREMENTAL' WHERE source_id='BOXLOAD-DEMO-02'"
db.execute(sql)
try:
 v=call('records');created=call('save',dict(source_id='BOXLOAD-DEMO-02',lines=[line(source_ref='W1',k01='CN-W',k02='TA',x03='MTM')]),db.execute('select coalesce(max(generation),0) from dp.sale_event where model=\'MBG-DEMO\' and region=\'boxload:CN-E\'').fetchone()[0]+1)
 vid=created['version_id']; kept=check()
 assert kept['state']=='READY' and kept['report']['checked']==2
 report=call('reports/02',query='&version_id='+vid)
 assert report['cross_level_count']==1 and {x['subgeo'] for x in report['rows']}=={'CN-E','CN-W'}
 # Incremental same key replaces that row, preserving other scope.
 v=current();save([line(source_ref='W2',k01='CN-W',k02='TA',x01='120',x02='60',x03='MTM')],'BOXLOAD-DEMO-02')
 updated=check()
 assert updated['report']['checked']==2 and next(x for x in updated['report']['rows'] if x['subgeo']=='CN-W')['result_value']=='60'
 review=call('submit',dict(version_id=vid,report_id=updated['report_id']),updated['rev'])
 task=review['task']
 task=call('tasks/claim',dict(version_id=vid,task_id=task['id'],task_rev=task['rev']),current()['rev'],'reviewer')['task']
 call('decision',dict(version_id=vid,task_id=task['id'],task_rev=task['rev'],report_id=updated['report_id'],decision='confirm'),current()['rev'],'reviewer')
 db.execute("UPDATE planning.boxload_source SET subgeo='CN-E',product_level='CTO',load_mode='FULL' WHERE source_id='BOXLOAD-DEMO-02'")
 v=call('records'); created=call('save',dict(source_id='BOXLOAD-DEMO-02',lines=[line(source_ref='E2')]),db.execute('select coalesce(max(generation),0) from dp.sale_event where model=\'MBG-DEMO\' and region=\'boxload:CN-E\'').fetchone()[0]+1)
 vid=created['version_id']
 replaced=check()
 assert replaced['report']['checked']==2 and {x['subgeo'] for x in replaced['report']['rows']}=={'CN-E','CN-W'}
finally:
 db.execute("UPDATE planning.boxload_source SET subgeo='CN-E',product_level='MTM',load_mode='FULL' WHERE source_id='BOXLOAD-DEMO-02'")
print('PASS DP-15-001 AC01-16/20-37 hierarchy, declared layer, family overlap, period scope, full/incremental and evidence')
db.close()
