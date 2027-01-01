-- DP-02-001. Preserve input text, including invalid quantities for row-level diagnostics.
BEGIN;
SET LOCAL ROLE dp_migrate;
CREATE TABLE planning.orders_line (
 version_id uuid REFERENCES dp.version_header NOT NULL, position integer NOT NULL,
 source_ref text, business_date text, order_no text, line_no text, delivery_batch text,
 ordered_qty text, shipped_qty text, cancelled_qty text, change_seq text,
 event_type text, shipment_id text, reversal_ref text,
 updated_at text, received_at text, source_system text,
 PRIMARY KEY(version_id,position)
);
CREATE INDEX orders_business_key ON planning.orders_line(version_id,order_no,line_no,delivery_batch);
CREATE TABLE planning.orders_source (
 source_id text PRIMARY KEY REFERENCES dp.source_registry(id),
 upstream text NOT NULL REFERENCES dp.source_registry(id),
 source_system text NOT NULL, unit text NOT NULL, cutoff timestamptz NOT NULL
);
INSERT INTO dp.sale_access(model,region,actor,metrics,download)
SELECT model,'orders:CN-E',actor,metrics,download FROM dp.sale_access
WHERE model='MBG-DEMO' AND region='demand:CN-E';
INSERT INTO dp.source_registry(id,model,region,product_id,expires)
SELECT source_name,model,'orders:CN-E',product_id,expires FROM dp.source_registry
CROSS JOIN (VALUES ('ERP-DEMO-01'),('ERP-DEMO-02')) AS sources(source_name) WHERE id='DICT-01';
INSERT INTO planning.orders_source VALUES
 ('ERP-DEMO-01','DICT-01','ERP-DEMO','件','2027-04-01 18:00:00+08'),
 ('ERP-DEMO-02','DICT-01','ERP-DEMO','件','2027-04-02 18:00:00+08');
GRANT SELECT ON planning.orders_source,planning.orders_line TO dp_reader;
GRANT SELECT ON planning.orders_source TO dp_runtime;
COMMIT;
