"""V017. Preserve the SQL interface while replacing snapshot columns with FKs."""
from pathlib import Path
import os
import psycopg

def migrate(db,table):
    physical=table+'_header'
    fields=db.execute("""SELECT a.attname,a.atttypid='jsonb'::regtype,pg_get_expr(d.adbin,d.adrelid),
             has_column_privilege('dp_runtime',a.attrelid,a.attname,'UPDATE')
             FROM pg_attribute a LEFT JOIN pg_attrdef d ON a.attrelid=d.adrelid AND a.attnum=d.adnum
             WHERE a.attrelid=%s::regclass AND a.attnum>0 AND NOT a.attisdropped ORDER BY a.attnum""",
             ('dp.'+table,)).fetchall()
    pk=db.execute("""SELECT a.attname FROM pg_constraint c JOIN pg_attribute a
        ON a.attrelid=c.conrelid AND a.attnum=ANY(c.conkey)
        WHERE c.contype='p' AND c.conrelid=%s::regclass""",('dp.'+table,)).fetchall()
    insert=db.execute("SELECT has_table_privilege('dp_runtime',%s,'INSERT')",('dp.'+table,)).fetchone()[0]
    assert pk and table.isidentifier() and all(k.isidentifier() for k,*_ in fields)
    db.execute(f'ALTER TABLE dp.{table} RENAME TO {physical}')
    projections,columns,values,mutable,updates=[],[],[],[],[]
    for name,snapshot,default,writable in fields:
        key=name+'_set_id' if snapshot else name
        expression=f'NEW."{name}"'
        if snapshot:
            db.execute(f"""ALTER TABLE dp.{physical} ALTER COLUMN "{name}" TYPE bigint
                        USING dp.store_evidence('{table}.{name}',"{name}")""")
            db.execute(f'ALTER TABLE dp.{physical} RENAME COLUMN "{name}" TO "{key}"')
            db.execute(f'ALTER TABLE dp.{physical} ADD FOREIGN KEY ("{key}") REFERENCES dp.evidence_set')
            expression=f"""dp.store_evidence('{table}.{name}',NEW."{name}")"""
            projections.append(f'dp.read_evidence("{key}") AS "{name}"')
        else:
            projections.append(f'"{name}"')
        columns.append(f'"{key}"')
        values.append(expression)
        if writable:
            mutable.append(f'"{name}"')
            if snapshot:
                expression=f'CASE WHEN OLD."{name}" IS NOT DISTINCT FROM NEW."{name}" THEN "{key}" ELSE {expression} END'
            updates.append(f'"{key}"={expression}')
            db.execute(f'REVOKE UPDATE("{key}") ON dp.{physical} FROM dp_runtime')
    db.execute(f'REVOKE ALL ON dp.{physical} FROM dp_runtime')
    db.execute(f'CREATE VIEW dp.{table} AS SELECT {",".join(projections)} FROM dp.{physical}')
    db.execute(f'GRANT SELECT ON dp.{table} TO dp_runtime,dp_reader')
    for name,snapshot,default,writable in fields:
        if default:
            db.execute(f'ALTER VIEW dp.{table} ALTER COLUMN "{name}" SET DEFAULT {default}')
    if not insert and not updates:
        return
    commands=[]
    if insert:
        db.execute(f'GRANT INSERT ON dp.{table} TO dp_runtime')
        commands.append(f"""IF TG_OP='INSERT' THEN
           INSERT INTO dp.{physical} ({','.join(columns)}) VALUES ({','.join(values)});
           RETURN NEW;
        END IF;""")
    if updates:
        db.execute(f'GRANT UPDATE({",".join(mutable)}) ON dp.{table} TO dp_runtime')
        where=' AND '.join(f'"{k}"=OLD."{k}"' for k, in pk)
        commands.append(f"""IF TG_OP='UPDATE' THEN
           UPDATE dp.{physical} SET {','.join(updates)} WHERE {where};
           RETURN NEW;
        END IF;""")
    db.execute(f"""CREATE FUNCTION dp.write_{table}() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
        SET search_path=pg_catalog AS $$ BEGIN {' '.join(commands)}
        RAISE EXCEPTION 'Operation not supported'; END $$""")
    db.execute(f'REVOKE ALL ON FUNCTION dp.write_{table} FROM PUBLIC')
    db.execute(f"""CREATE TRIGGER write_snapshot INSTEAD OF INSERT OR UPDATE ON dp.{table}
        FOR EACH ROW EXECUTE FUNCTION dp.write_{table}()""")

with psycopg.connect(host=os.environ['DP_SOCKET'],user='dp_admin',port=15433 if os.getenv("DP_TEST_CLUSTER") else 15432,dbname='dp_dev') as db:
    assert db.execute('show cluster_name').fetchone()[0]=='iscp_dp_local'
    db.execute("SET LOCAL lock_timeout='10s'")
    db.execute("SET LOCAL ROLE dp_migrate")
    db.execute(Path(__file__).with_name('V017__evidence.sql').read_text())
    for name in ['mapping_draft','mapping_revision','mapping_preview','mapping_policy','fact_snapshot',
                 'mapping_import','mapping_check','mapping_action','mapping_publication','report_snapshot',
                 'report_export','resolution','sale_action','sale_check','sale_event']:
        migrate(db,name)
    db.execute("RESET ROLE")
    db.execute("GRANT SELECT ON ALL TABLES IN SCHEMA dp TO dp_reader")
