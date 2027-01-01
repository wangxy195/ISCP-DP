"""DP-01-012 boundary tests independent of the PostgreSQL demo clock."""
from decimal import Decimal
import pytest
from app.modules.calendar_map import CalendarLine,evaluate


def sample(*,off=(),extra=(),boundary='2027-04-01',**values):
    cfg=dict(first_week='2027-03-29',weeks=1,bu='MBG',
             locations={'DC-CN':dict(zone='Asia/Shanghai',off=off,extra=extra)},
             periods=[dict(start='2027-03-01',end=boundary,month='A',quarter='Q1',open=True),
                      dict(start='2027-04-01',end='2027-05-01',month='B',quarter='Q2',open=True)])
    source=dict(id='ROL',hash='fixture',config=cfg,upstream=dict(id='REGION',config=dict(warehouses=['DC-CN'])))
    line=dict(source_ref='S01',business_date='2027-04-01',bu='MBG',mfg_week='2027-W13',
              fiscal_month='A',days_a='3',days_b='2',week_qty='50')
    return evaluate(source,[CalendarLine(**{**line,**values})])['rows'][0]


@pytest.mark.parametrize('qty',['0','0.00000001','1','999999999999999999.99999999'])
def test_dp01012_rounding_conserves_week(qty):
    row=sample(off=['2027-03-29','2027-03-30'],days_a='1',week_qty=qty)
    assert not row['code']
    assert sum(Decimal(s['quantity']) for s in row['fiscal_slice'])==Decimal(qty)
    if qty=='1':
        assert row['result_value']=='0.33333333及0.66666667'


def test_dp01012_one_idle_month():
    row=sample(off=['2027-04-01','2027-04-02'],days_b='0')
    assert row['result_value']=='50及0' and len(row['days'])==7


@pytest.mark.parametrize('boundary,missing',[('2027-04-02','2027-04-01'),('2027-03-31','2027-03-31')])
def test_dp01012_unique_assignment(boundary,missing):
    row=sample(boundary=boundary)
    assert row['code']=='E104' and row['unassigned']==[missing] and not row['fiscal_slice']
