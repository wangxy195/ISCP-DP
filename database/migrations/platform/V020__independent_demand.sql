-- DP-02-004. Preserve input text, including invalid quantities for row-level diagnostics.
BEGIN;
SET LOCAL ROLE dp_migrate;
CREATE TABLE planning.independent_line (
 version_id uuid REFERENCES dp.version_header NOT NULL, position integer NOT NULL,
 source_ref text, business_date text, source_line text, product_code text, customer_code text, demand_week text,
 old_qty text, new_qty text, derived text, parent_ref text, change_seq text, event_type text,
 reversal_ref text, updated_at text, received_at text,
 PRIMARY KEY(version_id,position)
);
CREATE INDEX independent_business_key ON planning.independent_line(version_id,source_line,product_code,customer_code,demand_week);
CREATE TABLE planning.independent_source (
 source_id text PRIMARY KEY REFERENCES dp.source_registry(id),
 upstream text NOT NULL REFERENCES dp.source_registry(id),
 unit text NOT NULL, cutoff timestamptz NOT NULL
);
INSERT INTO dp.sale_access(model,region,actor,metrics,download)
SELECT model,'independent:CN-E',actor,metrics,download FROM dp.sale_access
WHERE model='MBG-DEMO' AND region='demand:CN-E';
INSERT INTO dp.source_registry(id,model,region,product_id,expires)
SELECT source_name,model,'independent:CN-E',product_id,expires FROM dp.source_registry
CROSS JOIN (VALUES ('IND-DEMO-01'),('IND-DEMO-02')) AS sources(source_name) WHERE id='DICT-01';
INSERT INTO planning.independent_source VALUES
 ('IND-DEMO-01','DICT-01','件','2027-04-01 18:00:00+08'),
 ('IND-DEMO-02','DICT-01','件','2027-04-02 18:00:00+08');
GRANT SELECT ON planning.independent_source,planning.independent_line TO dp_reader;
GRANT SELECT ON planning.independent_source TO dp_runtime;
COMMIT;
