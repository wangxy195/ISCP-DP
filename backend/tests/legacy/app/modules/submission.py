"""DP-01-011. Resolve sales responsibilities and emit one task per reporting unit."""
from datetime import date
from pydantic import AliasChoices,ConfigDict,Field
from app.modules.mapping import Data

PREFIX='submission:'
FIELDS=('source_ref day cycle_id submit_level responsibility plan_level child_count customer machine '
        'configs submitter auditor mode unit batch segment source_id snapshot result_value').split()


class SubmissionLine(Data):
    model_config=ConfigDict(str_max_length=64)
    source_ref:str=''
    business_date:str=''
    cycle_id:str=Field('',validation_alias=AliasChoices('cycle_id','k01'))
    level_id:str=Field('',validation_alias=AliasChoices('level_id','k02'))
    responsibility:str=Field('',validation_alias=AliasChoices('responsibility','k03'))
    plan_level:str=Field('',validation_alias=AliasChoices('plan_level','x01'))
    submit_level:str=Field('',validation_alias=AliasChoices('submit_level','x02'))
    child_count:str=Field('',validation_alias=AliasChoices('child_count','x03'))
    submitter:str|None=None
    auditor:str|None=None
    mode:str='计量'


def normalized(raw):
    return {k:alias if raw[k]==demo else raw[k] for k,demo,alias in
            [('cycle_id','DEMO1','2027-04'),('level_id','DEMO2','MODEL'),('responsibility','DEMO3','E1')]}


def matches(row,cycle_id,level_id,responsibility):
    return all(not v or row[k]==v for k,v in [('cycle_id',cycle_id),('level_id',level_id),('responsibility',responsibility)])


def reject(row,code,field,reason):
    row.update(error_id='DP-01-011.'+code,code=code,field=field,reason=reason,result_value='未核实')


def resolve(row,source):
    raw=row['raw']
    cfg=source['config']
    for field in ('source_ref','business_date','cycle_id','level_id','responsibility','plan_level','submit_level','child_count'):
        if not raw[field]:
            return reject(row,'E102',field,'请补齐来源、业务日、责任范围和层级参数')
    day=row['day']
    try:
        if date.fromisoformat(day).isoformat()!=day:
            raise ValueError
    except ValueError:
        return reject(row,'E109','business_date','业务日格式应为 YYYY-MM-DD')
    periods=[s for s in source['upstream']['config']['segments'] if s['start']<=day<s['end']]
    if len(periods)!=1 or day[:7]!=row['cycle_id']:
        return reject(row,'E104','cycle_id','业务日须匹配唯一有效的月度周期')
    scope=cfg['ranges'].get(row['responsibility'])
    if not scope:
        return reject(row,'E104','responsibility','当前周期截面无该责任范围')
    row.update(customer=scope['customer'],machine=scope['machine'],configs=scope['configs'],
               segment=periods[0]['id'],batch='FB-'+row['cycle_id'])
    if row['plan_level']!='SKU' or {'MODEL':'机型','CUSTOMER':'客户'}.get(row['level_id'])!=row['submit_level']:
        return reject(row,'E109','submit_level','请核对 SKU 计划层及提报层编码')
    if row['child_count']!=str(len(scope['configs'])) or not scope['configs']:
        return reject(row,'E109','child_count','下属配置数须与来源的分解引用一致')
    if row['mode'] not in ('计量','只读汇总'):
        return reject(row,'E109','mode','仅支持计量或只读汇总')
    unit=[row['cycle_id'],row['customer']]
    if row['level_id']=='MODEL':
        unit.append(row['machine'])
    row['unit']='/'.join(unit)
    for field in ('submitter','auditor'):
        row[field]=scope.get(field,cfg[field]) if raw[field] is None else raw[field]
    for field,label in [('submitter','主报人'),('auditor','审核人')]:
        if not row[field] or row[field] not in scope.get(field+'s',cfg[field+'s']):
            row.update(rule='R04',escalate_to=cfg['escalate_to'])
            return reject(row,'E102' if not row[field] else 'E101',field,label+'空缺或无权，须升级')
    if row['submitter']==row['auditor']:
        row.update(rule='R04',escalate_to=cfg['escalate_to'])
        return reject(row,'E109','auditor','审核人与主报人相同，须升级')
    row['result_value']='0' if row['mode']=='只读汇总' else '1'


def evaluate(source,lines):
    rows,seen,refs,groups=[],set(),{},{}
    for n,line in enumerate(lines,2):
        raw=line.model_dump()
        sig=tuple(raw.values())
        if line.source_ref and sig in seen:
            continue
        seen.add(sig)
        row=dict(raw=raw,row=n,source_ref=line.source_ref,day=line.business_date,
                 **normalized(raw),plan_level=line.plan_level,submit_level=line.submit_level,child_count=line.child_count,
                 mode=line.mode,rule='R03',rule_set='DEMO-01',code='',field='',reason='',
                 source_id=source['id'],snapshot=source['upstream']['id'],source_hash=source['hash'])
        resolve(row,source)
        rows.append(row)
        if line.source_ref:
            refs.setdefault(line.source_ref,[]).append(row)
        if not row['code'] and row['mode']=='计量':
            groups.setdefault((row['cycle_id'],row['customer']),[]).append(row)
    for group in refs.values():
        if len(group)>1:
            for row in group:
                row.update(conflict=[r['row'] for r in group[:10]])
                reject(row,'E103','source_ref','同一来源存在不同记录')
    for group in groups.values():
        levels={r['level_id']:r for r in group}
        units={}
        for row in group:
            units.setdefault(row['unit'],[]).append(row)
        for items in units.values():
            roles={(r['submitter'],r['auditor']):r for r in items}
            if len(levels)>1 or len(roles)>1:
                # Always link to an actual conflicting row, including on large imports.
                parents=len(levels)>1
                examples=list((levels if parents else roles).items())[:2]
                for row in items:
                    value=row['level_id'] if parents else (row['submitter'],row['auditor'])
                    other=examples[0 if examples[0][0]!=value else 1][1]
                    row.update(rule='R04',overlap=True,conflict=sorted([row['row'],other['row']]))
                    reject(row,'E103','submit_level' if parents else 'responsibility',
                           '同客户父子层重复计量' if parents else '同一主报单元职责冲突')
            else:
                for row in items[1:]:
                    if not row['code']:
                        row.update(result_value='0',merged_into=items[0]['source_ref'])
    rows.sort(key=lambda r:(r['cycle_id'],r['responsibility'],r['row']))
    bad=sum(bool(r['code']) for r in rows)
    return dict(rows=rows,checked=len(rows),passed=len(rows)-bad,errors=bad,duplicates=len(lines)-len(rows),
                escalations=[dict(row=r['row'],target=r['escalate_to'],reason=r['reason']) for r in rows if r.get('escalate_to')],
                source_hash=source['hash'],rule_set='DEMO-01',rate=round(100*(len(rows)-bad)/len(rows),2) if rows else None)


def tasks(rows):
    result={}
    configs={}
    # Pick the contributing row before collecting aliases. Report sorting
    # may place a zero-contribution reference before its measured unit.
    for row in rows:
        if row['result_value']=='1':
            result[row['unit']]={k:row[k] for k in FIELDS}
            result[row['unit']].update(source_refs=[])
            configs[row['unit']]={}
    for row in sorted(rows,key=lambda r:r['row']):
        if row['mode']=='只读汇总' or row['code'] or row['unit'] not in result:
            continue
        task=result[row['unit']]
        task['source_refs'].append(row['source_ref'])
        configs[row['unit']].update(dict.fromkeys(row['configs']))
    for unit,task in result.items():
        task['configs']=list(configs[unit])
        task['child_count']=str(len(task['configs']))
    return list(result.values())


def difference(rows,prior,only):
    old={(r['unit'],r['mode']):r['result_value'] for r in prior if not r.get('merged_into')}
    for r in rows:
        r['previous']=old.get((r.get('unit'),r['mode']))
    conflicts=[r for r in rows if r.get('overlap')]
    known=rows and all(not r['code'] or r.get('overlap') for r in rows)
    count=len({(r['cycle_id'],r['customer']) for r in conflicts}) if known else None
    if only:
        rows=conflicts
    task_count=sum(int(r['result_value']) for r in rows) if rows and all(not r['code'] for r in rows) else None
    return dict(rows=rows,total=len(rows),overlap_count=count,task_count=task_count)


def impact(rows,prior):
    def index(items):
        return {r['source_ref']:r for r in items if not r['code']}
    old,new=index(prior),index(rows)
    affected=set()
    for k in old.keys()|new.keys():
        a,b=old.get(k),new.get(k)
        if a and b and a['source_hash']==b['source_hash'] and a['raw']==b['raw']:
            continue
        affected.update((r['unit'],r['batch']) for r in (a,b) if r)
    return [dict(unit=u,batch=b) for u,b in sorted(affected)]
