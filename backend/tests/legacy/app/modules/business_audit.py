"""DP-09-005. Reconcile a controlled extract, never accept caller-supplied identities."""
from datetime import datetime
from decimal import Decimal
import re
from pydantic import AliasChoices, ConfigDict, Field
from app.modules.mapping import Data
from app.modules.comparison import numeric

PREFIX = 'audit:'
FIELDS = ('source_ref day object_id revision request_no audit_action operator principal change_reason '
          'occurred_at diff_ref snapshot source_id master_snapshot cutoff rule').split()


class AuditLine(Data):
    model_config = ConfigDict(str_max_length=64)
    source_ref: str = ''
    business_date: str = ''
    object_id: str = Field('', validation_alias=AliasChoices('object_id','k01'))
    revision: str = Field('', validation_alias=AliasChoices('revision','k02'))
    request_no: str = Field('', validation_alias=AliasChoices('request_no','k03'))
    before_value: str = Field('', validation_alias=AliasChoices('before_value','x01'))
    after_value: str = Field('', validation_alias=AliasChoices('after_value','x02'))
    request_ref: str = Field('', validation_alias=AliasChoices('request_ref','x03'))


def normalized(raw):
    return {key: value if raw[key]==alias else raw[key] for key,alias,value in
            [('object_id','DEMO1','PLAN'),('revision','DEMO2','R1'),('request_no','DEMO3','Q9')]}


def matches(row,object_id,revision,request_no):
    return all(not v or row[k]==v for k,v in
               [('object_id',object_id),('revision',revision),('request_no',request_no)])


def visible(config):
    cutoff = datetime.fromisoformat(config['cutoff'])
    return [a for a in config['actions'] if datetime.fromisoformat(a['occurred_at'])<=cutoff]


def reject(row,code,field,reason):
    row.update(code=code,error_id='DP-09-005.'+code,field=field,reason=reason,result_value=None)


def resolve(row,actions,cfg):
    raw=row['raw']
    for k in ('source_ref','business_date','object_id','revision','request_no','request_ref','after_value'):
        if not raw[k].strip():
            return reject(row,'E102',k,'请补齐来源、业务键、请求引用及修改后值')
    if row['day']!=cfg['day']:
        return reject(row,'E104','business_date','业务日与截面不符')
    if raw['request_ref']!=row['request_no']:
        return reject(row,'E104','request_ref','请求号与来源请求不一致')
    key=(row['object_id'],row['revision'],row['request_no'])
    if key in actions and actions[key] is None:
        return reject(row,'E103','request_no','来源截面同键异值，请核对来源动作')
    action=actions.get(key)
    if not action or action['source_ref']!=row['source_ref']:
        return reject(row,'E104','source_ref','截止时点无匹配的来源动作')
    if action['status']!='success':
        return reject(row,'E104','request_no','失败尝试单独留存，不计入变更链')
    if not all(action.get(k) for k in ('audit_action','operator','change_reason','diff_ref')):
        return reject(row,'E102','audit_action','成功动作缺少操作者、动作、原因或受控引用')
    for k in ('before_value','after_value'):
        val=raw[k]
        if val and not re.fullmatch(r'-?[0-9]{1,16}(?:\.[0-9]{1,8})?',val):
            return reject(row,'E109',k,'数量最多 16 位整数和 8 位小数')
        if (not val)!=(action[k] is None) or (val and Decimal(val)!=Decimal(action[k])):
            return reject(row,'E104',k,'与受控差异记录不一致')
        row[k]=numeric(val) if val else None
    row.update({k:action.get(k) for k in ('operator','principal','change_reason','occurred_at','audit_action','diff_ref')})
    row['missing_before']=row['before_value'] is None
    if row['missing_before']:
        row['reason']='来源未记录修改前值，差量未核实'
    else:
        row['result_value']=numeric(Decimal(row['after_value'])-Decimal(row['before_value']))


def evaluate(source,lines):
    cfg=source['config']
    actions={}
    for action in visible(cfg):
        # Failed attempts cannot displace a successful retry sharing the same key.
        key=(action['object_id'],action['revision'],action['request_no'])
        if action['status']!='success':
            actions.setdefault(key,action)
        elif key not in actions or (actions[key] and actions[key]['status']!='success'):
            actions[key]=action
        elif actions[key]!=action:
            actions[key]=None
    rows,seen,refs,keys=[],set(),{},{}
    for n,line in enumerate(lines,2):
        raw=line.model_dump()
        sig=tuple(raw.values())
        if line.source_ref and sig in seen:
            continue
        seen.add(sig)
        row=dict(raw=raw,row=n,source_ref=line.source_ref,day=line.business_date,
                 rule='R03',rule_set='DEMO-01',code='',field='',reason='',result_value=None,
                 source_id=source['id'],snapshot=source['upstream']['id'],cutoff=cfg['cutoff'],
                 master_snapshot=str(source['snapshot_id']),**normalized(raw))
        resolve(row,actions,cfg)
        rows.append(row)
        if line.source_ref:
            refs.setdefault(line.source_ref,[]).append(row)
            if all(normalized(raw).values()):
                keys.setdefault(tuple(normalized(raw).values()),[]).append(row)
    for field,groups in [('source_ref',refs),('request_no',keys)]:
        for group in groups.values():
            if len(group)>1:
                conflict=[r['row'] for r in group[:10]]
                for r in group:
                    r['conflict']=conflict
                    reject(r,'E103',field,'同一来源或业务键有冲突')
    bad=sum(bool(r['code']) for r in rows)
    return dict(rows=rows,checked=len(rows),passed=len(rows)-bad,errors=bad,duplicates=len(lines)-len(rows),
                source_hash=source['hash'],rule_set='DEMO-01',
                rate=round(100*(len(rows)-bad)/len(rows),2) if rows else None)


def difference(rows,only):
    count=sum(r['missing_before'] for r in rows) if rows and all(not r['code'] for r in rows) else None
    if only:
        rows=[r for r in rows if not r['code'] and r['missing_before']]
    return dict(rows=rows,total=len(rows),missing_count=count)


def output(rows):
    return [{k:r[k] for k in FIELDS} for r in rows]


def timeline(report,actions,request_no):
    """Only bind the revision that produced this evidence. Failed deliveries are attempts."""
    changes=output([r for r in report.get('rows',[]) if not r['code']
                    and (not request_no or r['request_no']==request_no)])
    chain,attempts=[],[]
    if changes:
        for item in actions:
            result=item['result']
            if result.get('audit_revision')!=report['rev']:
                continue
            event=result.get('event',{})
            record=dict(actor=item['actor'],created=item['created'],op=item['op'],
                        request_id=item['request_id'],revision=report['rev'],
                        event_id=result.get('event_id',event.get('event_id')),
                        release_id=result.get('release_id',event.get('release_id')),
                        target=result.get('destination'),receipt=result.get('receipt'),
                        status=result.get('status',result.get('state')))
            if record['status']=='failed':
                attempts.append(record)
            elif not (record['receipt'] and result.get('applied') is False):
                chain.append(record)
    return dict(changes=changes,timeline=chain,attempts=attempts)
