"""DP-01-011. Submission units, role escalation, overlap and scope boundaries."""
import pytest
from app.modules.submission import SubmissionLine,evaluate,tasks,difference,impact

SOURCE=dict(id='FLOW',hash='H',config=dict(submitters=['A','B'],auditors=['A','C'],submitter='A',
    auditor='C',escalate_to='lead',ranges={
        'E1':dict(customer='C1',machine='M1',configs=['A','B','C']),
        'E2':dict(customer='C1',machine='M2',configs=['D','E','F']),
        'E3':dict(customer='C2',machine='M1',configs=['G','H','I']),
        'E4':dict(customer='C1',machine='M1',configs=['A','B','C'])}),
    upstream=dict(id='SOP',config=dict(segments=[dict(id='A',start='2027-03-01',end='2027-04-01'),
                                               dict(id='B',start='2027-04-01',end='2027-06-01')])))


def line(ref='S01',scope='E1',parent=False,**kw):
    return SubmissionLine(**dict(dict(source_ref=ref,business_date='2027-04-01',cycle_id='2027-04',
        level_id='CUSTOMER' if parent else 'MODEL',responsibility=scope,plan_level='SKU',
        submit_level='客户' if parent else '机型',child_count='3'),**kw))


def test_group_by_customer_model_cycle_and_keep_all_references():
    q=evaluate(SOURCE,[line('B','E4'),line('A'),line('A'),line('M','E2'),line('C','E3'),
                       line('D',cycle_id='2027-03',business_date='2027-03-31')])
    assert q['duplicates']==1 and q['passed']==5
    result=tasks(q['rows'])
    assert len(result)==4 and sum(int(r['result_value']) for r in result)==4
    target=next(r for r in result if r['unit']=='2027-04/C1/M1')
    assert set(target['source_refs'])=={'A','B'} and target['configs']==['A','B','C']
    assert target['segment']=='B' and target['source_ref']=='B'


def test_parent_rollup_does_not_dispatch_or_conflict():
    rows=evaluate(SOURCE,[line(),line('R',parent=True,mode='只读汇总')])['rows']
    assert [r['result_value'] for r in rows]==['1','0']
    assert len(tasks(rows))==1 and difference(rows,[],False)['overlap_count']==0
    assert not tasks(rows[1:])


def test_different_customer_unaffected_and_only_direct_conflicts_linked():
    children=[line(str(i)) for i in range(15)]
    q=evaluate(SOURCE,children+[line('P','E2',True),line('O','E3')])
    assert q['errors']==16 and q['passed']==1
    overlap=difference(q['rows'],[],True)
    assert overlap['total']==16 and overlap['overlap_count']==1
    assert all(17 in r['conflict'] and r['row'] in r['conflict'] for r in overlap['rows'])


@pytest.mark.parametrize('kw,field',[({'submitter':''},'submitter'),({'auditor':''},'auditor'),
    ({'auditor':'A'},'auditor'),({'submitter':'unknown'},'submitter')])
def test_vacancy_escalation(kw,field):
    q=evaluate(SOURCE,[line(**kw)])
    assert q['errors']==1 and q['rows'][0]['field']==field
    assert q['escalations'][0]['target']=='lead' and not tasks(q['rows'])
    assert difference(q['rows'],[],False)['overlap_count'] is None


def test_role_conflict_and_revision_impact():
    rows=evaluate(SOURCE,[line(),line('S02',submitter='B')])['rows']
    assert all(r['code']=='E103' for r in rows)
    current=evaluate(SOURCE,[line(submitter='B')])['rows']
    prior=evaluate(SOURCE,[line()])['rows']
    assert impact(current,prior)==[dict(unit='2027-04/C1/M1',batch='FB-2027-04')]
    assert impact(current,current)==[]


def test_unverified_input_and_scope_boundaries():
    q=evaluate(SOURCE,[line(child_count='4'),line('bad','X'),line('past',business_date='2027-06-01',cycle_id='2027-06')])
    assert q['errors']==3 and not tasks(q['rows'])
    assert difference([],[],False)['overlap_count'] is None


def test_assignment_must_be_eligible_in_scope():
    from copy import deepcopy
    source=deepcopy(SOURCE)
    source['config']['ranges']['E1'].update(submitter='B',submitters=['B'])
    assert evaluate(source,[line()])['rows'][0]['submitter']=='B'
    q=evaluate(source,[line(submitter='A')])
    assert q['rows'][0]['code']=='E101' and q['escalations'][0]['target']=='lead'
