"""DP-02-008. Run after cleaning-browser on the disposable PostgreSQL cluster only."""
import csv
import io
import json
import os
import time
import uuid
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import psycopg

cluster = os.environ['DP_TEST_CLUSTER']
assert cluster.startswith('/private/tmp/iscpdp-test.') and cluster == os.environ['DP_SOCKET']
base = 'http://127.0.0.1:18084/api/dp/v1/features/dp02008/'
scope = '?scope_id=MBG-DEMO&region=CN-E'

def call(path, data=None, rev=1, actor='editor', expected=200, key=None, query=''):
    req = Request(base+path+scope+query, data=None if data is None else json.dumps(data).encode(),
                  headers={'X-Demo-Actor':actor,'If-Match':str(rev),'Content-Type':'application/json',
                           'Idempotency-Key':key or str(uuid.uuid4())})
    try:
        resp = urlopen(req, timeout=60)
    except HTTPError as error:
        resp = error
    with resp:
        raw = resp.read()
        if expected is None:
            return resp.status
        assert resp.status == expected,(path,resp.status,raw[:220])
        return raw if 'csv' in resp.headers.get('content-type','') else json.loads(raw)

db=psycopg.connect(host=cluster,port=15433,dbname='dp_dev',user='dp_admin',autocommit=True)
assert db.execute('show cluster_name').fetchone()[0]=='iscp_dp_local'
v=call('records')
vid=v['id']
query='&version_id='+vid
def current():
    return call('records',query=query)
def save(lines,incremental=False):
    return call('save',dict(version_id=vid,source_id='CLEAN-DEMO-01',lines=lines,incremental=incremental),current()['rev'])
def check():
    rev=current()['rev']
    start=time.monotonic()
    job=call('checks',dict(version_id=vid),rev,expected=202)
    accepted=time.monotonic()-start
    while time.monotonic()-start<300:
        if db.execute('select state from dp.version_header where id=%s',(vid,)).fetchone()[0]!='CHECKING':
            result=current()
            assert result['report_id']==job['report_id']
            print('check',result['report']['checked'],'accepted %.3fs finished %.3fs'%(accepted,time.monotonic()-start),flush=True)
            return result
        time.sleep(.25)
    raise TimeoutError('check')

old=next(x['id'] for x in v['versions'] if x['state']=='CONFIRMED')
scope='?scope_id=MBG-DEMO&region=CN-W'
assert call('records',query='&version_id='+old,expected=404)=={'detail':'Not Found'}
scope='?scope_id=MBG-DEMO&region=CN-E'
release=call('training-series',query='&version_id='+old)
assert release['reference']['consumer']=='DP-04-001' and release['rows'][0]['result_value']=='20'
line=dict(source_ref='S01',business_date='2027-04-01',k01='DEMO1',k02='DEMO2',k03='DEMO3',x01='0',x02='是',x03='20')
for _ in range(2):
    assert call('preview',dict(scope_id='MBG-DEMO',line=line))['result_value']=='20'
call('records',query='&version_id='+str(uuid.uuid4()),expected=404)
fixtures=Path(__file__).resolve().parents[1]/'tests/fixtures/DP-02-008'
def fixture(name):
    with (fixtures/name).open(encoding='utf-8') as src:
        return list(csv.DictReader(src))
assert call('preview',dict(scope_id='MBG-DEMO',line=fixture('normal.csv')[0]))['result_value']=='20'
assert call('preview',dict(scope_id='MBG-DEMO',line=dict(line,k01='')),expected=422)['detail']['field']=='sku_code'
save(fixture('error.csv'))
v=check()
bad=next(r for r in v['report']['rows'] if r['code'])
assert (bad['field'],bad['row'])==('source_ref',3)
qa=call('reports/01',query=query)
assert qa['rate']==50 and qa['passed']==1 and qa['total']==2
assert call('reports/01',query=query+'&sku_code=EMPTY')['rate'] is None
assert call('reports/02',actor='auditor',query=query)['restricted']
print('PASS DP-02-008 AC01-03/07-09/11/14/31/34/35/39/40')
save(fixture('revisions.csv'))
row=check()['report']['rows'][0]
assert row['result_value']=='20' and row['change_seq']=='3' and len(row['events'])==2
assert row['sample_refs']==['C3','C2','C1'] and len(row['excluded'])==4
assert row['raw_qty']=='0' and row['clean_value']=='20' and row['evidence_ref']=='OOS01'
save(fixture('zero.csv'))
v=check()
assert v['report']['passed']==2
zero=v['report']['rows'][1]
assert zero['result_value']=='0' and not zero['repaired'] and zero['rule']=='R04'
assert call('reports/02',query=query)['repair_rate']==50
fixed=call('reports/02',query=query+'&repaired_only=true')
assert fixed['repair_rate']==100 and len(fixed['rows'])==1
assert call('reports/02',query=query+'&site_code=DC02')['repair_rate']==0
save([dict(line,k02='DC03')])
assert check()['report']['errors']==1
assert call('reports/02',query=query)['repair_rate'] is None
print('PASS DP-02-008 IT01/03/04 comparable days, immutable actuals, zero, missing samples and filtered drilldown')
save([line,line])
assert check()['report']['duplicates']==1
save([line,dict(line,x03='36')])
assert all(r['code']=='E103' for r in check()['report']['rows'])
print('PASS DP-02-008 AC08/09/10 CSV row 3, duplicate replay and conflict')
line.update(updated_at='2027-04-01T09:00:00+08:00',received_at='2027-04-01T11:00:00+08:00')
snapshot=dict(line,change_seq=3)
late=dict(snapshot,x03='22',received_at='2027-04-02T11:00:00+08:00')
assert call('preview',dict(scope_id='MBG-DEMO',line=late),expected=409)['detail']['code']=='E105'
assert call('preview',dict(scope_id='MBG-DEMO',line=late,source_id='CLEAN-DEMO-02'))['result_value']=='22'
revision=dict(line,source_ref='S4',change_seq=4,x03='37')
reverse=dict(line,source_ref='S5',event_type='REVERSAL',reversal_ref='S4',change_seq=5,x03='37')
save([snapshot,dict(line,source_ref='S2',x03='32',change_seq=2),reverse])
assert check()['report']['errors']>0
save([revision,revision],True)
v=check()
assert v['state']=='READY' and v['report']['rows'][0]['decision']=='已冲销'
assert len(v['report']['rows'][0]['events'])==4
print('PASS DP-02-008 IT01-03 reversal suspended then replayed without double counting')
obsolete_report=v['report_id']
rev=v['rev']
for n in range(100):
    def update(i):
        return call('save',dict(version_id=vid,lines=[dict(line,k03='W'+str(200+2*n+i))]),rev,expected=None)
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(update,[0,1]))==[200,409]
    rev+=1
print('PASS DP-02-008 AC17 100 concurrent save pairs')
key=str(uuid.uuid4())
def observations(size,source):
    db.execute("""INSERT INTO planning.cleaning_observation
        SELECT %s,'LOAD','H'||i,'2027-04-01','R'||i,0,'DIRECT','SALE',NULL,false,'2027-04-01 08:00+08'
        FROM generate_series(1,%s) i ON CONFLICT DO NOTHING""",(source,size))
    return [dict(line,source_ref='L'+str(i),k01='LOAD',k02='H'+str(i),k03='2027-04-01',x02='否',x03='') for i in range(1,size+1)]
sample=observations(61,'CLEAN-DEMO-02')
body=dict(version_id=vid,source_id='CLEAN-DEMO-02',lines=sample)
ret=call('save',body,rev,key=key)
assert ret==call('save',body,rev,key=key)
assert call('save',dict(body,lines=[line]),rev,key=key,expected=409)['detail']['code']=='E108'
v=check()
assert v['state']=='READY'
assert call('submit',dict(version_id=vid,report_id=obsolete_report),v['rev'],expected=409)['detail']['code']=='E107'
assert len(current()['report']['rows'])==50
assert len(call('records',query=query+'&offset=50')['report']['rows'])==11
exp=call('exports',dict(version_id=vid,report='02',sku_code='LOAD'),expected=202)
download='exports/'+exp['id']+'/download'
exported=list(csv.DictReader(io.StringIO(call(download).decode('utf-8-sig'))))
assert len(exported)==61 and {r['site_code'] for r in exported}=={r['k02'] for r in sample}
assert all(r['result_value']=='0' and r['sku_code']=='LOAD' for r in exported)
filtered=call('exports',dict(version_id=vid,report='02',site_code='H9',history_day='2027-04-01',repaired_only=False),expected=202)
assert len(list(csv.DictReader(io.StringIO(call('exports/'+filtered['id']+'/download').decode('utf-8-sig')))))==1
sql="update dp.sale_access set download=%s where model='MBG-DEMO' and region='cleaning:CN-E' and actor='editor'"
try:
    db.execute(sql,(False,))
    call(download,expected=403)
    assert db.execute("select count(*) from dp.audit where action=%s and result='403'",('DP-02-008.export.'+exp['id'],)).fetchone()[0]
finally:
    db.execute(sql,(True,))
print('PASS DP-02-008 AC16/26/27/36/37 50+11 rows and download revocation',flush=True)
def timed(_):
    start=time.monotonic()
    assert len(current()['report']['rows'])==50
    return time.monotonic()-start
seconds=int(os.getenv('DP_CLEANING_SECONDS','0'))
start=time.monotonic()
times=[]
with ThreadPoolExecutor(20) as pool:
    while True:
        times.extend(pool.map(timed,range(20)))
        if time.monotonic()-start>=seconds: break
        time.sleep(2)
print('DP-02-008 AC38 elapsed %.1fs, 20 concurrent, %d requests, P95 %.4fs'%(time.monotonic()-start,len(times),sorted(times)[int(.95*len(times))-1]),flush=True)
if seconds or os.getenv('DP_CLEANING_VOLUME')=='1':
    save(observations(10000,'CLEAN-DEMO-01'))
    assert check()['report']['passed']==10000
    print('PASS DP-02-008 10000 cleaning signals')

    call('save',dict(version_id=vid,source_id='CLEAN-DEMO-02',lines=[snapshot]),current()['rev'])
db.execute("DELETE FROM planning.cleaning_observation WHERE source_id='CLEAN-DEMO-01' AND sku_code='LOAD'")
# Workflow and transaction boundaries on a small candidate.
save([snapshot])
db.execute("DELETE FROM planning.cleaning_observation WHERE source_id='CLEAN-DEMO-02' AND sku_code='LOAD'")
v=check()
def submit(v):
    return call('submit',dict(version_id=vid,report_id=v['report_id']),v['rev'])['task']
def act(op,task,actor,expected=200,**opts):
    return call(op,dict(version_id=vid,task_id=task['id'],task_rev=task['rev'],report_id=v['report_id'],**opts),
                v['rev'],actor,expected)
task=submit(v)
act('tasks/claim',task,'editor',403)
with ThreadPoolExecutor(2) as pool:
    codes=list(pool.map(lambda actor:act('tasks/claim',task,actor,None),['reviewer','reviewer2']))
assert sorted(codes)==[200,409]
task=current()['task']
owner=task['owner']
other='reviewer2' if owner=='reviewer' else 'reviewer'
db.execute("UPDATE planning.version_task SET remind='2026-01-01T00:00:00Z' WHERE version_id=%s",(vid,))
time.sleep(1.6)
assert db.execute('SELECT count(*) FROM dp.sale_notice WHERE task=%s',(task['id'],)).fetchone()[0]==1
access="UPDATE dp.sale_access SET metrics=%s WHERE region='cleaning:CN-E' AND model='MBG-DEMO' AND actor=%s"
try:
    db.execute(access,(False,owner))
    reassigned=act('tasks/transfer',task,other,recipient=other,note='模拟调岗')['task']
    assert task['due']==reassigned['due']
finally:
    db.execute(access,(True,owner))
act('decision',reassigned,other,decision='return',note='核对缺货证据')
act('decision',reassigned,other,409,decision='confirm')
print('PASS DP-02-008 AC21-25 claim race, duties, transfer, reminder and obsolete task')
save([snapshot])
v=check()
task=act('tasks/claim',submit(v),'reviewer')['task']
try:
    db.execute("UPDATE dp.source_registry SET active=false WHERE id='CLEAN-DEMO-01'")
    assert act('decision',task,'reviewer',409,decision='confirm')['detail']['code']=='E105'
    assert current()['state']=='REVIEW'
finally:
    db.execute("UPDATE dp.source_registry SET active=true WHERE id='CLEAN-DEMO-01'")
# A changed comparable day invalidates the evidence bound at review.
path_sql="UPDATE planning.cleaning_observation SET raw_qty=%s WHERE source_id='CLEAN-DEMO-01' AND actual_ref='C2'"
try:
    db.execute(path_sql,(21,))
    assert act('decision',task,'reviewer',409,decision='confirm')['detail']['code']=='E105'
    assert current()['state']=='REVIEW'
finally:
    db.execute(path_sql,(20,))
print('PASS DP-02-008 AC13 changed comparable day invalidates reviewed evidence')
# An isolated constraint fails after the first publish write. Rollback must include version and event.
db.execute("ALTER TABLE dp.sale_delivery ADD CONSTRAINT cleaning_test_stop CHECK(target<>'DP-04-001') NOT VALID")
try:
    assert act('decision',task,'reviewer',None,decision='confirm')==500
    assert current()['state']=='REVIEW'
    assert not db.execute("SELECT 1 FROM dp.sale_event WHERE version_id=%s",(vid,)).fetchone()
finally:
    db.execute("ALTER TABLE dp.sale_delivery DROP CONSTRAINT cleaning_test_stop")
act('decision',task,'reviewer',decision='confirm')
prior=current()
print('PASS DP-02-008 AC12/28 source revocation, rollback, replay')
def ack(version):
    event=version['event']
    target=next(t for t in event['targets'] if t['target']=='DP-04-001')
    return call('demo/receipt',dict(version_id=version['id'],event_id=event['id'],target=target['target'],
        payload_digest=target['payload_digest'],release_id=target['release_id'],outcome='acked'),1,'publisher')
late.update(source_ref='S6',change_seq=6,x03='22')
created=call('save',dict(source_id='CLEAN-DEMO-02',lines=[late],incremental=True),prior['event']['generation']+1)
vid=created['version_id']
query='&version_id='+vid
v=check()
diff=call('reports/02',query=query)['rows'][0]
assert diff['previous']=='20' and diff['result_value']=='22'
task=act('tasks/claim',submit(v),'reviewer')['task']
act('decision',task,'reviewer',decision='confirm')
published=call('training-series',query=query)['rows'][0]
assert published['upstream']=='LINK-DEMO-02' and published['raw_qty']=='0' and published['result_value']=='22'
assert published['repaired'] and published['sample_refs']==['C4','C3','C2','C1']
assert ack(current())['applied'] and not ack(prior)['applied']
assert call('training-series',query=query)['consumer_generation']==prior['event']['generation']+1
assert call('training-series',query='&version_id='+prior['id']+'&historical=true')['rows'][0]['result_value']=='20'
print('PASS DP-02-008 AC06/13/14/30/40 late restatement 20 -> 22, historical receipt cannot regress latest generation')
created=call('save',dict(source_id='CLEAN-DEMO-02',lines=[snapshot]),current()['event']['generation']+1)
vid=created['version_id']
query='&version_id='+vid
assert check()['report']['rows'][0]['code']=='E103'
print('PASS DP-02-008 AC15/IT01 cross-region isolation and stale full revision blocked')
db.close()
