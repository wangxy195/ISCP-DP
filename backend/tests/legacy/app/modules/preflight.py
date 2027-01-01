"""T08: evaluate half-open intervals against the frozen source, never the file population."""
import csv
import io
from collections import defaultdict
from datetime import date
from fastapi import HTTPException
from app.modules.mapping import check_edges

HEADER=['sku_code','mtm_code','valid_from','valid_to','reason']
MAX_BYTES=10*1024*1024
MAX_ROWS=50_000

def issue(code,field,advice,rows=(),sku='',start='',end='',raw=''):
    return dict(code=code,field=field,advice=advice,rows=list(rows),sku=sku,
                start=start,end=end,raw=raw)

def check(raw,draft):
    catalog=draft['catalog']
    issues=[]
    paths=[]
    count=0
    required=catalog.get('required_skus',[])
    lo,hi=str(draft['window_from']),str(draft['window_to'])
    expected={}
    for sku in required:
        if sku not in catalog['skus']:
            issues.append(issue('E101','source','修复来源清单',sku=sku))
            continue
        a,b=catalog['skus'][sku]
        if max(a,lo)<min(b,hi):
            expected[sku]=(max(a,lo),min(b,hi))
    if not expected:
        issues.append(issue('E104','source','缺少应覆盖清单，请核实来源'))
    warnings=[]
    same=defaultdict(list)
    for sku in expected:
        attrs=catalog.get('attributes',{}).get(sku,{})
        color=attrs.get('color')
        memory,storage=attrs.get('memory_gb'),attrs.get('storage_gb')
        if not isinstance(color,str) or not color.strip() or not all(type(n) is int and n>0 for n in (memory,storage)):
            issues.append(issue('E105','attributes','请核对来源颜色、内存和存储（GB）',sku=sku))
            continue
        same[(color,memory,storage)].append(sku)
    for (color,memory,storage),skus in same.items():
        if len(skus)>1:
            warnings.append(dict(code='W201',skus=sorted(skus),profile=f'{color} / {memory} GB / {storage} GB'))
    originals={}
    try:
        reader=csv.reader(io.StringIO(raw.decode('utf-8-sig'),newline=''),strict=True)
        if next(reader,None)!=HEADER:
            return failed(issue('FORMAT','header','使用固定五列 UTF-8 CSV 模板',[1]))
        while True:
            n=reader.line_num+1
            cols=next(reader,None)
            if cols is None:
                break
            count+=1
            if count>MAX_ROWS:
                return failed(issue('LIMIT','file','超过 50,000 行，禁止截断入版',[n]))
            original=','.join(cols).replace('\0','�')
            originals[n]=original
            def bad(code,field,hint,start='',end=''):
                issues.append(issue(code,field,hint,[n],cols[0].strip()[:64].replace('\0','�') if cols else '',start,end,original))
            if len(cols)!=5 or any('\0' in v for v in cols):
                bad('FORMAT','row','检查列数和非法字符')
                continue
            sku,mtm,a,b,reason=(v.strip() for v in cols)
            if not sku or not mtm or max(len(sku),len(mtm))>64:
                bad('E101','sku_code/mtm_code','补齐来源编码，最多 64 字符')
                continue
            if not 1<=len(reason)<=300:
                bad('FORMAT','reason','提供 1–300 字的变更依据')
                continue
            try:
                if any(date.fromisoformat(v).isoformat()!=v for v in (a,b)) or not lo<=a<b<=hi:
                    raise ValueError
            except ValueError:
                bad('E102','valid_from/valid_to','检查日期格式、先后及版本窗口')
                continue
            if sku not in catalog['skus']:
                bad('E101','sku_code','修复来源 SKU',a,b)
                continue
            if sku not in expected or not expected[sku][0]<=a<b<=expected[sku][1]:
                bad('E104','sku_code','移除计划范围外覆盖',a,b)
                continue
            parent=catalog['parents'].get(mtm)
            if (not parent or not parent.get('model_code') or not parent.get('family')
                    or parent['start']>a or parent['end']<b
                    or mtm not in catalog.get('eligible',{}).get(sku,[])):
                bad('E101','mtm_code','核对 MTM、来源资格和父链有效期',max(a,parent['end']) if parent and parent['end']<b else a,b)
                continue
            paths.append(dict(sku=sku,mtm=mtm,valid_from=a,valid_to=b,reason=reason,source_row=n,
                              path_id=sku+'@'+a))
    except (UnicodeError,csv.Error):
        return failed(issue('FORMAT','file','检查 UTF-8 编码、引号和字段长度'))
    try:
        check_edges(draft['substitutions'],catalog['skus'])
    except HTTPException as exc:
        issues.append(issue(exc.detail['code'],'substitutions','请先修复独立替代关系'))
    metrics=dict(unique=0,duplicate=0,missing=0,total=0)
    events=defaultdict(lambda:defaultdict(list))
    for p in paths:
        for k,op in [('valid_from',1),('valid_to',-1)]:
            events[p['sku']][p[k]].append((op,p['source_row']))
    segments=[]
    conflict_bytes=0
    for sku,(a,b) in expected.items():
        points=events[sku]
        days=sorted(set(points)|{a,b})
        active=set()
        for start,end in zip(days,days[1:]):
            for op,num in points[start]:
                (active.add if op==1 else active.discard)(num)
            length=(date.fromisoformat(end)-date.fromisoformat(start)).days
            segments.append([sku,start,end,len(active)])
            metrics['total']+=length
            if len(active)==1:
                metrics['unique']+=length
            elif not active:
                metrics['missing']+=length
                issues.append(issue('E104','valid_from/valid_to','补齐缺失区间',[],sku,start,end))
            else:
                metrics['duplicate']+=length
                refs=sorted(active)
                conflict_bytes+=sum(len(originals[i]) for i in refs)
                if conflict_bytes>16*1024*1024:
                    return failed(issue('LIMIT','file','冲突明细过多，请先清理大批重叠记录再预检'))
                issues.append(issue('E103','valid_from/valid_to','调整重叠边界，止日不计入',refs,sku,start,end,
                                    '\n'.join(originals[i] for i in refs)))
    issues.sort(key=lambda x: (min(x['rows'],default=MAX_ROWS+2),x['field'],x['code']))
    blocked={n for x in issues for n in x['rows']}
    def index(records):
        return {(x['sku'],x['valid_from']):x for x in records}
    old,new=index(draft['paths']),index(paths)
    changes=[]
    for k in sorted(set(old)|set(new)):
        before,after=old.get(k),new.get(k)
        if before and after and all(before.get(v)==after.get(v) for v in ('mtm','valid_to','reason')):
            continue
        changes.append(dict(kind='新增' if not before else '删除' if not after else '修改',before=before,after=after))
    return dict(count=count,passed=count-len(blocked),skus=len({p['sku'] for p in paths}),
                metrics=metrics,segments=segments,warnings=warnings,issues=issues,changes=changes,paths=paths if not issues else [])

def failed(error):
    return dict(count=None,passed=0,skus=0,metrics=None,warnings=[],issues=[error],changes=[],paths=[])

def safe_cell(value):
    s=str(value)
    return "'"+s if s.lstrip().startswith(('=','+','-','@')) or s.startswith(('\t','\r','\n')) else s

def export(issues):
    buf=io.StringIO(newline='')
    writer=csv.writer(buf,quoting=csv.QUOTE_ALL)
    writer.writerow(['文件行','字段','原始值','业务码','SKU','起日','止日（不含）','建议'])
    for x in issues:
        writer.writerow(map(safe_cell,[','.join(map(str,x['rows'])),x['field'],x['raw'],x['code'],
                                       x['sku'],x['start'],x['end'],x['advice']]))
    return buf.getvalue().encode('utf-8-sig')
