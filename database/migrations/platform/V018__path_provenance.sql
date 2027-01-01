BEGIN;
SET LOCAL ROLE dp_migrate;
ALTER TABLE dp.revision_path ADD COLUMN reason text, ADD COLUMN source_row integer;
CREATE OR REPLACE FUNCTION dp.read_evidence(s bigint) RETURNS jsonb
LANGUAGE plpgsql STABLE STRICT SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE source text; result jsonb;
BEGIN
 SELECT origin INTO STRICT source FROM dp.evidence_set WHERE id=s;
 CASE source
 WHEN 'mapping_revision.paths' THEN
  SELECT jsonb_agg(jsonb_strip_nulls(to_jsonb(r)-'set_id'-'ordinal') ORDER BY ordinal) INTO result FROM dp.revision_path r WHERE set_id=s;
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

CREATE OR REPLACE FUNCTION dp.store_evidence(source text,doc jsonb) RETURNS bigint
LANGUAGE plpgsql STRICT SET search_path=pg_catalog AS $$
DECLARE s bigint;
BEGIN
 INSERT INTO dp.evidence_set(origin) VALUES(source) RETURNING id INTO s;
 CASE source
 WHEN 'mapping_revision.paths' THEN
  INSERT INTO dp.revision_path SELECT s,n,x->>'path_id',x->>'sku',x->>'mtm',(x->>'valid_from')::date,(x->>'valid_to')::date,x->>'reason',(x->>'source_row')::integer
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
COMMIT;
