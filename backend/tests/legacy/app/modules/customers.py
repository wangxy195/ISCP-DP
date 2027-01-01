"""DP-01-004. Resolve sold-to paths at target date and count child quantities only."""
from datetime import date
from decimal import Decimal, localcontext
import re
from pydantic import AliasChoices, ConfigDict, Field
from app.modules.mapping import Data

PREFIX = 'customer:'


class CustomerLine(Data):
    model_config = ConfigDict(str_max_length=128, coerce_numbers_to_str=True)
    source_ref: str = Field('',max_length=64)
    business_date: str = ''
    sold_to_id: str = Field('',max_length=64,validation_alias=AliasChoices('sold_to_id','k01'))
    group_key: str = Field('',max_length=64,validation_alias=AliasChoices('group_key','k02'))
    period: str = Field('',max_length=64,validation_alias=AliasChoices('period','k03'))
    group_id: str = Field('',validation_alias=AliasChoices('group_id','x01'))
    child_a: str = Field('',validation_alias=AliasChoices('child_a','x02'))
    child_b: str = Field('',validation_alias=AliasChoices('child_b','x03'))
    group_target: str = ''
    unit: str = '台'


def project(row,allowed):
    """A restricted reader only sees authorized child facts from a confirmed batch."""
    if allowed is None:
        return row
    children = [x for x in row['children'] if x['id'] in allowed]
    if not children:
        return None
    safe = {k:row[k] for k in ('sold_to_id','group_id','period','day','unit','source_ref','source_id',
                              'snapshot','path')}
    return dict(**safe,code='',field='',reason='',rule='R03',children=children,coverage=len(children),partial=True,
                result_value=number(sum(Decimal(x['quantity']) for x in children)))


def number(value):
    return format(value.normalize(),'f') if value else '0'


def reject(row,code,field,reason):
    row.update(code=code,error_id='DP-01-004.'+code,field=field,reason=reason,
               result_value='未核实',coverage=None,children=[])


def resolve(row,line,source):
    raw = row['raw']
    missing = next((k for k in ('source_ref','business_date','sold_to_id','group_key','period',
                                 'group_id','child_a','child_b') if not raw[k]),None)
    if missing:
        return reject(row,'E102',missing,'请补齐来源、业务键及两项子户量')
    day = row['day']
    try:
        if date.fromisoformat(day).isoformat()!=day:
            raise ValueError
    except ValueError:
        return reject(row,'E109','business_date','目标日须为 YYYY-MM-DD')
    if row['period']!=day[:7]:
        return reject(row,'E109','period','期间与目标日不匹配')
    cfg = source['config']
    if line.unit!=cfg['unit']:
        return reject(row,'E109','unit','来源计量单位不一致')
    for field in ('child_a','child_b','group_target'):
        if field=='group_target' and not raw[field]:
            continue
        if not re.fullmatch(r'[0-9]{1,18}(?:\.[0-9]{1,8})?',raw[field]):
            return reject(row,'E109',field,'请输入非负数量，小数不超过八位')
    sold = row['sold_to_id']
    paths = [seg for seg in cfg['sold_to'].get(sold,[]) if seg[0]<=day<seg[1]]
    row['matches']=paths
    if not paths:
        return reject(row,'E104','sold_to_id','目标日无有效售达方路径')
    groups={p[2] for p in paths}|{line.group_id}
    if line.group_key!='DEMO2':
        groups.add(line.group_key)
    if len(groups)>1:
        row.update(cross_group=True,groups=sorted(groups))
        return reject(row,'E103','group_id','售达方跨集团冲突，请核对目标日和集团')
    ids=cfg['children'].get(sold,[])
    if len(paths)!=1 or len(ids)!=2 or len(set(ids))!=2:
        return reject(row,'E104','sold_to_id','路径重叠或子户未唯一配置')
    row.update(path=paths[0],children=[dict(id=child,quantity=number(Decimal(q)))
               for child,q in zip(ids,(line.child_a,line.child_b))],coverage=2,
               result_value=number(Decimal(line.child_a)+Decimal(line.child_b)))
    if line.group_target:
        row.update(rule='R04',group_target=number(Decimal(line.group_target)),
                   warning='W201',reason='集团目标仅作对照，已排除父行')


def evaluate(source,lines):
    rows,refs,keys,seen = [],{},{},set()
    for n,line in enumerate(lines,2):
        raw = line.model_dump()
        signature = tuple(raw.values())
        if line.source_ref and signature in seen:
            continue
        seen.add(signature)
        sold = '001' if line.sold_to_id=='DEMO1' else line.sold_to_id
        period = line.business_date[:7] if line.period=='DEMO3' else line.period
        row = dict(row=n,source_ref=line.source_ref,raw=raw,sold_to_id=sold,group_id=line.group_id,
                   period=period,day=line.business_date,unit=line.unit,source_id=source['id'],
                   snapshot=source['snapshot_id'],source_hash=source['hash'],upstream=source['upstream']['id'],
                   channel_id=source['config']['channel'],rule='R03',rule_set='DEMO-01',
                   cross_group=False,code='',field='',reason='',group_target=None)
        rows.append(row)
        resolve(row,line,source)
        if line.source_ref:
            refs.setdefault(line.source_ref,[]).append(row)
        if row['code'] in ('','E103'):
            keys.setdefault((sold,period),[]).append(row)
    by_child = {}
    for row in rows:
        for child in row['children']:
            by_child.setdefault((child['id'],row['period']),[]).append(row)
    for field,index in [('customer_id',by_child),('sold_to_id',keys),('source_ref',refs)]:
        for group in index.values():
            if len(group)<2:
                continue
            ids = sorted({r['group_id'] for r in group})
            cross = field!='source_ref' and len(ids)>1
            for row in group:
                if cross:
                    row.update(cross_group=True,groups=ids[:10])
                row.update(conflict=[r['row'] for r in group[:10]],conflict_count=len(group))
                reject(row,'E103',field,'同期间售达方跨集团冲突' if cross else '同键异值，保留来源待核对')
    rows.sort(key=lambda r:(r['period'],r['sold_to_id'],r['row']))
    bad = sum(bool(r['code']) for r in rows)
    return dict(rows=rows,checked=len(rows),passed=len(rows)-bad,errors=bad,
                duplicates=len(lines)-len(rows),source_hash=source['hash'],rule_set='DEMO-01',
                rate=round(100*(len(rows)-bad)/len(rows),2) if rows else None)


def difference(rows,prior):
    old = {(r['sold_to_id'],r['group_id'],r['period']):r for r in prior}
    for row in rows:
        previous=old.get((row['sold_to_id'],row['group_id'],row['period']))
        row['previous']=previous['result_value'] if previous else None
    verified = rows and all(not r['code'] or r['cross_group'] for r in rows)
    conflicts = {(r['sold_to_id'],r['period']) for r in rows if r['cross_group']}
    return dict(rows=rows,total=len(rows),conflicts=len(conflicts) if verified else None)


def nodes(rows):
    # One contribution per child. No parent quantity or comparison target.
    return [dict(sold_to_id=row['sold_to_id'],group_id=row['group_id'],period=row['period'],
                 day=row['day'],unit=row['unit'],source_ref=row['source_ref'],channel_id=row['channel_id'],
                 customer_id=child['id'],quantity=child['quantity'])
            for row in rows for child in row['children']]


def rollup(rows):
    """Compute group totals before pagination, after authorization and filtering."""
    groups = {}
    for row in rows:
        key = (row['group_id'],row['period'],row['unit'])
        bucket = groups.setdefault(key,dict(group_id=key[0],period=key[1],unit=key[2],values={},valid=True))
        if row['code']:
            bucket['valid']=False
        for child in row['children']:
            bucket['values'][child['id']] = Decimal(child['quantity'])
    result = []
    for bucket in groups.values():
        amounts = bucket.pop('values')
        valid = bucket.pop('valid')
        with localcontext() as ctx:
            ctx.prec = 36
            result.append(dict(**bucket,coverage=len(amounts) if valid else None,
                               quantity=number(sum(amounts.values())) if valid else None))
    return result
