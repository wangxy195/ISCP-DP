"""DP-09-001. Copy isolation, cutoff, presence semantics and compensation."""
from copy import deepcopy
import pytest
from app.modules.comparison import ComparisonLine,copies,evaluate,replace_snapshot,difference,compensation,output

SOURCE=dict(id='BASE',hash='h',snapshot_id='MASTER',upstream=dict(id='WIN'),
    config=dict(parent_version='V01',scope='EAST',day='2027-04-01',
                cutoff='2027-04-01T16:00:00+08:00',parameters=dict(unit='台'),leaves=['K01','K02','K03'],
                facts=[dict(leaf='K01',at='2027-04-01T08:00:01Z',quantity='999',ref='LATE'),
                       dict(leaf='K01',at='2027-04-01T08:00:00Z',quantity='100',ref='NOW'),
                       dict(leaf='K01',at='2027-04-01T07:59:59Z',quantity='99',ref='OLD'),
                       dict(leaf='K02',at='2027-04-01T07:00:00Z',quantity='0',ref='ZERO')]))


def line(**values):
    return ComparisonLine(**dict(dict(source_ref='S01',business_date='2027-04-01',parent_version='V01',
        range_id='EAST',leaf_key='K01',base_qty='100',derived_qty='120',relation='同一叶键'),**values))


def test_cutoff_and_independent_copy():
    before=deepcopy(SOURCE)
    work=copies(SOURCE)
    assert [x.derived_qty for x in work]==['100','0']
    work[0].derived_qty='110.00000001'
    report=evaluate(SOURCE,work)
    assert report['lineage']['master_snapshot']=='MASTER'
    assert report['rows'][0]['result_value']=='10.00000001'
    assert report['rows'][0]['fact_ref']=='NOW' and SOURCE==before


def test_snapshot_full_outer_join_preserves_absence():
    edits=[line(),line(source_ref='A',leaf_key='K03',base_qty='',derived_qty='0',relation='新增')]
    rows=evaluate(SOURCE,replace_snapshot(SOURCE,edits))['rows']
    assert [(r['change_type'],r['base_qty'],r['derived_qty'],r['result_value']) for r in rows]==[
        ('变化','100','120','20'),('删除','0',None,None),('新增',None,'0',None)]
    assert difference(rows,True)['inherited_count']==1
    assert difference(rows,True)['rows']==rows[:1]
    assert len(output(rows))==3
    assert evaluate(SOURCE,edits)['rows'][1]['change_type']=='不变'


def test_empty_replacement_and_empty_check_are_distinct():
    rows=evaluate(SOURCE,replace_snapshot(SOURCE,[]))['rows']
    assert len(rows)==2 and all(r['change_type']=='删除' for r in rows)
    assert difference(rows,False)['inherited_count']==0
    assert evaluate(SOURCE,[])['rate'] is None and difference([],False)['inherited_count'] is None


@pytest.mark.parametrize('changes,field',[
    (dict(derived_qty=''),'relation'),(dict(base_qty=''),'base_qty'),(dict(base_qty='999'),'base_qty'),
    (dict(derived_qty='Infinity'),'derived_qty'),(dict(range_id='OTHER'),'range_id'),
    (dict(leaf_key='K03',base_qty='',derived_qty=''),'derived_qty')])
def test_invalid_comparison_does_not_supply_zero(changes,field):
    rows=evaluate(SOURCE,[line(**changes)],preview=True)['rows']
    assert rows[0]['field']==field and rows[0]['result_value'] is None
    assert difference(rows,False)['inherited_count'] is None


def test_compensation_only_for_changed_keys():
    a=evaluate(SOURCE,copies(SOURCE))['rows']
    b=evaluate(SOURCE,[line()])['rows']
    assert compensation(a,a)==[]
    assert compensation(a,b)==[dict(range_id='EAST',leaf_key='K01',reverse='-100',apply='120')]
    assert compensation(b,[])[1]==dict(range_id='EAST',leaf_key='K02',reverse='0',apply=None)
