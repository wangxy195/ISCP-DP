"""Integration checks for the running local workbench. Creates a synthetic review."""
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import json

def call(path, actor='editor', body=None, status=200):
    req=Request('http://127.0.0.1:15173/api/dp/v1/'+path,
                data=None if body is None else json.dumps(body).encode(),
                headers={'X-Demo-Actor':actor,'Content-Type':'application/json'})
    try:
        response=urlopen(req,timeout=15)
    except HTTPError as error:
        response=error
    with response:
        content=response.read()
        assert response.status==status,(path,response.status,content[:150])
        return json.loads(content) if content else None

model='MBG-DEMO'
scope='scope_id='+model
assert model in call('product-scopes')['items']
version=call('versions?'+scope)['items'][0]
call('versions?scope_id=PRIVATE',status=404)
assert call(f"versions/{version['id']}/tree?{scope}&as_of=2027-04-01&q=K01")['items']
for code in ['01002','01003','01004','01005','01007','01008','01009','01011','01012','01013','02001','09001','09005','10005']:
    base='features/dp'+code+'/'
    assert 'CN-E' in call(base+'regions?'+scope)
    assert call(base+'records?'+scope+'&region=CN-E')['sources'],code
    call(base+'regions?'+scope,'noaccess',status=404)
print('PASS DP-01-001 product version and tree, 14 region grants, restrictions and PostgreSQL sources')
def review(actor,action,status=200,**params):
    return call('demo/reviews',actor,dict(model=model,action=action,**params),status)
row=review('editor','submit')
params=dict(id=row['id'],rev=row['rev'])
review('editor','approve',403,**params)
assert review('reviewer','approve',**params)['rev']==2
review('reviewer','approve',409,**params)
assert review('publisher','publish',id=row['id'],rev=2)['rev']==3
print('PASS review, separation of duties, conflict, publish',row['id'])
