-- Typed detail tables for the product model and variable audit/report evidence.
CREATE TABLE dp.evidence_set(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 origin text NOT NULL, created_at timestamptz NOT NULL DEFAULT clock_timestamp());
CREATE TABLE dp.evidence_field(
 set_id bigint REFERENCES dp.evidence_set ON DELETE CASCADE,
 path text[] NOT NULL, parent_path text[], field_name text, ordinal integer,
 kind text NOT NULL CHECK(kind IN ('object','array','null','string','boolean','number')),
 text_value text, number_value numeric, boolean_value boolean,
 PRIMARY KEY(set_id,path),
 FOREIGN KEY(set_id,parent_path) REFERENCES dp.evidence_field DEFERRABLE INITIALLY DEFERRED,
 CHECK((text_value IS NOT NULL)=(kind='string')),
 CHECK((number_value IS NOT NULL)=(kind='number')),
 CHECK((boolean_value IS NOT NULL)=(kind='boolean')));
CREATE INDEX evidence_members ON dp.evidence_field(set_id,parent_path);
CREATE TABLE dp.revision_path(
 set_id bigint REFERENCES dp.evidence_set, ordinal int, path_id text NOT NULL, sku text NOT NULL,
 mtm text NOT NULL, valid_from date NOT NULL, valid_to date NOT NULL,
 PRIMARY KEY(set_id,ordinal), UNIQUE(set_id,path_id), CHECK(valid_from<valid_to));
CREATE TABLE dp.revision_substitution(
 set_id bigint REFERENCES dp.evidence_set, ordinal int, from_sku text NOT NULL, to_sku text NOT NULL,
 valid_from date NOT NULL, valid_to date NOT NULL, approval_ref text NOT NULL,
 PRIMARY KEY(set_id,ordinal), CHECK(valid_from<valid_to));
CREATE TABLE dp.product_fact(
 set_id bigint REFERENCES dp.evidence_set, ordinal int, id text NOT NULL, sku text NOT NULL,
 day date NOT NULL, qty numeric NOT NULL, PRIMARY KEY(set_id,ordinal));
CREATE TABLE dp.export_column(
 set_id bigint REFERENCES dp.evidence_set, ordinal int, field_name text NOT NULL, PRIMARY KEY(set_id,ordinal));
CREATE TABLE dp.catalog_sku(
 set_id bigint REFERENCES dp.evidence_set,sku text,valid_from date,valid_to date,required_order int,
 color text,memory_gb integer,storage_gb integer,PRIMARY KEY(set_id,sku));
CREATE TABLE dp.catalog_parent(
 set_id bigint REFERENCES dp.evidence_set,mtm text,family text,model_code text,valid_from date,valid_to date,
 PRIMARY KEY(set_id,mtm));
CREATE TABLE dp.catalog_eligibility(
 set_id bigint,sku text,ordinal int,mtm text,PRIMARY KEY(set_id,sku,ordinal),
 FOREIGN KEY(set_id,sku) REFERENCES dp.catalog_sku,FOREIGN KEY(set_id,mtm) REFERENCES dp.catalog_parent);

CREATE FUNCTION dp.evidence_value(s bigint,p text[]) RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE r dp.evidence_field; result jsonb;
BEGIN
 SELECT * INTO STRICT r FROM dp.evidence_field WHERE set_id=s AND path=p;
 CASE r.kind
 WHEN 'array' THEN
  SELECT jsonb_agg(CASE kind WHEN 'string' THEN to_jsonb(text_value) WHEN 'number' THEN to_jsonb(number_value)
     WHEN 'boolean' THEN to_jsonb(boolean_value) WHEN 'null' THEN 'null'::jsonb ELSE dp.evidence_value(s,path) END ORDER BY ordinal)
  INTO result FROM dp.evidence_field WHERE set_id=s AND parent_path=p;
  RETURN coalesce(result,'[]');
 WHEN 'object' THEN
  SELECT jsonb_object_agg(field_name,CASE kind WHEN 'string' THEN to_jsonb(text_value) WHEN 'number' THEN to_jsonb(number_value)
     WHEN 'boolean' THEN to_jsonb(boolean_value) WHEN 'null' THEN 'null'::jsonb ELSE dp.evidence_value(s,path) END)
  INTO result FROM dp.evidence_field WHERE set_id=s AND parent_path=p;
  RETURN coalesce(result,'{}');
 WHEN 'string' THEN RETURN to_jsonb(r.text_value);
 WHEN 'number' THEN RETURN to_jsonb(r.number_value);
 WHEN 'boolean' THEN RETURN to_jsonb(r.boolean_value);
 ELSE RETURN 'null'::jsonb;
 END CASE;
END $$;

CREATE FUNCTION dp.read_evidence(s bigint) RETURNS jsonb
LANGUAGE plpgsql STABLE STRICT SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE source text; result jsonb;
BEGIN
 SELECT origin INTO STRICT source FROM dp.evidence_set WHERE id=s;
 CASE source
 WHEN 'mapping_revision.paths' THEN
  SELECT jsonb_agg(to_jsonb(r)-'set_id'-'ordinal' ORDER BY ordinal) INTO result FROM dp.revision_path r WHERE set_id=s;
 WHEN 'mapping_revision.substitutions' THEN
  SELECT jsonb_agg(to_jsonb(r)-'set_id'-'ordinal' ORDER BY ordinal) INTO result FROM dp.revision_substitution r WHERE set_id=s;
 WHEN 'mapping_policy.facts','fact_snapshot.facts' THEN
  SELECT jsonb_agg(to_jsonb(r)-'set_id'-'ordinal' ORDER BY ordinal) INTO result FROM dp.product_fact r WHERE set_id=s;
 WHEN 'report_export.fields' THEN
  SELECT jsonb_agg(field_name ORDER BY ordinal) INTO result FROM dp.export_column WHERE set_id=s;
 WHEN 'mapping_draft.catalog' THEN
  SELECT jsonb_build_object(
   'skus',jsonb_object_agg(sku,jsonb_build_array(valid_from,valid_to)),
   'required_skus',coalesce(jsonb_agg(sku ORDER BY required_order) FILTER(WHERE required_order IS NOT NULL),'[]'),
   'attributes',coalesce(jsonb_object_agg(sku,jsonb_build_object('color',color,'memory_gb',memory_gb,'storage_gb',storage_gb))
     FILTER(WHERE color IS NOT NULL),'{}'),
   'parents',(SELECT jsonb_object_agg(mtm,jsonb_build_object('family',family,'model_code',model_code,'start',valid_from,'end',valid_to))
      FROM dp.catalog_parent WHERE set_id=s),
   'eligible',(SELECT jsonb_object_agg(sku,items) FROM
      (SELECT sku,jsonb_agg(mtm ORDER BY ordinal) items FROM dp.catalog_eligibility WHERE set_id=s GROUP BY sku) e))
   INTO result FROM dp.catalog_sku WHERE set_id=s;
 ELSE RETURN dp.evidence_value(s,'{}');
 END CASE;
 RETURN coalesce(result,'[]');
END $$;

CREATE FUNCTION dp.store_evidence(source text,doc jsonb) RETURNS bigint
LANGUAGE plpgsql STRICT SET search_path=pg_catalog AS $$
DECLARE s bigint;
BEGIN
 INSERT INTO dp.evidence_set(origin) VALUES(source) RETURNING id INTO s;
 CASE source
 WHEN 'mapping_revision.paths' THEN
  INSERT INTO dp.revision_path SELECT s,n,x->>'path_id',x->>'sku',x->>'mtm',(x->>'valid_from')::date,(x->>'valid_to')::date
  FROM jsonb_array_elements(doc) WITH ORDINALITY a(x,n);
 WHEN 'mapping_revision.substitutions' THEN
  INSERT INTO dp.revision_substitution SELECT s,n,x->>'from_sku',x->>'to_sku',(x->>'valid_from')::date,
  (x->>'valid_to')::date,x->>'approval_ref' FROM jsonb_array_elements(doc) WITH ORDINALITY a(x,n);
 WHEN 'mapping_policy.facts','fact_snapshot.facts' THEN
  INSERT INTO dp.product_fact SELECT s,n,x->>'id',x->>'sku',(x->>'day')::date,(x->>'qty')::numeric
  FROM jsonb_array_elements(doc) WITH ORDINALITY a(x,n);
 WHEN 'report_export.fields' THEN
  INSERT INTO dp.export_column SELECT s,n,x FROM jsonb_array_elements_text(doc) WITH ORDINALITY a(x,n);
 WHEN 'mapping_draft.catalog' THEN
  INSERT INTO dp.catalog_sku SELECT s,key,(value->>0)::date,(value->>1)::date,n,
   doc->'attributes'->key->>'color',(doc->'attributes'->key->>'memory_gb')::int,(doc->'attributes'->key->>'storage_gb')::int
  FROM jsonb_each(doc->'skus') LEFT JOIN jsonb_array_elements_text(doc->'required_skus') WITH ORDINALITY a(k,n) ON key=k;
  INSERT INTO dp.catalog_parent SELECT s,key,value->>'family',value->>'model_code',(value->>'start')::date,(value->>'end')::date
  FROM jsonb_each(doc->'parents');
  INSERT INTO dp.catalog_eligibility SELECT s,key,n,x FROM jsonb_each(doc->'eligible'),
   LATERAL jsonb_array_elements_text(value) WITH ORDINALITY a(x,n);
 ELSE
  INSERT INTO dp.evidence_field
  WITH RECURSIVE fields(path,parent_path,field_name,ordinal,v) AS (
   SELECT '{}'::text[],NULL::text[],NULL::text,NULL::int,doc
   UNION ALL
   SELECT f.path||coalesce(c.k,c.n::text),f.path,c.k,c.n,c.x FROM fields f CROSS JOIN LATERAL (
    SELECT key k,NULL::int n,value x FROM jsonb_each(CASE WHEN jsonb_typeof(f.v)='object' THEN f.v ELSE '{}' END)
    UNION ALL
    SELECT NULL::text,n::int,value FROM jsonb_array_elements(CASE WHEN jsonb_typeof(f.v)='array' THEN f.v ELSE '[]' END)
      WITH ORDINALITY a(value,n)
   ) c
  )
  SELECT s,path,parent_path,field_name,ordinal,jsonb_typeof(v),
    CASE WHEN jsonb_typeof(v)='string' THEN v#>>'{}' END,
    CASE WHEN jsonb_typeof(v)='number' THEN v::numeric END,
    CASE WHEN jsonb_typeof(v)='boolean' THEN v::boolean END FROM fields;
 END CASE;
 IF dp.read_evidence(s) IS DISTINCT FROM doc THEN RAISE EXCEPTION 'Evidence conversion mismatch for %',source; END IF;
 RETURN s;
END $$;
REVOKE ALL ON FUNCTION dp.store_evidence,dp.read_evidence,dp.evidence_value FROM PUBLIC;
GRANT EXECUTE ON FUNCTION dp.read_evidence TO dp_runtime,dp_reader;
