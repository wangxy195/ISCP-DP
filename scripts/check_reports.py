"""DP-01-001 T10. Run on the isolated database before starting the compatibility server."""
import hashlib
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError

def call(path, body=None, actor='editor', status=200):
    req=Request('http://127.0.0.1:18084/api/dp/v1/'+path+'?scope_id=MBG-DEMO',
                data=None if body is None else json.dumps(body).encode(),
                headers={'X-Demo-Actor':actor,'Content-Type':'application/json'})
    try:
        response=urlopen(req, timeout=15)
    except HTTPError as error:
        response=error
    with response:
        data=response.read()
        assert response.status==status,(path,response.status,data[:200])
        return data if 'text/csv' in response.headers.get('content-type','') else json.loads(data)

versions={row['version_code']:row['id'] for row in call('reports/history')['versions']}
params=dict(base_id=versions['V07'],candidate_id=versions['V08'])
for actor in ['editor','auditor']:
    movement=call('reports/movement',params,actor)
    if actor=='editor':
        assert movement['original']==movement['current']==150 and movement['moved']==120
    else:
        assert 'qty' not in str(movement) and 'flows' not in movement
        call('exports',dict(report_id=movement['report_id'],fields=['qty']),actor,403)
    export=call('exports',dict(report_id=movement['report_id']),actor,202)
    path='exports/'+export['id']
    assert call(path,actor=actor)['checksum']==export['checksum']
    data=call(path+'/download',actor=actor)
    assert hashlib.sha256(data).hexdigest()==export['checksum']
    assert (b'qty' in data)==(actor=='editor')
    call(path+'/download',actor='reviewer',status=403)
print('PASS DP-01-001 Java T10 D04 150, moved 120, masked CSV, checksum and export isolation')
