"""DP-09-005 authoritative input and reference-only projection."""
import pytest
from app.modules import business_audit as audit


def source(before='100',after='130',status='success',at='16:00'):
    action=dict(source_ref='S01',object_id='PLAN',revision='R1',request_no='Q9',
                before_value=before,after_value=after,operator='op',principal='owner',
                change_reason='test',occurred_at='2027-04-01T'+at+':00+08:00',
                audit_action='编辑',diff_ref='D9',status=status)
    return dict(id='LOG',hash='HASH',upstream=dict(id='BASE'),snapshot_id=10,
                config=dict(day='2027-04-01',cutoff='2027-04-01T16:00:00+08:00',actions=[action]))


def line(**patch):
    return audit.AuditLine(**dict(dict(source_ref='S01',business_date='2027-04-01',
        k01='DEMO1',k02='DEMO2',k03='DEMO3',x01='100',x02='130',x03='Q9'),**patch))


def test_controlled_reference():
    row=audit.evaluate(source(),[line()])['rows'][0]
    assert row['result_value']=='30' and row['operator']!=row['principal']
    record=audit.output([row])[0]
    assert record['diff_ref']=='D9' and not {'raw','before_value','after_value','result_value'} & record.keys()


@pytest.mark.parametrize('before,after,delta',[(None,'130',None),('0','130','130'),
    ('100','0','-100'),('100','100','0'),('100.00000001','100','-0.00000001')])
def test_before_value(before,after,delta):
    rows=audit.evaluate(source(before,after),[line(x01=before or '',x02=after)])['rows']
    assert rows[0]['result_value']==delta
    assert audit.difference(rows,True)['total']==int(before is None)


def test_failed_and_late():
    for item in [source(status='failed'),source(at='16:01')]:
        result=audit.evaluate(item,[line()])
        assert result['errors']==1 and result['rows'][0]['result_value'] is None


def test_duplicates_and_conflicts():
    assert audit.evaluate(source(),[line(),line()])['duplicates']==1
    rows=audit.evaluate(source(),[line(),line(x02='135')])['rows']
    assert all(r['code']=='E103' and r['conflict']==[2,3] for r in rows)
    assert audit.difference(rows,False)['missing_count'] is None


def test_no_sample():
    assert audit.evaluate(source(),[])['rate'] is None
    assert audit.difference([],False)['missing_count'] is None


def test_missing_is_not_zero():
    assert audit.evaluate(source('0'),[line(x01='')])['errors']==1
    assert audit.evaluate(source(None),[line(x01='0')])['errors']==1


def test_source_conflict_is_not_last_write_wins():
    item=source()
    actions=item['config']['actions']
    actions.append(dict(actions[0],operator='other'))
    assert audit.evaluate(item,[line()])['rows'][0]['code']=='E103'


def test_failed_retry_does_not_displace_success():
    item=source()
    actions=item['config']['actions']
    actions.append(dict(actions[0],status='failed'))
    assert audit.evaluate(item,[line()])['rows'][0]['result_value']=='30'


def test_reason_required_on_source():
    item=source()
    item['config']['actions'][0]['change_reason']=''
    assert audit.evaluate(item,[line()])['rows'][0]['code']=='E102'
