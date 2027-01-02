-- DP-02-009. Preserve input text, including invalid quantities for row-level diagnostics.
BEGIN;
SET LOCAL ROLE dp_migrate;
CREATE TABLE planning.ledger_line (
 version_id uuid REFERENCES dp.version_header NOT NULL, position integer NOT NULL,
 source_ref text, business_date text,channel_code text, sku_code text, feed_code text, signal_day text, shipped_qty text, sold_qty text, activated_qty text, ordered_qty text, inventory_qty text, inventory_at text, source_line text,
 change_seq text, event_type text,
 reversal_ref text, updated_at text, received_at text,
 PRIMARY KEY(version_id,position)
);
CREATE INDEX ledger_business_key ON planning.ledger_line(version_id,channel_code,sku_code,feed_code,signal_day,source_line);
CREATE TABLE planning.ledger_source (
 source_id text PRIMARY KEY REFERENCES dp.source_registry(id),
 upstream text NOT NULL REFERENCES planning.linkage_source, unit text NOT NULL, cutoff timestamptz NOT NULL
);
INSERT INTO dp.sale_access(model,region,actor,metrics,download)
SELECT model,'ledger:CN-E',actor,metrics,download FROM dp.sale_access
WHERE model='MBG-DEMO' AND region='demand:CN-E';
INSERT INTO dp.source_registry(id,model,region,product_id,expires)
SELECT source_name,model,'ledger:CN-E',product_id,expires FROM dp.source_registry
CROSS JOIN (VALUES ('LEDGER-DEMO-01'),('LEDGER-DEMO-02')) AS sources(source_name) WHERE id='DICT-01';
INSERT INTO planning.ledger_source VALUES
 ('LEDGER-DEMO-01','LINK-DEMO-01','件','2027-04-01 18:00:00+08'),
 ('LEDGER-DEMO-02','LINK-DEMO-02','件','2027-04-02 18:00:00+08');
GRANT SELECT ON planning.ledger_source,planning.ledger_line TO dp_reader;
GRANT SELECT ON planning.ledger_source TO dp_runtime;
COMMIT;
