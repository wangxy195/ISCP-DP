"""DP-01-013 local template policies and interval boundaries."""
import pytest
from app.modules.templates import TemplateLine,evaluate,difference

SOURCE=dict(id='TPL',hash='test',
    config=dict(bu='MBG',templates={'STANDARD':dict(line='Mobile',mode='常规',pcg=False)},
                rules=['WINDOW','PCG-WINDOW'],items=[]),
    upstream=dict(id='WIN',config=dict(first={'A':1,'B':2},unit='E',batch='FB'),
        upstream=dict(config=dict(segments=[dict(id='A',start='2027-03-01',end='2027-04-01'),
                                           dict(id='B',start='2027-04-01',end='2027-06-01')]))))


def line(ref='A',day='01',end='10',**values):
    return TemplateLine(**dict(dict(source_ref=ref,business_date='2027-04-'+day,valid_to='2027-04-'+end,
                    bu='MBG',template_id='STANDARD',rule_item='WINDOW',default_window='4周',bu_window='2周'),**values))


@pytest.mark.parametrize('value,result,level',[('未配置','2周','BU'),('空','2周','BU'),('禁用','明确禁用','品类'),
                                             ('清空继承','清空继承','品类'),('1周','1周','品类')])
def test_precedence(value,result,level):
    row=evaluate(SOURCE,[line(category_window=value)])['rows'][0]
    assert (row['result_value'],row['override_ref'],row['segment'])==(result,level,'B')
    assert [s['level'] for s in row['trail']]==['品类','BU','公共模板']


def test_overlapping_chain_only_marks_direct_conflicts():
    rows=evaluate(SOURCE,[line(end='03'),line('B','02','06'),line('C','03','08',bu_window='3周')])['rows']
    assert [r['code'] for r in rows]==['','E103','E103']
    report=difference(rows,[],True)
    assert report['override_conflicts']==1 and report['total']==2
    assert all(r['conflict']==[3,4] for r in report['rows'])


def test_hidden_layer_and_exclusive_end():
    a=line(category_window='1周')
    b=line('B','09',category_window='1周',default_window='5周')
    assert evaluate(SOURCE,[a,b])['errors']==2
    assert evaluate(SOURCE,[a,line('C','10','12',bu_window='3周')])['errors']==0


def test_invalid_range_and_unknown_window():
    rows=evaluate(SOURCE,[line(valid_from='2027-03-31'),line('B',bu_window='',default_window='未配置')])['rows']
    assert [r['code'] for r in rows]==['E109','E104']
    assert difference(rows,[],False)['override_conflicts'] is None
    assert evaluate(SOURCE,[line(rule_item='PCG-WINDOW')])['requires_mbg']


def test_dated_read_and_prior_effective_value():
    from datetime import date
    from app.modules.templates import inheritance,impact
    prior=evaluate(SOURCE,[line(),line('B','02','05')])['rows']
    assert len(inheritance(prior,None))==2
    dated=inheritance(prior,date(2027,4,3))
    assert len(dated)==1 and dated[0]['source_refs']==['A','B']
    assert inheritance(prior,date(2027,4,10))==[]
    current=evaluate(SOURCE,[line('C','06','10'),line('D','10','12')])['rows']
    assert [r['previous'] for r in difference(current,prior,False)['rows']]==['2周',None]
    assert impact(prior[:1],prior)==[dict(unit='E',batch='FB')]


def test_overlap_witnesses_against_pairwise_reference():
    from random import Random
    rng=Random(13)
    for i in range(500):
        batch=[]
        for j in range(rng.randrange(1,45)):
            start=rng.randrange(1,29)
            batch.append(line(str(j),f'{start:02}',f'{rng.randrange(start+1,31):02}',bu_window=f'{rng.randrange(1,4)}周'))
        rows=evaluate(SOURCE,batch)['rows']
        for r in rows:
            others=[s for s in rows if s['valid_from']<r['valid_to'] and r['valid_from']<s['valid_to'] and r['bu_window']!=s['bu_window']]
            assert bool(others)==bool(r['code'])
            if others:
                assert any(s['row'] in r['conflict'] for s in others)
