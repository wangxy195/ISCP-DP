-- DP-02-010. Preserve input text, including invalid quantities for row-level diagnostics.
BEGIN;
SET LOCAL ROLE dp_migrate;
CREATE TABLE planning.attainment_line (
 version_id uuid REFERENCES dp.version_header NOT NULL, position integer NOT NULL,
 source_ref text, business_date text, customer_code text, sku_code text, target_period text, lead_time text,
 due_qty text, shipped_qty text, next_qty text, source_line text,
 change_seq text, event_type text,
 reversal_ref text, updated_at text, received_at text,
 PRIMARY KEY(version_id,position)
);
CREATE INDEX attainment_business_key ON planning.attainment_line(version_id,customer_code,sku_code,target_period,lead_time,source_line);
CREATE TABLE planning.attainment_source (
 source_id text PRIMARY KEY REFERENCES dp.source_registry(id),
 upstream text NOT NULL REFERENCES planning.orders_source, unit text NOT NULL, cutoff timestamptz NOT NULL
);
INSERT INTO dp.sale_access(model,region,actor,metrics,download)
SELECT model,'attainment:CN-E',actor,metrics,download FROM dp.sale_access
WHERE model='MBG-DEMO' AND region='demand:CN-E';
INSERT INTO dp.source_registry(id,model,region,product_id,expires)
SELECT source_name,model,'attainment:CN-E',product_id,expires FROM dp.source_registry
CROSS JOIN (VALUES ('ATTAINMENT-DEMO-01'),('ATTAINMENT-DEMO-02')) AS sources(source_name) WHERE id='DICT-01';
INSERT INTO planning.attainment_source VALUES
 ('ATTAINMENT-DEMO-01','ERP-DEMO-01','件','2027-04-01 18:00:00+08'),
 ('ATTAINMENT-DEMO-02','ERP-DEMO-02','件','2027-04-02 18:00:00+08');
CREATE TABLE planning.attainment_period (
 source_id text NOT NULL REFERENCES planning.attainment_source,
 target_period text NOT NULL, due_date date NOT NULL, closed_at timestamptz,
 PRIMARY KEY(source_id,target_period),
 CHECK (closed_at IS NULL OR (closed_at AT TIME ZONE 'Asia/Shanghai')::date >= due_date)
);
-- Synthetic month-end calendar. March closes on the first snapshot, February stays open.
INSERT INTO planning.attainment_period
SELECT source_id,period,due::date,closed::timestamptz FROM planning.attainment_source CROSS JOIN (VALUES
 ('2027-01','2027-01-31','2027-02-01 09:00+08'),
 ('2027-02','2027-02-28',NULL),
 ('2027-03','2027-03-31','2027-04-01 09:00+08'),
 ('2027-04','2027-04-30',NULL)
) AS calendar(period,due,closed);
GRANT SELECT ON planning.attainment_period TO dp_reader,dp_runtime;
GRANT SELECT ON planning.attainment_source,planning.attainment_line TO dp_reader;
GRANT SELECT ON planning.attainment_source TO dp_runtime;
COMMIT;
