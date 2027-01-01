"""DP-01-012. Intersect local MFG days with the frozen ROL calendar."""
from datetime import date,timedelta
from decimal import Decimal,localcontext,ROUND_HALF_UP
import re
from pydantic import AliasChoices,ConfigDict,Field
from app.modules.mapping import Data

PREFIX='calendar:'


class CalendarLine(Data):
    model_config=ConfigDict(str_max_length=64)
    source_ref:str=''
    business_date:str=''
    bu:str=Field('',validation_alias=AliasChoices('bu','k01'))
    mfg_week:str=Field('',validation_alias=AliasChoices('mfg_week','k02'))
    fiscal_month:str=Field('',validation_alias=AliasChoices('fiscal_month','k03'))
    days_a:str=Field('',coerce_numbers_to_str=True,validation_alias=AliasChoices('days_a','x01'))
    days_b:str=Field('',coerce_numbers_to_str=True,validation_alias=AliasChoices('days_b','x02'))
    week_qty:str=Field('',coerce_numbers_to_str=True,validation_alias=AliasChoices('week_qty','x03'))
    location:str='DC-CN'


def normalized(raw):
    return dict(bu='MBG' if raw['bu']=='DEMO1' else raw['bu'],
                mfg_week='2027-W13' if raw['mfg_week']=='DEMO2' else raw['mfg_week'],
                fiscal_month='2027-03' if raw['fiscal_month']=='DEMO3' else raw['fiscal_month'])


def reject(row,code,field,reason):
    row.update(error_id='DP-01-012.'+code,code=code,field=field,reason=reason,result_value='未核实')


def number(value):
    return format(value.normalize(),'f') if value else '0'


def resolve(row,source):
    raw=row['raw']
    cfg=source['config']
    missing=next((k for k,v in raw.items() if not v),None)
    if missing:
        return reject(row,'E102',missing,'补齐来源、业务键和工作日参数')
    if row['bu']!=cfg['bu'] or row['location'] not in cfg['locations'] or row['location'] not in source['upstream']['config']['warehouses']:
        return reject(row,'E101','location','BU 或地点未获授权')
    try:
        start=date.fromisoformat(row['mfg_week']+'-1')
        if start.strftime('%G-W%V')!=row['mfg_week'] or not 0<=(start-date.fromisoformat(cfg['first_week'])).days<7*cfg['weeks']:
            raise ValueError
    except ValueError:
        return reject(row,'E109','mfg_week','制造周不在日历范围内')
    if row['day'] not in [(start+timedelta(days=i)).isoformat() for i in range(7)]:
        return reject(row,'E109','business_date','业务日须属于原制造周')
    if not re.fullmatch(r'[0-9]{1,18}(?:\.[0-9]{1,8})?',raw['week_qty']):
        return reject(row,'E109','week_qty','周量须为非负数，最多八位小数')
    loc=cfg['locations'][row['location']]
    row.update(zone=loc['zone'],days=[],unassigned=[],fiscal_slice=[],week_qty=raw['week_qty'])
    periods={}
    for i in range(7):
        d=start+timedelta(days=i)
        day=d.isoformat()
        work=day in loc['extra'] or (d.weekday()<5 and day not in loc['off'])
        hits=[p for p in cfg['periods'] if p['start']<=day<p['end']]
        if len(hits)!=1:
            row['unassigned'].append(day)
            continue
        p=hits[0]
        periods[p['month']]=p
        row['days'].append(dict(date=day,work=work,mfg_week=row['mfg_week'],month=p['month'],quarter=p['quarter']))
    if row['unassigned']:
        return reject(row,'E104','fiscal_month','财月区间缺失或重叠，日期无法唯一归属')
    if len(periods)>2 or row['fiscal_month']!=next(iter(periods)):
        return reject(row,'E104','fiscal_month','首财月与制造周不符或跨越超过两个财月')
    if any(not p['open'] for p in periods.values()):
        return reject(row,'E105','fiscal_month','涉及已关闭财月，禁止生成新映射')
    counts=[sum(d['work'] and d['month']==m for d in row['days']) for m in periods]
    total=sum(counts)
    if not total:
        row.update(rule='R04',manual=True)
        return reject(row,'E109','days_a','全周无工作日，转人工处理，禁止摊入休息日')
    for field,count in zip(('days_a','days_b'),counts+[0]):
        if raw[field]!=str(count):
            return reject(row,'E109',field,'输入与地点工作日历不符，应为 '+str(count))
    with localcontext() as ctx:
        ctx.prec=48
        qty=Decimal(raw['week_qty'])
        remaining=qty
        for i,(month,p) in enumerate(periods.items()):
            amount=remaining if i==len(counts)-1 else (qty*counts[i]/total).quantize(Decimal('0.00000001'),rounding=ROUND_HALF_UP)
            remaining-=amount
            row['fiscal_slice'].append(dict(month=month,quarter=p['quarter'],workdays=counts[i],quantity=number(amount)))
    row['result_value']='及'.join(x['quantity'] for x in row['fiscal_slice'])


def evaluate(source,lines):
    rows,seen,refs,weeks=[],set(),{},{}
    for n,line in enumerate(lines,2):
        raw=line.model_dump()
        sig=tuple(raw.values())
        if line.source_ref and sig in seen:
            continue
        seen.add(sig)
        row=dict(raw=raw,row=n,source_ref=line.source_ref,day=line.business_date,location=line.location,
                 **normalized(raw),rule='R03',rule_set='DEMO-01',code='',field='',reason='',
                 source_id=source['id'],snapshot=source['upstream']['id'],source_hash=source['hash'])
        resolve(row,source)
        rows.append(row)
        if line.source_ref:
            refs.setdefault(line.source_ref,[]).append(row)
        if not row['code']:
            weeks.setdefault((row['bu'],row['location'],row['mfg_week']),[]).append(row)
    for field,index in [('mfg_week',weeks),('source_ref',refs)]:
        for group in index.values():
            if len(group)>1:
                for row in group:
                    row.update(conflict=[r['row'] for r in group[:10]],conflict_count=len(group))
                    reject(row,'E103',field,'同版制造周映射冲突，保留来源待核对')
    rows.sort(key=lambda r:(r['mfg_week'],r['location'],r['row']))
    bad=sum(bool(r['code']) for r in rows)
    return dict(rows=rows,checked=len(rows),passed=len(rows)-bad,errors=bad,duplicates=len(lines)-len(rows),
                source_hash=source['hash'],rule_set='DEMO-01',
                rate=round(100*(len(rows)-bad)/len(rows),2) if rows else None)


def draft_matches(raw,cfg,bu,week,location,month):
    row=dict(**normalized(raw),location=raw['location'])
    if not matches(row,bu,week,location,''):
        return False
    if not month or row['fiscal_month']==month:
        return True
    try:
        start=date.fromisoformat(row['mfg_week']+'-1')
        end=(start+timedelta(days=6)).isoformat()
    except (ValueError,OverflowError):
        return False
    return any(p['month']==month and p['start']<=end and start.isoformat()<p['end'] for p in cfg['periods'])


def matches(r,bu,week,location,month):
    return ((not bu or bu==r['bu']) and (not week or r['mfg_week']==week) and (not location or r['location']==location)
            and (not month or r['fiscal_month']==month or any(d['month']==month for d in r.get('days',[]))))


def difference(rows,prior):
    def key(r):
        return r['bu'],r['location'],r['mfg_week']
    old={key(r):r for r in prior}
    for row in rows:
        previous=old.get(key(row),{})
        row.update(previous=previous.get('result_value'),previous_source=previous.get('source_id'))
    count=len({(key(r),d) for r in rows for d in r.get('unassigned',[])})
    verified=rows and all(not r['code'] or r.get('unassigned') or r.get('manual') for r in rows)
    return dict(rows=rows,total=len(rows),unassigned_days=count if verified else None)


FIELDS='source_ref day bu location zone mfg_week fiscal_month week_qty fiscal_slice result_value days source_id snapshot'.split()
