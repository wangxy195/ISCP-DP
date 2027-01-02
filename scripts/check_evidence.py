"""Exercise Java feature boundaries on the isolated database."""
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import json
from uuid import uuid4

def expect(code, path, status, actor='editor', method='GET', region='CN-E'):
    request = Request(f'http://127.0.0.1:18084/api/dp/v1/features/dp{code}/{path}'
                      f'?scope_id=MBG-DEMO&region={region}&version_id={uuid4()}',
                      headers={'X-Demo-Actor':actor}, method=method)
    try:
        response = urlopen(request, timeout=10)
    except HTTPError as err:
        response = err
    with response:
        assert response.status == status, (code, path, response.status)
        return json.load(response)

for code in ['01002','01003','01004','01005','01007','01008','01009','01011','01012','01013','02001','02004','02005','02006','02007','02008','02009','02010','03001','03002','15001','15002','09001','09005','10005']:
    assert 'CN-E' in expect(code,'regions',200)
    expect(code,'history',404)
    expect(code,'records/S01',404,region='audit:CN-E')
    expect(code,'checks/'+str(uuid4()),404)
    expect(code,'history',404,actor='noaccess')
for method in ['POST','PUT','PATCH','DELETE']:
    assert expect('09005','history',403,method=method)['detail']['rule']=='R04'
assert expect('01004','checks/'+str(uuid4()),403,actor='manager')['detail']['error_id']=='DP-01-004.E101'
print('PASS Java S02/S03 25 scopes, evidence isolation, DP-01-004 limited access and DP-09-005 read-only audit')
