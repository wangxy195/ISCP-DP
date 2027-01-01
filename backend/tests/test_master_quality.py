"""DP-10-005 independent keys, lifecycle and evidence."""
from app.modules import master_quality as q
import pytest


def source(keys=('A','B'),paths=()):
    return dict(id='demo',snapshot_id=1,version_code='V08',hash='h',
                config=dict(day='2027-04-01',cutoff='2027-04-01T16:00:00+08:00',
                            owner='demo',expected={'PLAN':keys},paths=paths,window='APR'))


def path(key='A',name='P',at='16:00',start='2027-04-01',end='2027-05-01'):
    return dict(key=key,path=name,at='2027-04-01T'+at+':00+08:00',start=start,end=end)


def line(**kwargs):
    raw=dict(source_ref='S01',business_date='2027-04-01',k01='DEMO1',k02='DEMO2',k03='DEMO3',x01='2',x02='1',x03='1')
    return q.QualityLine(**{**raw,**kwargs})


def test_left_join_and_duplicate_paths():
    row=q.evaluate(source(['A','B','B'],[path(),path(),path('C')]),[line()])['rows'][0]
    assert row['result_value']=='0.5' and row['missing_keys']==['B'] and row['blocked']


@pytest.mark.parametrize('p',[path(at='16:01'),path(start='2027-04-02'),path(end='2027-04-01')])
def test_excluded(p):
    row=q.evaluate(source(paths=[p]),[line(x02='0',x03='2')])['rows'][0]
    assert row['missing_count']==2 and row['result_value']=='0'


def test_multiple():
    r=q.evaluate(source(paths=[path(),path(name='Q'),path('B')]),[line(x03='0')])['rows'][0]
    assert r['multiple_keys']=={'A':['P','Q']} and r['blocked'] and r['missing_count']==0


def test_empty_inventory_is_not_zero_coverage():
    result=q.evaluate(source([]),[line(x01='0',x02='0',x03='0')])
    r=result['rows'][0]
    assert r['rule']=='R04' and r['result_value'] is None and result['blocked'] and result['errors']==1


def test_no_sample():
    result=q.evaluate(source(),[])
    assert result['blocked'] and result['rate'] is None and q.difference([],False)['missing_count'] is None


@pytest.mark.parametrize('patch',[dict(k01='V09'),dict(k03='MAY'),dict(x02='2'),dict(x03='0')])
def test_untrusted_totals_and_window(patch):
    r=q.evaluate(source(paths=[path()]),[line(**patch)])['rows'][0]
    assert r['blocked'] and r['code']=='E104' and r['result_value'] is None


def test_duplicates():
    result=q.evaluate(source(paths=[path()]),[line(),line()])
    assert result['duplicates']==1 and result['passed']==1
    rows=q.evaluate(source(paths=[path()]),[line(),line(x02='2')])['rows']
    assert all(r['code']=='E103' for r in rows) and q.difference(rows,False)['missing_count'] is None


def test_clean():
    report=q.evaluate(source(paths=[path(),path('B')]),[line(x02='2',x03='0')])
    assert report['rows'][0]['result_value']=='1' and not report['blocked']
