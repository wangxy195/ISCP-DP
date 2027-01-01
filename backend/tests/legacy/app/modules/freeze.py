"""DP-01-008. Compute a frozen transition matrix from a scoped cycle and role snapshot."""
from datetime import date,datetime
import re
from pydantic import AliasChoices,ConfigDict,Field
from app.modules.mapping import Data

PREFIX='freeze:'
FIELDS=('source_ref day version_type bucket role applicant ordinal frozen first_open freeze_band result_value '
        'restricted reason actions exception unit batch segment snapshot source_id').split()


class FreezeLine(Data):
    model_config=ConfigDict(str_max_length=64)
    source_ref:str=''
    business_date:str=''
    version_type:str=Field('',validation_alias=AliasChoices('version_type','k01'))
    bucket:str=Field('',validation_alias=AliasChoices('bucket','k02'))
    role:str=Field('',validation_alias=AliasChoices('role','k03'))
    ordinal:str=Field('',coerce_numbers_to_str=True,validation_alias=AliasChoices('ordinal','x01'))
    frozen:str=Field('',coerce_numbers_to_str=True,validation_alias=AliasChoices('frozen','x02'))
    applicant:str=Field('',validation_alias=AliasChoices('applicant','x03'))
    object_id:str=''
    quantity:str=Field('',coerce_numbers_to_str=True)
    expires_at:str=''


def normalized(raw):
    return {k:alias if raw[k]==demo else raw[k] for k,demo,alias in
            [('version_type','DEMO1','工作版'),('bucket','DEMO2','B03'),('role','DEMO3','销售')]}


def matches(row,version_type,bucket,role):
    return all(not val or row[k]==val for k,val in [('version_type',version_type),('bucket',bucket),('role',role)])


def reject(row,code,field,reason):
    row.update(error_id='DP-01-008.'+code,code=code,field=field,reason=reason,result_value='未核实',actions=[])


def resolve(row,source):
    raw=row['raw']
    cfg=source['config']
    missing=next((k for k in ('source_ref','business_date','version_type','bucket','role','ordinal','frozen','applicant') if not raw[k]),None)
    if missing:
        return reject(row,'E102',missing,'补齐来源、业务键与冻结参数')
    try:
        if date.fromisoformat(row['day']).isoformat()!=row['day']:
            raise ValueError
    except ValueError:
        return reject(row,'E109','business_date','业务日无效')
    segments=[s for s in source['upstream']['config']['segments'] if s['start']<=row['day']<s['end']]
    if len(segments)!=1 or segments[0]['id'] not in cfg['first']:
        return reject(row,'E104','business_date','缺少唯一有效的周期及首开放桶')
    first=cfg['first'][segments[0]['id']]
    row.update(first_open=f'B{first:02}',segment=segments[0]['id'],unit=cfg['unit'],batch=cfg['batch'])
    if row['version_type'] not in ('工作版','已确认','发布版'):
        return reject(row,'E109','version_type','未知版本状态')
    if row['role'] not in cfg['roles'] or raw['applicant']!=row['role']:
        return reject(row,'E101','applicant','申请人与授权角色不匹配')
    for field,minimum in [('ordinal',1),('frozen',0)]:
        if not re.fullmatch('0|[1-9][0-9]*',raw[field]) or not minimum<=int(raw[field])<=cfg['last']-first+1:
            return reject(row,'E109',field,'桶序从 1 开始，冻结桶数可为 0，均不得超过开放范围')
    n,count=int(raw['ordinal']),int(raw['frozen'])
    if row['bucket']!=f'B{first+n-1:02}':
        return reject(row,'E109','bucket','目标桶与首开放桶推算的桶序不一致')
    band='冻结' if n<=count else '半冻结' if n==count+1 else '自由'
    row.update(freeze_band=band,ordinal=n,frozen=count,applicant=raw['applicant'],exception=None,
               restricted=band!='自由',result_value='只读',actions=[])
    writable=bool(cfg['roles'][row['role']])
    if row['version_type']!='工作版':
        row.update(rule='R04',reason='已确认或发布的预测只读，修订须派生新工作版',actions=['derive'] if writable else [])
    elif not writable:
        row.update(reason='角色无编辑权')
    elif band=='冻结':
        row.update(reason='目标桶位于冻结窗口内')
    elif band=='半冻结':
        row.update(reason='半冻结须限定对象、数量和到期时间，经独立复核后生效')
    else:
        row.update(result_value='可编辑',reason='工作版自由桶且角色有编辑权',actions=['edit'])
    if any(raw[k] for k in ('object_id','quantity','expires_at')):
        if not writable or band!='半冻结' or row['version_type']!='工作版':
            return reject(row,'E109','object_id','仅半冻结工作版可申请例外')
        if raw['object_id']!=cfg['unit']:
            return reject(row,'E109','object_id','例外对象必须为当前提报单元')
        if not re.fullmatch('[1-9][0-9]{0,8}',raw['quantity']):
            return reject(row,'E109','quantity','例外数量须为正整数，最多九位')
        try:
            if not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d{1,6})?)?(Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)',raw['expires_at']):
                raise ValueError
            expiry=datetime.fromisoformat(raw['expires_at'])
            if not expiry.tzinfo or not source['instant']<expiry<=source['expires']:
                raise ValueError
        except (ValueError,OverflowError):
            return reject(row,'E109','expires_at','到期时间须带时区、晚于当前时间且不超过来源有效期')
        row.update(exception=dict(object_id=raw['object_id'],quantity=int(raw['quantity']),expires_at=expiry.isoformat()),
                   actions=['limited_edit'],result_value='限额编辑')


def evaluate(source,lines):
    rows,seen,refs,cells,windows=[],set(),{},{},{}
    for n,line in enumerate(lines,2):
        raw=line.model_dump()
        sig=tuple(raw.values())
        if line.source_ref and sig in seen:
            continue
        seen.add(sig)
        row=dict(raw=raw,row=n,source_ref=line.source_ref,day=line.business_date,
                 **normalized(raw),rule='R03',rule_set='DEMO-01',code='',field='',reason='',
                 source_id=source['id'],snapshot=source['upstream']['id'],source_hash=source['hash'])
        resolve(row,source)
        rows.append(row)
        if line.source_ref:
            refs.setdefault(line.source_ref,[]).append(row)
        if not row['code']:
            cells.setdefault(key(row),[]).append(row)
            windows.setdefault((row['version_type'],row['role']),[]).append(row)
    for group in windows.values():
        if len({(r['segment'],r['frozen']) for r in group})>1:
            for row in group:
                row.update(conflict=[r['row'] for r in group[:10]],conflict_count=len(group))
                reject(row,'E103','frozen','同一版本类型和角色不得混用周期截面或冻结桶数')
    for field,index in [('bucket',cells),('source_ref',refs)]:
        for group in index.values():
            if len(group)>1:
                for row in group:
                    row.update(conflict=[r['row'] for r in group[:10]],conflict_count=len(group))
                    reject(row,'E103',field,'同版来源或冻结单元冲突')
    rows.sort(key=lambda r:(key(r),r['row']))
    bad=sum(bool(r['code']) for r in rows)
    return dict(rows=rows,checked=len(rows),passed=len(rows)-bad,errors=bad,duplicates=len(lines)-len(rows),
                source_hash=source['hash'],rule_set='DEMO-01',
                rate=round(100*(len(rows)-bad)/len(rows),2) if rows else None)


def key(r):
    return r['version_type'],r['bucket'],r['role']


def difference(rows,prior,restricted_only):
    old={key(r):r for r in prior}
    for row in rows:
        row.update(previous=old.get(key(row),{}).get('result_value'))
    count=sum(r['restricted'] for r in rows) if rows and not any(r['code'] for r in rows) else None
    if restricted_only:
        rows=[r for r in rows if not r['code'] and r['restricted']]
    return dict(rows=rows,total=len(rows),restricted_count=count)


def expired(row,now):
    return row.get('exception') and datetime.fromisoformat(row['exception']['expires_at'])<=now


def current(row,now):
    if expired(row,now):
        return {**row,'actions':[],'result_value':'只读','reason':'半冻结申请已到期'}
    return row


def impact(rows,prior):
    before={key(r):r for r in prior}
    after={key(r):r for r in rows if not r['code']}
    affected=set()
    for k in before.keys()|after.keys():
        old,new=before.get(k),after.get(k)
        if old and new and all(old[f]==new[f] for f in FIELDS) and old['source_hash']==new['source_hash']:
            continue
        for r in (old,new):
            if r:
                affected.add((r['unit'],r['batch']))
    return [dict(unit=u,batch=b) for u,b in sorted(affected)]
