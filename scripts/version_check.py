"""Round-trip all S02 line contracts and review tasks, then roll back."""
from pathlib import Path
import sys
from uuid import uuid4
import psycopg
from psycopg.types.json import Jsonb
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'backend/tests/legacy'))
from app.modules import sales

with psycopg.connect(host=str(root/'.runtime/postgres'),port=15432,user='dp_runtime',dbname='dp_dev') as db:
    assert db.execute('show cluster_name').fetchone()[0]=='iscp_dp_local'
    for module in (sales,sales.channels,sales.customers,sales.demand,sales.handover,sales.calendar_map,
                   sales.cycle,sales.freeze,sales.templates,sales.submission,sales.comparison,sales.trace,sales.quality):
        prefix=getattr(module,'PREFIX','')
        line=next(cls for name,cls in vars(module).items() if name.endswith('Line') and hasattr(cls,'model_fields'))
        key=uuid4()
        doc=dict(base=0,round=0,source_hash='test',editors=['editor'],lines=[line(source_ref='A').model_dump()])
        db.execute("""INSERT INTO dp.sale_version(id,model,region,rev,state,doc)
                   VALUES(%s,'ROUNDTRIP',%s,1,'DRAFT',%s)""",(key,prefix+'TEST',Jsonb(doc)))
        doc.update(round=1,task=dict(id=str(uuid4()),rev=1,owner=None,submitter='editor',round=1,
                   due='2027-01-05T17:00:00+08:00',remind='2027-01-05T15:00:00+08:00'))
        db.execute("UPDATE dp.sale_version SET doc=%s,state='REVIEW',rev=2 WHERE id=%s",(Jsonb(doc),key))
        assert db.execute('SELECT doc FROM dp.sale_version WHERE id=%s FOR UPDATE SKIP LOCKED',(key,)).fetchone()[0]==doc
        print('PASS',sales.FEATURES[prefix])
    db.rollback()
