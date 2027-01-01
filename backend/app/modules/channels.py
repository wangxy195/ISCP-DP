"""DP-01-003 channel attribution in a frozen region and channel master."""
from datetime import date
from uuid import UUID
from app.modules.imports import digest
from pydantic import Field,AliasChoices,ConfigDict
from app.modules.mapping import Data

PREFIX='channel:'


class ChannelLine(Data):
    model_config=ConfigDict(str_max_length=128,allow_inf_nan=False)
    source_ref:str=Field('',max_length=64)
    business_date:str=''
    transaction_line:str=Field('',max_length=64,validation_alias=AliasChoices('transaction_line','k01'))
    channel_key:str=Field('',max_length=64,validation_alias=AliasChoices('channel_key','k02'))
    day_key:str=Field('',max_length=64,validation_alias=AliasChoices('day_key','k03'))
    store_id:str=Field('',validation_alias=AliasChoices('store_id','x01'))
    transaction_type:str=Field('',validation_alias=AliasChoices('transaction_type','x02'))
    channel_id:str=Field('',validation_alias=AliasChoices('channel_id','x03'))
    ticket_id:str=''
    original_line:str=''
    original_version:str=''


def originals(cur,source,lines):
    ids = set()
    for line in lines:
        if line.transaction_type=='退货':
            try:
                ids.add(UUID(line.original_version))
            except ValueError:
                continue
    if not ids:
        return {}
    cur.execute("""SELECT e.version_id,e.payload,c.evidence FROM dp.sale_event e
        JOIN dp.sale_check c ON c.version_id=e.version_id AND c.id=(e.payload->>'report_id')::uuid
        WHERE e.model=%s AND e.region=%s AND e.version_id=ANY(%s)""",
        (source['model'],source['region'],list(ids)))
    result = {}
    for record in cur:
        report = record['evidence']
        if digest(report)!=record['payload']['result_hash']:
            continue
        for row in report['rows']:
            if row['transaction_type']!='退货':
                result[(str(record['version_id']),row['transaction_line'])]=row
    return result


def reject(row,code,field,reason):
    row.update(code=code,field=field,reason=reason,error_id='DP-01-003.'+code,
               channel_id=None,path=None,result_value='未核实')


def resolve(row,line,source,prior,permit):
    day = line.business_date
    try:
        if date.fromisoformat(day).isoformat()!=day or line.day_key not in ('DEMO3',day):
            raise ValueError
    except ValueError:
        return reject(row,'E109','business_date','日期或日键不匹配')
    cfg = source['config']
    if line.transaction_type=='退货':
        row['basis']='原交易'
        original = prior.get((line.original_version,line.original_line))
        if not original or original['day']>day or original['store_id']!=line.store_id:
            return reject(row,'E104','original_line','请核对原交易、门店、日期和已确认版本')
        if line.transaction_line==line.original_line:
            return reject(row,'E103','transaction_line','退货行不能复用原交易行编码')
        row.update(original_version=line.original_version,original_line=line.original_line,
                   original_hash=original['source_hash'],original_snapshot=original['snapshot'],
                   original_source=original['source_id'],original_day=original['day'],
                   channel_id=original['channel_id'],result_value=original['result_value'],path=original['path'])
        return
    if line.transaction_type not in cfg['transaction_types']:
        return reject(row,'E104','transaction_type','交易类型不在当前主档')
    if line.original_line or line.original_version:
        return reject(row,'E104','transaction_type','仅退货可引用原交易')
    store = cfg['stores'].get(line.store_id)
    if store is None:
        return reject(row,'E104','store_id','门店不在当前主档')
    leaf = line.channel_id.upper()
    if leaf:
        row['basis']='交易明细'
    else:
        row['basis']='有效门店映射'
        hits = [seg for seg in store if seg[0]<=day<seg[1]]
        row['matches']=hits
        if len(hits)>1:
            row.update(rule='R04',warning='W201',manual=True)
            return reject(row,'E104','channel_id','同级渠道多重命中，转人工，不并记')
        if not hits:
            return reject(row,'E104','channel_id','无有效门店映射')
        leaf=hits[0][2]
    if leaf not in cfg['leaves'] or line.channel_key.upper() not in ('DEMO2',leaf):
        return reject(row,'E104','channel_id','非叶渠道或渠道键不匹配')
    label,upstream,parent = cfg['leaves'][leaf]
    permissions = permit(source['upstream']['config'],'*',upstream,day)
    if len(permissions)!=1 or not permissions[0]['allow']:
        return reject(row,'E104','channel_id','区域渠道许可缺失、禁用或重叠')
    row.update(channel_id=leaf,result_value=label,path=['全部渠道',parent,leaf],permit=permissions[0])


def evaluate(cur,source,lines,permit):
    prior = originals(cur,source,lines)
    rows,refs,transactions,seen = [],{},{},set()
    for n,line in enumerate(lines,2):
        raw = line.model_dump()
        signature=tuple(raw.values())
        if line.source_ref and signature in seen:
            continue
        seen.add(signature)
        ticket=line.ticket_id or line.transaction_line
        row=dict(row=n,source_ref=line.source_ref,raw=raw,rule='R03',field='',reason='',code='',
                 ticket_id=ticket,transaction_line=line.transaction_line,day=line.business_date,
                 transaction_type=line.transaction_type,store_id=line.store_id,source_id=source['id'],
                 region=source['upstream']['region'],snapshot=source['snapshot_id'],rule_set='DEMO-01',
                 upstream=source['upstream']['id'],source_hash=source['hash'])
        rows.append(row)
        missing=next((k for k in ('source_ref','business_date','transaction_line','channel_key','day_key',
                                   'store_id','transaction_type') if not raw[k]),None)
        if line.source_ref:
            refs.setdefault(line.source_ref,[]).append(row)
        if missing:
            reject(row,'E102',missing,'补齐来源或业务键')
            continue
        transactions.setdefault(line.transaction_line,[]).append(row)
        resolve(row,line,source,prior,permit)
    for field,groups in [('transaction_line',transactions),('source_ref',refs)]:
        for group in groups.values():
            if len(group)<2:
                continue
            conflict=[r['row'] for r in group[:10]]
            for row in group:
                row.update(conflict=conflict,conflict_count=len(group))
                reject(row,'E103',field,'同键异值，原始行保留待核对')
    rows.sort(key=lambda x:(x['day'],x['transaction_line'],x['row']))
    bad=sum(bool(r['code']) for r in rows)
    return dict(rows=rows,checked=len(rows),errors=bad,passed=len(rows)-bad,
                duplicates=len(lines)-len(rows),source_hash=source['hash'],rule_set='DEMO-01',
                rate=round(100*(len(rows)-bad)/len(rows),2) if rows else None)


def difference(rows,prior):
    old = {r['transaction_line']:r for r in prior}
    for row in rows:
        previous = old.get(row['transaction_line'])
        if previous and previous['day']!=row['day']:
            previous=None
        row['previous']=previous['result_value'] if previous else None
        row['previous_source']=previous['source_id'] if previous else None
    verified = rows and all(r['ticket_id'] and r['code'] not in ('E102','E109') for r in rows)
    count=len({r['ticket_id'] for r in rows if not r['channel_id']}) if verified else None
    return dict(rows=rows,total=len(rows),unassigned=count)


# Only confirmed leaf results are exposed by the DP-13-001 subscription.
PATH_FIELDS = ('transaction_line','day','channel_id','path','source_ref','source_id',
               'transaction_type','original_version','original_line','original_source')


def paths(rows):
    return [{k:row.get(k) for k in PATH_FIELDS} for row in rows]
