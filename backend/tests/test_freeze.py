"""DP-01-008 boundary checks for cycle positions, roles and time-boxed grants."""
from datetime import datetime,timedelta,timezone
import pytest
from app.modules import freeze

NOW=datetime(2027,1,1,tzinfo=timezone.utc)
UNTIL=(NOW+timedelta(hours=1)).isoformat()


def fixture():
    source=dict(id='WIN',instant=NOW,expires=NOW+timedelta(days=1),hash='test',
        config=dict(first={'new':2},last=6,roles={'销售':['editor'],'观察员':[]},unit='A',batch='F'),
        upstream=dict(id='CYCLE',config=dict(segments=[dict(start='2027-04-01',end='2027-05-01',id='new')])))
    raw=dict(source_ref='S01',business_date='2027-04-01',version_type='工作版',bucket='B03',
             role='销售',ordinal='2',frozen='2',applicant='销售')
    return source,raw


def sample(**overrides):
    source,raw=fixture()
    return freeze.evaluate(source,[freeze.FreezeLine(**{**raw,**overrides})])['rows'][0]


@pytest.mark.parametrize('count,band,result',[('2','冻结','只读'),('1','半冻结','只读'),('0','自由','可编辑')])
def test_dp01008_position(count,band,result):
    r=sample(frozen=count)
    assert r['freeze_band']==band and r['result_value']==result


@pytest.mark.parametrize('state',['已确认','发布版'])
def test_dp01008_immutable(state):
    r=sample(version_type=state,frozen='0')
    assert r['rule']=='R04' and r['actions']==['derive']
    assert not sample(version_type=state,frozen='0',role='观察员',applicant='观察员')['actions']


@pytest.mark.parametrize('bad',[dict(object_id='B'),dict(quantity='0'),dict(quantity='1.5'),dict(expires_at=NOW.isoformat()),
    dict(expires_at='2027-01-01T01:00'),dict(expires_at='2027-01-05T00:00Z'),dict(frozen='0'),dict(version_type='发布版')])
def test_dp01008_invalid_grant(bad):
    r=sample(**{**dict(frozen='1',object_id='A',quantity='7',expires_at=UNTIL),**bad})
    assert r['code']=='E109' and not r['actions']


def test_dp01008_expiry_preserves_snapshot():
    r=sample(frozen='1',object_id='A',quantity='7',expires_at=UNTIL)
    assert not freeze.current(r,datetime.fromisoformat(UNTIL))['actions']
    assert r['actions']==['limited_edit']
    assert freeze.impact([], [r])==[dict(unit='A',batch='F')]


@pytest.mark.parametrize('bad',[dict(ordinal='0'),dict(bucket='B01'),dict(frozen='6'),dict(business_date='2027-05-01')])
def test_dp01008_invalid_position(bad):
    assert sample(**bad)['code']


@pytest.mark.parametrize('second',[dict(bucket='B04',ordinal='3',frozen='1'),
                                   dict(business_date='2027-03-30',bucket='B02')])
def test_dp01008_mixed_windows(second):
    source,raw=fixture()
    source['config']['first']['old']=1
    source['upstream']['config']['segments'].append(dict(id='old',start='2027-03-01',end='2027-04-01'))
    report=freeze.evaluate(source,[freeze.FreezeLine(**raw),freeze.FreezeLine(**{**raw,**second,'source_ref':'S02'})])
    assert report['errors']==2
    assert all(r['code']=='E103' and r['field']=='frozen' for r in report['rows'])
