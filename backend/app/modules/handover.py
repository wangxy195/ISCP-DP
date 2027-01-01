"""DP-01-009. Immutable role assignments, separate submission and review queues."""
from datetime import date
from pydantic import AliasChoices, ConfigDict, Field
from app.modules.mapping import Data

PREFIX='handover:'


class HandoverLine(Data):
    model_config=ConfigDict(str_max_length=64)
    source_ref:str=''
    business_date:str=''
    person:str=Field('',validation_alias=AliasChoices('person','k01'))
    post:str=Field('',validation_alias=AliasChoices('post','k02'))
    data_scope:str=Field('',validation_alias=AliasChoices('data_scope','k03'))
    outgoing:str=Field('',validation_alias=AliasChoices('outgoing','x01'))
    successor:str=Field('',validation_alias=AliasChoices('successor','x02'))
    handover_at:str=Field('',validation_alias=AliasChoices('handover_at','x03'))


def reject(row,code,field,reason):
    row.update(error_id='DP-01-009.'+code,code=code,field=field,reason=reason,result_value='未核实')


def resolve(row,source):
    cfg=source['config']
    missing=next((k for k,v in row['raw'].items() if not v),None)
    if missing:
        return reject(row,'E102',missing,'请补齐人员、岗位、范围和交接时间')
    day,cut=row['day'],row['handover_at']
    for key,value in [('business_date',day),('handover_at',cut)]:
        try:
            if date.fromisoformat(value).isoformat()!=value or not cfg['from']<=value<cfg['until']:
                raise ValueError
        except ValueError:
            return reject(row,'E109',key,'日期超出授权有效期或格式错误')
    post=cfg['posts'].get(row['post'])
    if not post:
        return reject(row,'E104','post','岗位不在授权截面')
    if row['data_scope']!=post['customer']:
        return reject(row,'E101','data_scope','客户范围未授权')
    periods=source['upstream']['config']['sold_to'].get(row['data_scope'],[])
    groups=[g for start,end,g in periods if start<=day<end]
    if len(groups)!=1:
        return reject(row,'E104','data_scope','客户范围无唯一有效路径')
    if row['person']!=post['owner'] or row['outgoing']!=post['owner']:
        return reject(row,'E104','outgoing','原岗与在册主责不一致')
    new=row['successor']
    if new not in post['eligible'] or new==row['outgoing']:
        return reject(row,'E104','successor','接任人未获该岗位范围授权')
    owner=new if day>=cut else post['owner']
    approval=owner
    if owner==post['submitter']:
        approval=post['backup']
        if approval in (post['owner'],owner):
            approval=None
        row.update(rule='R04',reason='本人审批已挂起，'+('改派独立审批人 '+approval if approval else '无独立审批人，待重新分派'))
    row.update(result_value=owner,group=groups[0],signed_by=post['signed_by'],orphan=not approval,
               grants=[[cfg['from'],cut,post['owner']],[cut,cfg['until'],new]],
               tasks=[dict(id=row['post']+'-SUB',kind='提报',owner=owner,due=post['due'],status='待办'),
                      dict(id=row['post']+'-REV',kind='审批',owner=approval,due=post['due'],
                           submitter=post['submitter'],status='待办' if approval else '挂起')])


def evaluate(source,lines):
    rows,seen,refs,posts=[],set(),{},{}
    for n,line in enumerate(lines,2):
        raw=line.model_dump()
        sig=tuple(raw.values())
        if line.source_ref and sig in seen:
            continue
        seen.add(sig)
        row=dict(raw=raw,row=n,source_ref=line.source_ref,day=line.business_date,
                 person='U1' if line.person=='DEMO1' else line.person,
                 post='PLAN' if line.post=='DEMO2' else line.post,
                 data_scope='001' if line.data_scope=='DEMO3' else line.data_scope,
                 outgoing=line.outgoing,successor=line.successor,handover_at=line.handover_at,
                 rule='R03',rule_set='DEMO-01',code='',field='',reason='',orphan=False,
                 source_id=source['id'],snapshot=source['upstream']['id'],source_hash=source['hash'])
        resolve(row,source)
        rows.append(row)
        if line.source_ref:
            refs.setdefault(line.source_ref,[]).append(row)
        if not row['code']:
            posts.setdefault((row['post'],row['data_scope']),[]).append(row)
    for field,index in [('post',posts),('source_ref',refs)]:
        for group in index.values():
            if len(group)>1:
                for row in group:
                    row.update(conflict=[r['row'] for r in group[:10]],conflict_count=len(group))
                    reject(row,'E103',field,'同版授权冲突，保留来源待核对')
    rows.sort(key=lambda r:(r['post'],r['data_scope'],r['row']))
    bad=sum(bool(r['code']) for r in rows)
    return dict(rows=rows,checked=len(rows),passed=len(rows)-bad,errors=bad,duplicates=len(lines)-len(rows),
                source_hash=source['hash'],rule_set='DEMO-01',
                rate=round(100*(len(rows)-bad)/len(rows),2) if rows else None)


def difference(rows,prior):
    old={(r['post'],r['data_scope']):r['result_value'] for r in prior}
    for row in rows:
        row['previous']=old.get((row['post'],row['data_scope']))
    return dict(rows=rows,total=len(rows),orphan_count=sum(r['orphan'] for r in rows)
                if rows and not any(r['code'] for r in rows) else None)


FIELDS='source_ref day person post data_scope group outgoing successor handover_at result_value grants tasks signed_by snapshot'.split()
