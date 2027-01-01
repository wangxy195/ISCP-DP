"""DP-10-005. Reconcile the independent expected inventory and effective mappings."""
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from uuid import uuid4
from pydantic import AliasChoices, ConfigDict, Field
from app.modules.mapping import Data

PREFIX='quality:'
FIELDS=('source_ref day master_version object_id validity expected_count validity_count missing_count '
        'multiple_count result_value blocked owner source_id master_snapshot cutoff tickets').split()


class QualityLine(Data):
    model_config=ConfigDict(str_max_length=64)
    source_ref:str=''
    business_date:str=''
    master_version:str=Field('',validation_alias=AliasChoices('master_version','k01'))
    object_id:str=Field('',validation_alias=AliasChoices('object_id','k02'))
    validity:str=Field('',validation_alias=AliasChoices('validity','k03'))
    expected:str=Field('',validation_alias=AliasChoices('expected','x01'))
    unique_valid:str=Field('',validation_alias=AliasChoices('unique_valid','x02'))
    missing:str=Field('',validation_alias=AliasChoices('missing','x03'))


def normalized(raw):
    return {k:value if raw[k]==alias else raw[k] for k,alias,value in
            [('master_version','DEMO1','V08'),('object_id','DEMO2','PLAN'),('validity','DEMO3','APR')]}


def matches(row,master_version,object_id,validity):
    return all(not val or row[k]==val for k,val in
               [('master_version',master_version),('object_id',object_id),('validity',validity)])


def visible(cfg):
    cutoff=datetime.fromisoformat(cfg['cutoff'])
    return [p for p in cfg['paths'] if datetime.fromisoformat(p['at'])<=cutoff]


def reject(row,code,field,reason):
    row.update(code=code,error_id='DP-10-005.'+code,field=field,reason=reason,blocked=True,result_value=None)


def resolve(row,source,index):
    cfg=source['config']
    raw=row['raw']
    for k,val in raw.items():
        if not val.strip():
            return reject(row,'E102',k,'请补齐来源、业务键与核对数量')
    for k,expected in [('master_version',source['version_code']),('day',cfg['day']),('validity',cfg['window'])]:
        if row[k]!=expected:
            return reject(row,'E104',k,'主数据版本或有效期不匹配')
    if row['object_id'] not in cfg['expected']:
        return reject(row,'E104','object_id','对象不在授权清单内')
    keys=list(dict.fromkeys(cfg['expected'][row['object_id']]))
    if not keys:
        row.update(rule='R04')
        return reject(row,'E104','expected','应覆盖清单为空，未检查，阻断发布')
    missing=[k for k in keys if not index.get(k)]
    multiple={k:sorted(index[k]) for k in keys if len(index.get(k,()))>1}
    unique=len(keys)-len(missing)-len(multiple)
    row.update(expected_count=len(keys),validity_count=unique,missing_count=len(missing),
               multiple_count=len(multiple),missing_keys=missing,multiple_keys=multiple,
               paths={k:sorted(index[k]) for k in keys if index.get(k)},
               blocked=bool(missing or multiple),owner=cfg['owner'])
    for k,n in [('expected',len(keys)),('unique_valid',unique),('missing',len(missing))]:
        if not raw[k].isascii() or not raw[k].isdigit() or int(raw[k])!=n:
            return reject(row,'E104',k,'输入数量与独立清单核算结果不符')
    row['result_value']=str((Decimal(unique)/len(keys)).quantize(Decimal('0.00000001')).normalize())
    if row['blocked']:
        row['reason']='缺失或多归属，阻断发布，退交共享主数据责任方'


def evaluate(source,lines):
    cfg=source['config']
    index=defaultdict(set)
    for p in visible(cfg):
        if p['start']<=cfg['day']<p['end']:
            index[p['key']].add(p['path'])
    rows,seen,refs,keys=[],set(),defaultdict(list),defaultdict(list)
    for n,line in enumerate(lines,2):
        raw=line.model_dump()
        sig=tuple(raw.values())
        if line.source_ref and sig in seen:
            continue
        seen.add(sig)
        row=dict(row=n,raw=raw,day=line.business_date,source_ref=line.source_ref,source_id=source['id'],
                 master_snapshot=str(source['snapshot_id']),cutoff=cfg['cutoff'],rule_set='DEMO-01',
                 rule='R03',code='',field='',reason='',tickets=[],**normalized(raw))
        resolve(row,source,index)
        rows.append(row)
        if line.source_ref:
            refs[line.source_ref].append(row)
            if all(normalized(raw).values()):
                keys[tuple(normalized(raw).values())].append(row)
    for field,groups in [('source_ref',refs),('object_id',keys)]:
        for group in groups.values():
            if len(group)>1:
                conflict=[r['row'] for r in group[:10]]
                for row in group:
                    row['conflict']=conflict
                    reject(row,'E103',field,'同键异值或重复业务对象')
    bad=sum(bool(r['code']) for r in rows)
    return dict(rows=rows,errors=bad,passed=len(rows)-bad,checked=len(rows),duplicates=len(lines)-len(rows),
                source_hash=source['hash'],rule_set='DEMO-01',blocked=not rows or any(r['blocked'] for r in rows),
                rate=round(100*(len(rows)-bad)/len(rows),2) if rows else None)


def observe(cur,v,report,check_id):
    if report['errors'] or not report['checked']:
        return
    for row in report['rows']:
        for kind,affected in [('MISSING',row['missing_keys']),('MULTIPLE',row['multiple_keys'])]:
            # One correction task per group and issue type, with the affected keys on each observation.
            key='|'.join([row['master_version'],row['object_id'],row['validity'],row['day'],kind])
            scope=(v['model'],v['region'],key)
            cur.execute("""SELECT id,closed,prior_id FROM dp.master_ticket WHERE model=%s AND region=%s
                           AND issue_key=%s ORDER BY opened DESC LIMIT 1 FOR UPDATE""",scope)
            old=cur.fetchone()
            if not old or old['closed']:
                if not affected:
                    continue
                prior=old['id'] if old else None
                tid=uuid4()
                cur.execute("""INSERT INTO dp.master_ticket(model,region,issue_key,id,prior_id,owner_code)
                               VALUES(%s,%s,%s,%s,%s,%s)""",(*scope,tid,prior,row['owner']))
            else:
                tid,prior=old['id'],old['prior_id']
                if affected:
                    cur.execute("UPDATE dp.master_ticket SET last_seen=clock_timestamp() WHERE id=%s",(tid,))
                else:
                    cur.execute("UPDATE dp.master_ticket SET closed=clock_timestamp() WHERE id=%s",(tid,))
            status='OPEN' if affected else 'RETEST_OK'
            cur.execute("INSERT INTO dp.master_observation(ticket_id,check_id,outcome) VALUES(%s,%s,%s)",
                        (tid,check_id,status))
            cur.execute("SELECT count(*) AS n FROM dp.master_observation WHERE ticket_id=%s",(tid,))
            row['tickets'].append(dict(id=str(tid),prior_id=str(prior) if prior else None,kind=kind,
                                       keys=list(affected),status=status,observations=cur.fetchone()['n']))


def difference(rows,only):
    count=sum(r['missing_count'] for r in rows) if rows and all(not r['code'] for r in rows) else None
    if only:
        rows=[r for r in rows if not r['code'] and r['missing_count']]
    return dict(rows=rows,total=len(rows),missing_count=count)


def output(rows):
    return [{k:r[k] for k in FIELDS} for r in rows]
