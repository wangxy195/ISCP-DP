"""DP-01-007 test scoped local dates, UTC ordering and frozen calendars."""
import pytest
from app.modules.cycle import CycleLine,evaluate


def sample(*,off=(),extra=(),zone='Asia/Shanghai',opened=True,second='2027-04-01',**values):
    cfg=dict(bu='MBG',locations={'DC':dict(zone=zone,off=off,extra=extra)},
             periods=[dict(start='2027-03-01',end='2027-06-01',open=opened)])
    segments=[dict(start='2027-03-01',end='2027-04-01',id='old'),
              dict(start=second,end='2027-05-01',id='new')]
    source=dict(id='SOP',hash='fixture',config=dict(location='DC',segments=segments),
                upstream=dict(id='ROL',config=cfg))
    line=dict(source_ref='S01',business_date='2027-04-01',bu='MBG',cycle_id='M04',
              stage='销售申报',cutoff='16日',lock='18日',review='20日')
    return evaluate(source,[CycleLine(**{**line,**values})])['rows'][0]


def test_dp01007_local_dates():
    row=sample(cutoff='2027-04-15T16:01Z',lock='2027-04-16T15:59Z')
    assert row['result_value']=='0' and row['segment']=='new'
    assert sample(cutoff='2027-04-16T15:59Z',lock='2027-04-16T16:01Z')['result_value']=='1'
    assert sample(business_date='2027-03-31')['segment']=='old'


@pytest.mark.parametrize('args,code',[
    (dict(cutoff='2027-04-16T10:00Z',lock='2027-04-16T18:00+08:00'),'E109'),
    (dict(review='17日'),'E109'),(dict(cutoff='31日'),'E109'),
    (dict(second='2027-04-02'),'E104'),(dict(second='2027-03-31',business_date='2027-03-31'),'E104'),
    (dict(opened=False),'E105'),(dict(off=['2027-04-16']),'E109'),
    (dict(cutoff='2027-04-16T18:00'),'E109'),(dict(cutoff='2027-04-16T18:00+08:60'),'E109'),
    (dict(zone='Invalid/Test'),'E104')])
def test_dp01007_block(args,code):
    assert sample(**args)['code']==code


def test_dp01007_shift_and_makeup():
    r=sample(off=['2027-04-16'],extra=['2027-04-17'])
    assert r['rule']=='R04' and r['shifted_days']==1 and r['result_value']=='1'
    r=sample(zone='America/New_York',business_date='2027-03-01',cutoff='13日',lock='16日')
    assert r['cutoff_at']=='2027-03-15T22:00:00+00:00'
