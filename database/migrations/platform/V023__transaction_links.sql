-- DP-02-007. Preserve input text, including invalid quantities for row-level diagnostics.
BEGIN;
SET LOCAL ROLE dp_migrate;
CREATE TABLE planning.linkage_line (
 version_id uuid REFERENCES dp.version_header NOT NULL, position integer NOT NULL,
 source_ref text, business_date text, order_line text, shipment_line text, pos_ref text,
 ordered_qty text, shipped_qty text, pos_qty text,
 change_seq text, event_type text,
 reversal_ref text, updated_at text, received_at text,
 PRIMARY KEY(version_id,position)
);
CREATE INDEX linkage_business_key ON planning.linkage_line(version_id,order_line,shipment_line,pos_ref);
CREATE TABLE planning.linkage_source (
 source_id text PRIMARY KEY REFERENCES dp.source_registry(id),
 upstream text NOT NULL REFERENCES planning.orders_source, unit text NOT NULL, cutoff timestamptz NOT NULL
);
INSERT INTO dp.sale_access(model,region,actor,metrics,download)
SELECT model,'linkage:CN-E',actor,metrics,download FROM dp.sale_access
WHERE model='MBG-DEMO' AND region='demand:CN-E';
INSERT INTO dp.source_registry(id,model,region,product_id,expires)
SELECT source_name,model,'linkage:CN-E',product_id,expires FROM dp.source_registry
CROSS JOIN (VALUES ('LINK-DEMO-01'),('LINK-DEMO-02')) AS sources(source_name) WHERE id='DICT-01';
INSERT INTO planning.linkage_source VALUES
 ('LINK-DEMO-01','ERP-DEMO-01','件','2027-04-01 18:00:00+08'),
 ('LINK-DEMO-02','ERP-DEMO-02','件','2027-04-02 18:00:00+08');
CREATE TABLE planning.linkage_bridge (
 source_id text NOT NULL REFERENCES planning.linkage_source,
 business_date date NOT NULL, order_line text NOT NULL, shipment_line text NOT NULL, pos_ref text NOT NULL,
 link_share numeric(9,8) NOT NULL CHECK(link_share BETWEEN 0 AND 1),
 PRIMARY KEY(source_id,business_date,order_line,shipment_line,pos_ref)
);
-- Synthetic authorizations. O02 + O03 complete a ticket, O02 + O04 exceed it.
INSERT INTO planning.linkage_bridge
SELECT source_id, DATE '2027-04-01',o,h,p,f FROM planning.linkage_source
CROSS JOIN (VALUES ('O01','H01','P01',1),('O02','H02','P02',0.6),('O03','H02','P02',0.4),
                   ('O04','H02','P02',0.6),('O05','H05','P05',0)) AS grants(o,h,p,f);
GRANT SELECT ON planning.linkage_source,planning.linkage_bridge,planning.linkage_line TO dp_reader;
GRANT SELECT ON planning.linkage_source,planning.linkage_bridge TO dp_runtime;
COMMIT;
