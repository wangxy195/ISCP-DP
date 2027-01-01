"""DP-09-001. Copy a cutoff-bound parent and compare independent leaf sets."""
from datetime import datetime
from decimal import Decimal
import re
from pydantic import AliasChoices,ConfigDict,Field
from app.modules.mapping import Data

PREFIX='comparison:'
FIELDS=('source_ref day parent_version range_id leaf_key base_qty derived_qty change_type result_value '
        'inherited fact_ref cutoff parameters master_snapshot source_id snapshot source_hash').split()


class ComparisonLine(Data):
    model_config=ConfigDict(str_max_length=64)
    source_ref:str=''
    business_date:str=''
    parent_version:str=Field('',validation_alias=AliasChoices('parent_version','k01'))
    range_id:str=Field('',validation_alias=AliasChoices('range_id','k02'))
    leaf_key:str=Field('',validation_alias=AliasChoices('leaf_key','k03'))
    base_qty:str=Field('',validation_alias=AliasChoices('base_qty','x01'))
    derived_qty:str=Field('',validation_alias=AliasChoices('derived_qty','x02'))
    relation:str=Field('',validation_alias=AliasChoices('relation','x03'))


def normalized(raw):
    return {k:alias if raw[k]==demo else raw[k] for k,demo,alias in
            [('parent_version','DEMO1','V01'),('range_id','DEMO2','EAST'),('leaf_key','DEMO3','K01')]}


def matches(row,parent_version,range_id,leaf_key):
    return all(not v or row[k]==v for k,v in [('parent_version',parent_version),('range_id',range_id),('leaf_key',leaf_key)])


def snapshot(source):
    cfg=source['config']
    cutoff=datetime.fromisoformat(cfg['cutoff'])
    facts={}
    for f in cfg['facts']:
        instant=datetime.fromisoformat(f['at'])
        old=facts.get(f['leaf'])
        if instant<=cutoff and (not old or instant>datetime.fromisoformat(old['at'])):
            facts[f['leaf']]=f
    return dict(parent_version=cfg['parent_version'],cutoff=cfg['cutoff'],parameters=cfg['parameters'],
                master_snapshot=str(source['snapshot_id']),source_id=source['id'],snapshot=source['upstream']['id'],
                source_hash=source['hash'],facts=facts)


def copies(source):
    cfg=source['config']
    return [ComparisonLine(source_ref='COPY-'+k,business_date=cfg['day'],parent_version=cfg['parent_version'],
                range_id=cfg['scope'],leaf_key=k,base_qty=f['quantity'],derived_qty=f['quantity'],relation='同一叶键')
            for k,f in sorted(snapshot(source)['facts'].items())]


def replace_snapshot(source,lines):
    """For a complete child snapshot, left-only parent keys are deletions."""
    supplied={normalized(x.model_dump())['leaf_key'] for x in lines}
    deleted=[x.model_copy(update=dict(derived_qty='',relation='删除'))
             for x in copies(source) if x.leaf_key not in supplied]
    return [*lines,*deleted]


def reject(row,code,field,reason):
    row.update(error_id='DP-09-001.'+code,code=code,field=field,reason=reason,result_value=None,change_type='未核实')


def numeric(value):
    return format(Decimal(value).normalize(),'f') if Decimal(value) else '0'


def resolve(row,cfg,fact):
    raw=row['raw']
    for k in ('source_ref','business_date','parent_version','range_id','leaf_key','relation'):
        if not raw[k]:
            return reject(row,'E102',k,'请补齐来源、业务日、业务键及比较范围')
    for field,expected in [('parent_version',cfg['parent_version']),('range_id',cfg['scope']),('day',cfg['day'])]:
        if row[field]!=expected:
            return reject(row,'E104',field,'与固定基版或截止范围不一致')
    if row['leaf_key'] not in cfg['leaves']:
        return reject(row,'E104','leaf_key','未在主数据快照中找到叶键')
    for k in ('base_qty','derived_qty'):
        if raw[k] and not re.fullmatch(r'-?[0-9]{1,16}(?:\.[0-9]{1,8})?',raw[k]):
            return reject(row,'E109',k,'数量最多 16 位整数和 8 位小数')
    if fact and (not raw['base_qty'] or Decimal(raw['base_qty'])!=Decimal(fact['quantity'])):
        return reject(row,'E104','base_qty','基版量与截止截面不符')
    if not fact and raw['base_qty']:
        return reject(row,'E104','base_qty','基版中不存在该叶键')
    if not raw['derived_qty'] and not fact:
        return reject(row,'E104','derived_qty','两侧均无记录，不能判定版本差')
    relation='新增' if not fact else '删除' if not raw['derived_qty'] else '同一叶键'
    if raw['relation']!=relation:
        return reject(row,'E104','relation','请明确选择新增、删除或同一叶键，空值不能当作零')
    row.update(base_qty=numeric(fact['quantity']) if fact else None,
               derived_qty=numeric(raw['derived_qty']) if raw['derived_qty'] else None,
               fact_ref=fact['ref'] if fact else None,inherited=bool(fact and raw['derived_qty']))
    if relation!='同一叶键':
        row.update(rule='R04',change_type=relation,result_value=None,
                   reason='基版无该叶键' if not fact else '派生版移除此叶键')
    else:
        delta=Decimal(row['derived_qty'])-Decimal(row['base_qty'])
        row.update(change_type='变化' if delta else '不变',result_value=numeric(delta))


def evaluate(source,lines,preview=False):
    cfg=source['config']
    lineage=snapshot(source)
    facts=lineage.pop('facts')
    rows,seen,refs,keys=[],set(),{},{}
    inputs=list(lines)
    # Saved rows are edits to a copy. Untouched facts remain in the child.
    if inputs and not preview:
        touched={normalized(x.model_dump())['leaf_key'] for x in inputs}
        inputs.extend(line for line in copies(source) if line.leaf_key not in touched)
    for n,line in enumerate(inputs,2):
        raw=line.model_dump()
        sig=tuple(raw.values())
        if line.source_ref and sig in seen:
            continue
        seen.add(sig)
        row=dict(lineage,raw=raw,row=n,source_ref=line.source_ref,day=line.business_date,
                 rule='R03',rule_set='DEMO-01',code='',field='',reason='',inherited=False)
        row.update(normalized(raw))
        resolve(row,cfg,facts.get(row['leaf_key']))
        rows.append(row)
        if row['source_ref']:
            refs.setdefault(row['source_ref'],[]).append(row)
        if not row['code']:
            keys.setdefault(row['leaf_key'],[]).append(row)
    for field,groups in [('source_ref',refs),('leaf_key',keys)]:
        for group in groups.values():
            if len(group)>1:
                for r in group:
                    r.update(conflict=[g['row'] for g in group[:10]])
                    reject(r,'E103',field,'来源或叶键重复，不能重复计量')
    rows.sort(key=lambda r:(r['leaf_key'],r['row']))
    bad=sum(bool(r['code']) for r in rows)
    return dict(rows=rows,checked=len(rows),passed=len(rows)-bad,errors=bad,duplicates=len(inputs)-len(rows),
                lineage=lineage,source_hash=source['hash'],rule_set='DEMO-01',
                rate=round(100*(len(rows)-bad)/len(rows),2) if rows else None)


def difference(rows,only):
    count=sum(r['inherited'] for r in rows) if rows and all(not r['code'] for r in rows) else None
    if only:
        rows=[r for r in rows if r['inherited'] and not r['code']]
    return dict(rows=rows,total=len(rows),inherited_count=count)


def output(rows):
    return [{k:r[k] for k in FIELDS} for r in rows]


def compensation(previous,current):
    """An append-only reversal and reapplication for each changed consumed leaf."""
    def quantities(rows):
        return {(r['range_id'],r['leaf_key']):r['derived_qty'] for r in rows if r['derived_qty'] is not None}
    before,after=quantities(previous),quantities(current)
    applied=[]
    for k in sorted(before.keys()|after.keys()):
        if before.get(k)==after.get(k):
            continue
        applied.append(dict(range_id=k[0],leaf_key=k[1],
                            reverse=numeric(-Decimal(before[k])) if k in before else None,
                            apply=after.get(k)))
    return applied
