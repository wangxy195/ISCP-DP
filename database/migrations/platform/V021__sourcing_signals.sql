-- DP-02-005. Preserve input text, including invalid quantities for row-level diagnostics.
BEGIN;
SET LOCAL ROLE dp_migrate;
CREATE TABLE planning.sourcing_line (
 version_id uuid REFERENCES dp.version_header NOT NULL, position integer NOT NULL,
 source_ref text, business_date text, source_code text, product_code text, candidate_plant text, supply_period text,
 plant text, source_hint text, available_qty text, change_seq text, event_type text,
 reversal_ref text, updated_at text, received_at text,
 PRIMARY KEY(version_id,position)
);
CREATE INDEX sourcing_business_key ON planning.sourcing_line(version_id,source_code,product_code,candidate_plant,supply_period);
CREATE TABLE planning.sourcing_source (
 source_id text PRIMARY KEY REFERENCES dp.source_registry(id),
 unit text NOT NULL, cutoff timestamptz NOT NULL
);
INSERT INTO dp.sale_access(model,region,actor,metrics,download)
SELECT model,'sourcing:CN-E',actor,metrics,download FROM dp.sale_access
WHERE model='MBG-DEMO' AND region='demand:CN-E';
INSERT INTO dp.source_registry(id,model,region,product_id,expires)
SELECT source_name,model,'sourcing:CN-E',product_id,expires FROM dp.source_registry
CROSS JOIN (VALUES ('SRC-DEMO-01'),('SRC-DEMO-02')) AS sources(source_name) WHERE id='DICT-01';
INSERT INTO planning.sourcing_source VALUES
 ('SRC-DEMO-01','件','2027-04-01 18:00:00+08'),
 ('SRC-DEMO-02','件','2027-04-02 18:00:00+08');
CREATE TABLE planning.sourcing_path (
 source_id text NOT NULL REFERENCES planning.sourcing_source,
 source_code text NOT NULL, product_code text NOT NULL, plant text NOT NULL,
 valid_from date NOT NULL, valid_to date NOT NULL, CHECK (valid_from<valid_to),
 PRIMARY KEY(source_id,source_code,product_code,plant,valid_from)
);
INSERT INTO planning.sourcing_path
SELECT source_id,'EXT01','K01','A01',date '2027-04-01',date '2027-07-01' FROM planning.sourcing_source;
GRANT SELECT ON planning.sourcing_source,planning.sourcing_path,planning.sourcing_line TO dp_reader;
GRANT SELECT ON planning.sourcing_source,planning.sourcing_path TO dp_runtime;
COMMIT;
