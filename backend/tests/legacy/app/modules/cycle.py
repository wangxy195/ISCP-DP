"""DP-01-007. Freeze local deadline rules and compare instants in UTC."""
from datetime import date,datetime,time,timedelta,timezone
from zoneinfo import ZoneInfo,ZoneInfoNotFoundError
import re
from pydantic import AliasChoices,ConfigDict,Field
from app.modules.mapping import Data

PREFIX='cycle:'
UTC=timezone.utc
FIELDS='source_ref day bu cycle_id stage zone segment cutoff_at lock_at review_at shifted_days result_value source_id snapshot'.split()


class CycleLine(Data):
    model_config=ConfigDict(str_max_length=64)
    source_ref:str=''
    business_date:str=''
    bu:str=Field('',validation_alias=AliasChoices('bu','k01'))
    cycle_id:str=Field('',validation_alias=AliasChoices('cycle_id','k02'))
    stage:str=Field('',validation_alias=AliasChoices('stage','k03'))
    cutoff:str=Field('',validation_alias=AliasChoices('cutoff','x01'))
    lock:str=Field('',validation_alias=AliasChoices('lock','x02'))
    review:str=Field('',validation_alias=AliasChoices('review','x03'))


def normalized(raw):
    return {k:alias if raw[k]==demo else raw[k] for k,demo,alias in
            [('bu','DEMO1','MBG'),('cycle_id','DEMO2','2027-04'),('stage','DEMO3','销售申报')]}


def matches(row,bu,cycle_id,stage):
    return all(not val or row[k]==val for k,val in [('bu',bu),('cycle_id',cycle_id),('stage',stage)])


def instant(value,day,zone):
    if re.fullmatch(r'[0-9]{1,2}日',value):
        d=day.replace(day=int(value[:-1]))
    elif re.fullmatch(r'\d{4}-\d\d-\d\d',value):
        d=date.fromisoformat(value)
    else:
        if not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d{1,6})?)?(Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)',value):
            raise ValueError
        return datetime.fromisoformat(value).astimezone(zone)
    return datetime.combine(d,time(18),zone)


def reject(row,code,field,reason):
    row.update(error_id='DP-01-007.'+code,code=code,field=field,reason=reason,result_value='未核实')


def resolve(row,source):
    cfg=source['config']
    cal=source['upstream']['config']
    raw=row['raw']
    missing=next((k for k,v in raw.items() if not v),None)
    if missing:
        return reject(row,'E102',missing,'请补齐来源、业务键与三个日期')
    if row['bu']!=cal['bu']:
        return reject(row,'E101','bu','BU 不在授权范围')
    field='business_date'
    try:
        day=date.fromisoformat(row['day'])
        if day.isoformat()!=row['day']:
            raise ValueError
        segments=[s for s in cfg['segments'] if s['start']<=row['day']<s['end']]
        if len(segments)!=1:
            return reject(row,'E104',field,'截止策略区间缺失或重叠')
        loc=cal['locations'].get(cfg['location'])
        if not loc:
            return reject(row,'E104','bu','未取得绑定地点的工作日历')
        try:
            zone=ZoneInfo(loc['zone'])
        except (ValueError,ZoneInfoNotFoundError):
            return reject(row,'E104','bu','地点时区无效')
        row.update(zone=loc['zone'],segment=segments[0]['id'],shifted_days=0)
        values={}
        for field in ('cutoff','lock','review'):
            values[field]=instant(raw[field],day,zone)
        cutoff=values['cutoff']
        while cutoff.date().isoformat() not in loc['extra'] and (
                cutoff.weekday()>=5 or cutoff.date().isoformat() in loc['off']):
            row.update(rule='R04',shifted_days=row['shifted_days']+1)
            cutoff+=timedelta(days=1)
        values['cutoff']=cutoff
        for field,local in [('business_date',day),*((k,v.date()) for k,v in values.items())]:
            periods=[p for p in cal['periods'] if p['start']<=local.isoformat()<p['end']]
            if len(periods)!=1:
                return reject(row,'E104',field,'无唯一财历期间')
            if not periods[0]['open']:
                return reject(row,'E105',field,'财历期间已关闭')
        utc={k:v.astimezone(UTC) for k,v in values.items()}
        row.update({k+'_at':v.isoformat() for k,v in utc.items()})
    except (ValueError,OverflowError):
        return reject(row,'E109',field,'请使用有效日期、日号或带时区偏移的 ISO 时间')
    if utc['cutoff']>=utc['lock']:
        return reject(row,'E109','cutoff',('节假日顺延后' if row['shifted_days'] else '')+'申报须早于锁版，停止下发')
    if utc['lock']>utc['review']:
        return reject(row,'E109','review','评审不得早于锁版')
    row['result_value']=str((values['lock'].date()-cutoff.date()).days)


def evaluate(source,lines):
    rows,seen,refs,nodes=[],set(),{},{}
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
            nodes.setdefault((row['bu'],row['cycle_id'],row['stage']),[]).append(row)
    for field,index in [('cycle_id',nodes),('source_ref',refs)]:
        for group in index.values():
            if len(group)>1:
                for row in group:
                    row.update(conflict=[r['row'] for r in group[:10]],conflict_count=len(group))
                    reject(row,'E103',field,'同版周期节点冲突，保留来源待核对')
    rows.sort(key=lambda r:(r['cycle_id'],r['stage'],r['row']))
    bad=sum(bool(r['code']) for r in rows)
    return dict(rows=rows,checked=len(rows),passed=len(rows)-bad,errors=bad,duplicates=len(lines)-len(rows),
                source_hash=source['hash'],rule_set='DEMO-01',
                rate=round(100*(len(rows)-bad)/len(rows),2) if rows else None)


def server_time(cur):
    cur.execute('SELECT clock_timestamp() AS instant')
    return cur.fetchone()['instant']


def difference(cur,v,rows,prior,filters,confirmed_check):
    now=server_time(cur)
    at=min(now,filters.as_at) if filters.as_at else now
    cur.execute("""SELECT DISTINCT ON(source_ref) source_ref,status,recorded_at,revision
                   FROM dp.cycle_entry WHERE version_id=%s AND recorded_at<=%s
                   ORDER BY source_ref,revision DESC""",(v['id'],at))
    entries={x['source_ref']:x for x in cur}
    def key(r):
        return r['bu'],r['cycle_id'],r['stage']
    old={key(r):r for r in prior}
    verified=confirmed_check and bool(rows) and v['state']=='CONFIRMED' and not any(r['code'] for r in rows)
    if verified:
        cur.execute('SELECT 1 FROM dp.sale_event WHERE version_id=%s AND created<=%s',(v['id'],at))
        verified=bool(cur.fetchone())
    for row in rows:
        row.update(previous=old.get(key(row),{}).get('result_value'),status='pending')
        if verified:
            row.update(entries.get(row['source_ref'],{}))
        else:
            row['status']='unverified'
        row['overdue']=verified and row['status']!='submitted' and at>datetime.fromisoformat(row['cutoff_at'])
        if row['overdue']:
            row['reason']='晚到申报进入例外队列' if row['status']=='late' else '已过截止，尚未提交'
    if filters.overdue_only:
        rows=[r for r in rows if r['overdue']]
    if filters.late_only:
        rows=[r for r in rows if r['status']=='late']
    count=sum(r['overdue'] for r in rows) if verified else None
    return dict(rows=rows,total=len(rows),overdue_count=count,as_at=at)
