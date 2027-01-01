BEGIN;
SET ROLE dp_migrate;
ALTER TABLE dp.sale_version RENAME TO version_header;
REVOKE ALL PRIVILEGES ON dp.version_header FROM dp_runtime;
REVOKE UPDATE(rev,state,doc,source_id) ON dp.version_header FROM dp_runtime;
ALTER TABLE dp.version_header
 ADD COLUMN base integer, ADD COLUMN source_hash text, ADD COLUMN round integer,
 ADD COLUMN job uuid, ADD COLUMN requested_by text, ADD COLUMN report_id uuid;
CREATE TABLE planning.version_editor(
 version_id uuid REFERENCES dp.version_header, position int, actor text NOT NULL,
 PRIMARY KEY(version_id,position), UNIQUE(version_id,actor));
CREATE TABLE planning.version_task(
 version_id uuid PRIMARY KEY REFERENCES dp.version_header, id uuid UNIQUE NOT NULL,
 rev integer, owner text, submitter text, round integer, due text, remind text,
 decision text, note text, confirmed_by text, confirmed_report uuid, confirmed_rev integer);
CREATE TABLE planning.version_parent(
 version_id uuid PRIMARY KEY REFERENCES dp.version_header, parent_version text, cutoff text,
 unit text,bucket text,currency text,master_snapshot text,source_id text,snapshot text,source_hash text);
CREATE TABLE planning.parent_fact(
 version_id uuid REFERENCES planning.version_parent ON DELETE CASCADE,leaf text,
 quantity numeric,ref text,"at" text, PRIMARY KEY(version_id,leaf));
-- Incoming strings must retain invalid values until the business checks have run.
DO $schema$
DECLARE spec record; col text; ddl text;
BEGIN
 FOR spec IN SELECT * FROM (VALUES
 ('market','country_code region_code sku_code day_key sales_region launch_date demand_date channel dc'),
 ('channel','transaction_line channel_key day_key store_id transaction_type channel_id ticket_id original_line original_version'),
 ('customer','sold_to_id group_key period group_id child_a child_b group_target unit'),
 ('demand','origin demand_type unit quantity units_per_box measure_kind included parent_ref'),
 ('handover','person post data_scope outgoing successor handover_at'),
 ('calendar','bu mfg_week fiscal_month days_a days_b week_qty location'),
 ('cycle','bu cycle_id stage cutoff lock review'),
 ('freeze','version_type bucket role ordinal frozen applicant object_id quantity expires_at'),
 ('template','bu template_id rule_item default_window bu_window category_window valid_from valid_to'),
 ('submission','cycle_id level_id responsibility plan_level submit_level child_count submitter auditor mode'),
 ('comparison','parent_version range_id leaf_key base_qty derived_qty relation'),
 ('audit','object_id revision request_no before_value after_value request_ref'),
 ('quality','master_version object_id validity expected unique_valid missing')
 ) AS dimensions(domain,fields) LOOP
  ddl:=format('CREATE TABLE planning.%I (version_id uuid REFERENCES dp.version_header, position int, source_ref text, business_date text',spec.domain||'_line');
  FOREACH col IN ARRAY string_to_array(spec.fields,' ') LOOP
   ddl:=ddl||format(', %I %s',col,CASE WHEN col='included' THEN 'boolean' ELSE 'text' END);
  END LOOP;
  EXECUTE ddl||',PRIMARY KEY(version_id,position))';
 END LOOP;
END $schema$;

CREATE FUNCTION planning.line_table(region text) RETURNS text LANGUAGE sql IMMUTABLE AS $$
 SELECT CASE WHEN position(':' in region)>0 THEN split_part(region,':',1) ELSE 'market' END||'_line'
$$;
CREATE FUNCTION planning.read_lines(region text,vid uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE result jsonb;
BEGIN
 EXECUTE format('SELECT jsonb_agg(to_jsonb(l)-''version_id''-''position'' ORDER BY position)
 FROM planning.%I l WHERE version_id=$1',planning.line_table(region)) INTO result USING vid;
 RETURN coalesce(result,'[]');
END $$;
REVOKE ALL ON FUNCTION planning.read_lines FROM PUBLIC;
GRANT EXECUTE ON FUNCTION planning.read_lines TO dp_runtime,dp_reader;

CREATE VIEW dp.sale_version AS
SELECT h.id,h.model,h.region,h.source_id,h.rev,h.state,
 jsonb_strip_nulls(jsonb_build_object('base',h.base,'source_hash',h.source_hash,'round',h.round,
 'job',h.job,'requested_by',h.requested_by,'report_id',h.report_id))
 ||jsonb_build_object('lines',planning.read_lines(h.region,h.id),'editors',
   (SELECT jsonb_agg(actor ORDER BY position) FROM planning.version_editor WHERE version_id=h.id))
 ||coalesce((SELECT jsonb_build_object('task',
    (to_jsonb(t)-ARRAY['version_id','decision','note','confirmed_by','confirmed_report','confirmed_rev'])
    ||CASE WHEN decision IS NULL THEN '{}'::jsonb ELSE jsonb_build_object('decision',decision,'note',note) END
    ||CASE WHEN confirmed_by IS NULL THEN '{}'::jsonb ELSE jsonb_build_object('mbg_confirmation',
      jsonb_build_object('actor',confirmed_by,'report_id',confirmed_report,'rev',confirmed_rev)) END)
    FROM planning.version_task t WHERE t.version_id=h.id),'{}')
 ||coalesce((SELECT jsonb_build_object('parent',
    (to_jsonb(p)-ARRAY['version_id','unit','bucket','currency'])
    ||jsonb_build_object('parameters',jsonb_build_object('unit',unit,'bucket',bucket,'currency',currency),
    'facts',coalesce((SELECT jsonb_object_agg(leaf,jsonb_build_object('leaf',leaf,'quantity',quantity::text,'ref',ref,'at',"at"))
    FROM planning.parent_fact f WHERE f.version_id=h.id),'{}')))
    FROM planning.version_parent p WHERE p.version_id=h.id),'{}') AS doc,h.created
FROM dp.version_header h;

CREATE FUNCTION planning.save_version() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE d jsonb:=NEW.doc; t jsonb:=d->'task'; p jsonb:=d->'parent'; rel text:=planning.line_table(NEW.region);
BEGIN
 IF TG_OP='INSERT' THEN
   INSERT INTO dp.version_header(id,model,region,source_id,rev,state,created)
   VALUES(NEW.id,NEW.model,NEW.region,NEW.source_id,NEW.rev,NEW.state,coalesce(NEW.created,clock_timestamp()));
 END IF;
 UPDATE dp.version_header SET rev=NEW.rev,state=NEW.state,source_id=NEW.source_id,
 base=(d->>'base')::int,source_hash=d->>'source_hash',round=(d->>'round')::int,
 job=(d->>'job')::uuid,requested_by=d->>'requested_by',report_id=(d->>'report_id')::uuid WHERE id=NEW.id;
 DELETE FROM planning.version_editor WHERE version_id=NEW.id;
 INSERT INTO planning.version_editor SELECT NEW.id,n,actor FROM jsonb_array_elements_text(d->'editors') WITH ORDINALITY e(actor,n);
 DELETE FROM planning.version_task WHERE version_id=NEW.id;
 IF t IS NOT NULL THEN
  INSERT INTO planning.version_task VALUES(NEW.id,(t->>'id')::uuid,(t->>'rev')::int,t->>'owner',t->>'submitter',
  (t->>'round')::int,t->>'due',t->>'remind',t->>'decision',t->>'note',t#>>'{mbg_confirmation,actor}',
  (t#>>'{mbg_confirmation,report_id}')::uuid,(t#>>'{mbg_confirmation,rev}')::int);
 END IF;
 DELETE FROM planning.version_parent WHERE version_id=NEW.id;
 IF p IS NOT NULL THEN
  INSERT INTO planning.version_parent VALUES(NEW.id,p->>'parent_version',p->>'cutoff',p#>>'{parameters,unit}',
   p#>>'{parameters,bucket}',p#>>'{parameters,currency}',p->>'master_snapshot',p->>'source_id',p->>'snapshot',p->>'source_hash');
  INSERT INTO planning.parent_fact SELECT NEW.id,key,(value->>'quantity')::numeric,value->>'ref',value->>'at' FROM jsonb_each(p->'facts');
 END IF;
 EXECUTE format('DELETE FROM planning.%I WHERE version_id=$1',rel) USING NEW.id;
 EXECUTE format('INSERT INTO planning.%1$I SELECT (jsonb_populate_record(NULL::planning.%1$I,
  line||jsonb_build_object(''version_id'',$1,''position'',n))).* FROM jsonb_array_elements($2) WITH ORDINALITY l(line,n)',rel)
 USING NEW.id,d->'lines';
 IF (SELECT doc FROM dp.sale_version WHERE id=NEW.id) IS DISTINCT FROM d THEN
  RAISE EXCEPTION 'Version fields differ after relational conversion';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER write_version INSTEAD OF INSERT OR UPDATE ON dp.sale_version
 FOR EACH ROW EXECUTE FUNCTION planning.save_version();
UPDATE dp.sale_version v SET doc=h.doc FROM dp.version_header h WHERE h.id=v.id;
ALTER TABLE dp.version_header DROP COLUMN doc;
GRANT SELECT,INSERT,UPDATE(rev,state,doc,source_id) ON dp.sale_version TO dp_runtime;
GRANT SELECT ON dp.sale_version TO dp_reader;
RESET ROLE;
GRANT SELECT ON ALL TABLES IN SCHEMA planning TO dp_reader;
COMMIT;
