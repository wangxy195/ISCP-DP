"""DP-01-005. Convert against frozen rates before deciding demand contribution."""
from datetime import date
from decimal import Decimal, localcontext
import re
from pydantic import AliasChoices, ConfigDict, Field
from app.modules.mapping import Data

PREFIX = 'demand:'
NUMBER = re.compile(r'[0-9]{1,18}(?:\.[0-9]{1,8})?')
KINDS = {'总量':'总量','增量':'增量','未含增量':'增量','已含增量':'增量',
         '参考':'参考','订单':'订单','已接订单':'订单'}


class DemandLine(Data):
    model_config = ConfigDict(str_max_length=128)
    source_ref: str = Field('',max_length=64)
    business_date: str = ''
    origin: str = Field('',max_length=64,validation_alias=AliasChoices('origin','k01'))
    demand_type: str = Field('',max_length=64,validation_alias=AliasChoices('demand_type','k02'))
    unit: str = Field('',max_length=64,validation_alias=AliasChoices('unit','k03'))
    quantity: str = Field('',coerce_numbers_to_str=True,validation_alias=AliasChoices('quantity','x01'))
    units_per_box: str = Field('',coerce_numbers_to_str=True,validation_alias=AliasChoices('units_per_box','x02'))
    measure_kind: str = Field('',validation_alias=AliasChoices('measure_kind','x03'))
    included: bool = False
    parent_ref: str = Field('',max_length=64)


def number(value):
    return format(value.normalize(),'f') if value else '0'


def reject(row,code,field,reason):
    row.update(code=code,error_id='DP-01-005.'+code,field=field,reason=reason,
               contribution=None,order_quantity=None,result_value='未核实')


def resolve(row,line,source):
    cfg = source['config']
    upstream = source['upstream']['config']
    missing = next((k for k in ('source_ref','business_date','origin','demand_type','unit',
                                'quantity','units_per_box','measure_kind') if not row['raw'][k]),None)
    if missing:
        return reject(row,'E102',missing,'补齐来源、需求键和计量字段')
    day = line.business_date
    try:
        if date.fromisoformat(day).isoformat()!=day:
            raise ValueError
    except ValueError:
        return reject(row,'E109','business_date','业务日须为 YYYY-MM-DD')
    if row['origin'] not in upstream['sources']:
        return reject(row,'E104','origin','来源不在导入截面')
    if not NUMBER.fullmatch(line.quantity):
        return reject(row,'E109','quantity','原量须为非负十进制数，最多八位小数')
    rates = [r for r in cfg['conversions'].get(row['unit'],[]) if r[0]<=day<r[1]]
    if len(rates)!=1 or not NUMBER.fullmatch(rates[0][2]) or Decimal(rates[0][2])<=0:
        row.update(rule='R04',matches=rates)
        return reject(row,'E109','unit','无唯一有效换算，禁止默认一箱一件')
    row['conversion']=rates[0]
    factor = Decimal(rates[0][2])
    if not NUMBER.fullmatch(line.units_per_box) or Decimal(line.units_per_box)!=factor:
        row.update(rule='R04')
        return reject(row,'E109','units_per_box','输入系数与生效换算不一致')
    with localcontext() as ctx:
        ctx.prec=54
        pieces = number(Decimal(line.quantity)*factor)
    row.update(converted=pieces,quantity=number(Decimal(line.quantity)),factor=number(factor))
    kind = KINDS.get(line.measure_kind)
    if not kind or row['demand_type'] not in cfg['types']:
        row.update(unknown=True)
        return reject(row,'E104','demand_type','未识别需求类型或计量属性，禁止采用')
    if cfg['types'][row['demand_type']]!=kind:
        return reject(row,'E104','measure_kind','计量属性与需求类型不匹配')
    row['measure_kind']=kind
    included = line.included or line.measure_kind=='已含增量'
    if included and (kind!='增量' or line.measure_kind=='未含增量'):
        return reject(row,'E104','included','只有已含增量可以关联总量')
    if included:
        if not line.parent_ref:
            return reject(row,'E102','parent_ref','已含增量必须引用上层总量')
        parent = upstream['totals'].get(line.parent_ref)
        if (not parent or parent['origin']!=row['origin'] or parent['day']!=day
                or parent['unit']!=row['base_unit'] or line.parent_ref==line.source_ref
                or Decimal(parent['quantity'])<Decimal(pieces)):
            return reject(row,'E104','parent_ref','上层总量引用、来源、业务日或数量不匹配')
        row.update(parent_ref=line.parent_ref,parent=parent,reason='已含在上层总量中，不重复计量')
    elif line.parent_ref:
        return reject(row,'E104','parent_ref','仅已含增量可填写上层总量引用')
    elif kind=='参考':
        row['reason']='仅供参考，贡献为零'
    elif kind=='订单':
        row['reason']='已接订单单列，等待下游去重'
    row.update(result_value=pieces,included=included,order_quantity=pieces if kind=='订单' else '0',
               contribution=pieces if kind in ('总量','增量') and not included else '0')


def business_key(line,codes):
    kind = KINDS.get(line['measure_kind'])
    return dict(origin='PLAN' if line['origin']=='DEMO1' else line['origin'],
                demand_type=codes.get(kind,line['measure_kind']) if line['demand_type']=='DEMO2' else line['demand_type'],
                unit='箱' if line['unit']=='DEMO3' else line['unit'])


def matches(row,origin,demand_type,unit,measure_kind):
    return ((not origin or row['origin']==origin) and (not demand_type or row['demand_type']==demand_type)
            and (not unit or row['unit']==unit) and (not measure_kind or
            KINDS.get(row.get('raw',row)['measure_kind'])==measure_kind))


def evaluate(source,lines):
    rows,seen,refs,keys = [],set(),{},{}
    codes = {v:k for k,v in source['config']['types'].items()}
    for n,line in enumerate(lines,2):
        raw = line.model_dump()
        signature = tuple(raw.values())
        if line.source_ref and signature in seen:
            continue
        seen.add(signature)
        row = dict(row=n,raw=raw,source_ref=line.source_ref,day=line.business_date,
                   **business_key(raw,codes),base_unit=source['config']['base_unit'],
                   measure_kind=None,unknown=False,rule='R03',rule_set='DEMO-01',code='',field='',reason='',
                   source_id=source['id'],source_hash=source['hash'],snapshot=source['upstream']['config']['snapshot'],
                   upstream=source['upstream']['id'])
        resolve(row,line,source)
        rows.append(row)
        if line.source_ref:
            refs.setdefault(line.source_ref,[]).append(row)
        if row['code']!='E102':
            keys.setdefault((row['origin'],row['demand_type'],row['unit'],row['day']),[]).append(row)
    for field,index in [('demand_type',keys),('source_ref',refs)]:
        for group in index.values():
            if len(group)<2:
                continue
            for row in group:
                row.update(conflict=[r['row'] for r in group[:10]],conflict_count=len(group))
                reject(row,'E103',field,'同键异值，保留来源待核对')
    rows.sort(key=lambda r:(r['day'],r['origin'],r['demand_type'],r['unit'],r['row']))
    bad = sum(bool(r['code']) for r in rows)
    return dict(rows=rows,checked=len(rows),passed=len(rows)-bad,errors=bad,duplicates=len(lines)-len(rows),
                source_hash=source['hash'],rule_set='DEMO-01',
                rate=round(100*(len(rows)-bad)/len(rows),2) if rows else None)


def difference(rows,prior):
    def key(r):
        return r['origin'],r['demand_type'],r['unit'],r['day']
    old = {key(r):r for r in prior}
    for r in rows:
        r['previous']=old.get(key(r),{}).get('result_value')
    unknown = {(r['origin'],r['demand_type']) for r in rows if r['unknown']}
    verified = rows and all(r['unknown'] or not r['code'] for r in rows)
    return dict(rows=rows,total=len(rows),unknown_count=len(unknown) if verified else None)


FIELDS = ('source_ref day origin demand_type unit quantity factor base_unit measure_kind result_value '
          'included parent_ref contribution order_quantity snapshot').split()


def dictionary(rows):
    return [{k:r.get(k) for k in FIELDS} for r in rows]
