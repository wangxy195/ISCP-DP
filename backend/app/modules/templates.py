"""DP-01-013. Resolve effective template items with an immutable inheritance trail."""
from datetime import date
import re
from pydantic import AliasChoices,ConfigDict,Field
from app.modules.mapping import Data

PREFIX='template:'
FIELDS=('source_ref day bu template_id rule_item product_line mode valid_from valid_to segment '
        'default_window bu_window category_window override_ref result_value trail requires_mbg '
        'unit batch source_id snapshot').split()
LAYERS=(('category_window','品类'),('bu_window','BU'),('default_window','公共模板'))


class TemplateLine(Data):
    model_config=ConfigDict(str_max_length=64)
    source_ref:str=''
    business_date:str=''
    bu:str=Field('',validation_alias=AliasChoices('bu','k01'))
    template_id:str=Field('',validation_alias=AliasChoices('template_id','k02'))
    rule_item:str=Field('',validation_alias=AliasChoices('rule_item','k03'))
    default_window:str=Field('',validation_alias=AliasChoices('default_window','x01'))
    bu_window:str=Field('',validation_alias=AliasChoices('bu_window','x02'))
    category_window:str=Field('',validation_alias=AliasChoices('category_window','x03'))
    valid_from:str=''
    valid_to:str=''


def normalized(raw):
    return {k:alias if raw[k]==demo else raw[k] for k,demo,alias in
            [('bu','DEMO1','MBG'),('template_id','DEMO2','STANDARD'),('rule_item','DEMO3','WINDOW')]}


def matches(row,bu,template_id,rule_item):
    return all(not v or row[k]==v for k,v in [('bu',bu),('template_id',template_id),('rule_item',rule_item)])


def reject(row,code,field,reason):
    row.update(error_id='DP-01-013.'+code,code=code,field=field,reason=reason,result_value='未核实')


def resolve(row,source):
    raw=row['raw']
    cfg=source['config']
    missing=next((k for k in ('source_ref','business_date','bu','template_id','rule_item','default_window') if not raw[k]),None)
    if missing:
        return reject(row,'E102',missing,'请补齐来源、日期、业务键和默认窗')
    catalog=cfg['templates'].get(row['template_id'])
    if row['bu']!=cfg['bu']:
        return reject(row,'E101','bu','组织不在授权范围')
    if not catalog:
        return reject(row,'E104','template_id','模板未登记')
    if row['rule_item'] not in cfg['rules'] and row['rule_item'] not in cfg['items']:
        return reject(row,'E104','rule_item','规则项未登记')
    for k in ('business_date','valid_from','valid_to'):
        if raw[k]:
            try:
                if date.fromisoformat(raw[k]).isoformat()!=raw[k]:
                    raise ValueError
            except ValueError:
                return reject(row,'E109',k,'日期格式应为 YYYY-MM-DD')
    policy=source['upstream']
    periods=policy['upstream']['config']['segments']
    active=[s for s in periods if s['start']<=row['day']<s['end']]
    if len(active)!=1 or active[0]['id'] not in policy['config']['first']:
        return reject(row,'E104','business_date','未获得唯一有效冻结截面')
    segment=active[0]
    start=raw['valid_from'] or row['day']
    end=raw['valid_to'] or segment['end']
    if not segment['start']<=start<=row['day']<end<=segment['end']:
        return reject(row,'E109','valid_from','有效期须覆盖业务日且不得跨越冻结截面')
    row.update(product_line=catalog['line'],mode=catalog['mode'],valid_from=start,valid_to=end,
               requires_mbg=catalog['pcg'] or row['rule_item']=='PCG-WINDOW',
               unit=policy['config']['unit'],batch=policy['config']['batch'],segment=segment['id'])
    for field,level in LAYERS:
        value={'':'未配置','空':'未配置','禁用':'明确禁用'}.get(raw[field],raw[field])
        if value not in ('未配置','明确禁用','清空继承') and not re.fullmatch('[1-9][0-9]*周',value):
            return reject(row,'E109',field,'请输入正整数周数、未配置、明确禁用或清空继承')
        row[field]=value
        if row['override_ref']:
            outcome='上层值未采用'
        elif value=='未配置':
            outcome='继续继承'
        else:
            outcome='命中'
            row.update(override_ref=level,result_value=value)
        row['trail'].append(dict(level=level,value=value,outcome=outcome,source_ref=row['source_ref']))
    if not row['override_ref']:
        return reject(row,'E104','default_window','所有层均未配置，无法确定生效窗')


def key(row):
    return row['bu'],row['template_id'],row['rule_item']


def conflict(group,field,reason):
    ids=[r['row'] for r in group[:10]]
    for r in group:
        r.update(rule='R04',conflict=ids,conflict_count=len(group),override_ref='')
        reject(r,'E103',field,reason)


def check_overlaps(group):
    # Earlier starts need the furthest expiry. Later starts need the
    # nearest start. Reverse the exact order, including equal starts.
    ordered=sorted(group,key=lambda r:r['valid_from'])
    for reverse in (False,True):
        start,end=('valid_to','valid_from') if reverse else ('valid_from','valid_to')
        for field,level in LAYERS:
            best=[]
            for row in (reversed(ordered) if reverse else ordered):
                for other in best:
                    overlaps=other[end]<row[start] if reverse else other[end]>row[start]
                    if overlaps and row[field]!=other[field]:
                        conflict(sorted([row,other],key=lambda r:r['row']),field,
                                 level+'层有效期重叠且取值不一致，禁止激活')
                        break
                candidates=sorted(best+[row],key=lambda r:r[end],reverse=not reverse)
                best=[candidates[0]]
                for candidate in candidates[1:]:
                    if candidate[field]!=best[0][field]:
                        best.append(candidate)
                        break


def evaluate(source,lines):
    rows,seen,refs,groups=[],set(),{},{}
    for n,line in enumerate(lines,2):
        raw=line.model_dump()
        sig=tuple(raw.values())
        if line.source_ref and sig in seen:
            continue
        seen.add(sig)
        row=dict(raw=raw,row=n,source_ref=line.source_ref,day=line.business_date,
                 **normalized(raw),rule='R03',rule_set='DEMO-01',code='',field='',reason='',
                 override_ref='',trail=[],source_id=source['id'],snapshot=source['upstream']['id'],source_hash=source['hash'])
        resolve(row,source)
        rows.append(row)
        if line.source_ref:
            refs.setdefault(line.source_ref,[]).append(row)
        if not row['code']:
            groups.setdefault(key(row),[]).append(row)
    for group in refs.values():
        if len(group)>1:
            conflict(group,'source_ref','同一来源行存在不同记录')
    for group in groups.values():
        if len(group)>1:
            check_overlaps(group)
    rows.sort(key=lambda r:(key(r),r['day'],r['row']))
    bad=sum(bool(r['code']) for r in rows)
    return dict(rows=rows,checked=len(rows),passed=len(rows)-bad,errors=bad,duplicates=len(lines)-len(rows),
                requires_mbg=any(r.get('requires_mbg') for r in rows),source_hash=source['hash'],rule_set='DEMO-01',
                rate=round(100*(len(rows)-bad)/len(rows),2) if rows else None)


def inheritance(rows,effective_on):
    # A confirmed version has no contradictory overlaps. Keep every source
    # in the ledger, but emit one decision per business key for a dated read.
    if effective_on is None:
        return [{k:r[k] for k in FIELDS} for r in rows]
    day=effective_on.isoformat()
    selected={}
    for row in rows:
        if row['valid_from']<=day<row['valid_to']:
            k=key(row)
            if k not in selected:
                selected[k]={name:row[name] for name in FIELDS}
                selected[k]['source_refs']=[]
            selected[k]['source_refs'].append(row['source_ref'])
    return list(selected.values())


def difference(rows,prior,only):
    # Compare against the prior rule effective on each input day. Among
    # overlapping equal values it suffices to retain the latest expiry.
    old=sorted(prior,key=lambda r:r['valid_from'])
    active={}
    i=0
    for row in sorted(rows,key=lambda r:r['day']):
        while i<len(old) and old[i]['valid_from']<=row['day']:
            candidate=old[i]
            k=key(candidate)
            if k not in active or candidate['valid_to']>active[k]['valid_to']:
                active[k]=candidate
            i+=1
        previous=active.get(key(row))
        row['previous']=previous['result_value'] if previous and row['day']<previous['valid_to'] else None
    valid=rows and all(r['code'] in ('','E103') for r in rows)
    conflicts=[r for r in rows if r['code']=='E103' and r['field']!='source_ref']
    count=len({key(r) for r in conflicts}) if valid else None
    if only:
        rows=conflicts
    return dict(rows=rows,total=len(rows),override_conflicts=count)


def impact(rows,prior):
    def indexed(items):
        return {r['source_ref']:r for r in items if not r['code']}
    old,new=indexed(prior),indexed(rows)
    affected=set()
    for k in old.keys()|new.keys():
        a,b=old.get(k),new.get(k)
        if a and b and a['source_hash']==b['source_hash'] and a['raw']==b['raw']:
            continue
        affected.update((r['unit'],r['batch']) for r in (a,b) if r)
    return [dict(unit=u,batch=b) for u,b in sorted(affected)]
