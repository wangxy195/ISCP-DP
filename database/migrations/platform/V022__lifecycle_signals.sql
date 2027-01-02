-- DP-02-006. Preserve input text, including invalid dates for row-level diagnostics.
BEGIN;
SET LOCAL ROLE dp_migrate;
CREATE TABLE planning.lifecycle_line (
 version_id uuid REFERENCES dp.version_header NOT NULL, position integer NOT NULL,
 source_ref text, business_date text, product_code text, region_code text, lifecycle_node text,
 launch_date text, end_date text, evaluation_date text, approval_status text, replacement_product text,
 change_seq text, event_type text,
 reversal_ref text, updated_at text, received_at text,
 PRIMARY KEY(version_id,position)
);
CREATE INDEX lifecycle_business_key ON planning.lifecycle_line(version_id,product_code,region_code,lifecycle_node);
CREATE TABLE planning.lifecycle_source (
 source_id text PRIMARY KEY REFERENCES dp.source_registry(id),
 cutoff timestamptz NOT NULL
);
INSERT INTO dp.sale_access(model,region,actor,metrics,download)
SELECT model,'lifecycle:CN-E',actor,metrics,download FROM dp.sale_access
WHERE model='MBG-DEMO' AND region='demand:CN-E';
INSERT INTO dp.source_registry(id,model,region,product_id,expires)
SELECT source_name,model,'lifecycle:CN-E',product_id,expires FROM dp.source_registry
CROSS JOIN (VALUES ('PLM-DEMO-01'),('PLM-DEMO-02')) AS sources(source_name) WHERE id='DICT-01';
INSERT INTO planning.lifecycle_source VALUES
 ('PLM-DEMO-01','2027-04-01 18:00:00+08'),
 ('PLM-DEMO-02','2027-04-02 18:00:00+08');
GRANT SELECT ON planning.lifecycle_source,planning.lifecycle_line TO dp_reader;
GRANT SELECT ON planning.lifecycle_source TO dp_runtime;
COMMIT;
