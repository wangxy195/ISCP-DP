-- DP-03-002. Preserve input text, including invalid quantities for row-level diagnostics.
BEGIN;
SET LOCAL ROLE dp_migrate;
CREATE TABLE planning.largebid_line (
 version_id uuid REFERENCES dp.version_header NOT NULL, position integer NOT NULL,
 source_ref text, business_date text, bid_id text, project_id text, conversion_line text,
 forecast_qty text, converted_qty text, cancel_qty text,
 change_seq text, event_type text,
 reversal_ref text, updated_at text, received_at text,
 PRIMARY KEY(version_id,position)
);
CREATE INDEX largebid_business_key ON planning.largebid_line(version_id,bid_id,project_id,conversion_line);
CREATE TABLE planning.largebid_source (
 source_id text PRIMARY KEY REFERENCES dp.source_registry(id),
 upstream text NOT NULL, unit text NOT NULL, cutoff timestamptz NOT NULL
);
INSERT INTO dp.sale_access(model,region,actor,metrics,download)
SELECT model,'largebid:CN-E',actor,metrics,download FROM dp.sale_access
WHERE model='MBG-DEMO' AND region='demand:CN-E';
INSERT INTO dp.source_registry(id,model,region,product_id,expires)
SELECT source_name,model,'largebid:CN-E',product_id,expires FROM dp.source_registry
CROSS JOIN (VALUES ('LARGEBID-DEMO-01'),('LARGEBID-DEMO-02')) AS sources(source_name) WHERE id='DICT-01';
INSERT INTO planning.largebid_source VALUES
 ('LARGEBID-DEMO-01','PROJECT-DEMO-01','件','2027-04-01 18:00:00+08'),
 ('LARGEBID-DEMO-02','PROJECT-DEMO-02','件','2027-04-02 18:00:00+08');
-- Forecast is the CRM share allocated to this delivery batch, never a repeated project total.
CREATE TABLE planning.largebid_project (
 source_id text NOT NULL REFERENCES planning.largebid_source,
 bid_id text NOT NULL, project_id text NOT NULL, conversion_line text NOT NULL,
 opportunity_id text NOT NULL, delivery_batch text NOT NULL,
 forecast_qty numeric(24,8) NOT NULL CHECK(forecast_qty>=0),
 cancel_qty numeric(24,8) NOT NULL CHECK(cancel_qty BETWEEN 0 AND forecast_qty),
 win_rate numeric(9,8) NOT NULL CHECK(win_rate BETWEEN 0 AND 1),
 received_at timestamptz NOT NULL,
 PRIMARY KEY(source_id,bid_id,project_id,conversion_line),
 UNIQUE(source_id,project_id,delivery_batch)
);
CREATE TABLE planning.largebid_order (
 source_id text REFERENCES planning.largebid_source, order_ref text,
 order_qty numeric(24,8) NOT NULL CHECK(order_qty>0),
 PRIMARY KEY(source_id,order_ref)
);
CREATE TABLE planning.largebid_conversion (
 source_id text NOT NULL, conversion_ref text NOT NULL,
 bid_id text NOT NULL, project_id text NOT NULL, conversion_line text NOT NULL,
 order_ref text NOT NULL, share_qty numeric(24,8) NOT NULL CHECK(share_qty>0),
 state text NOT NULL CHECK(state IN ('ACTIVE','PENDING','RESTORE','WITHHOLD')),
 owner_ref text, consumption_ref text, received_at timestamptz NOT NULL,
 PRIMARY KEY(source_id,conversion_ref),
 FOREIGN KEY(source_id,bid_id,project_id,conversion_line) REFERENCES planning.largebid_project,
 FOREIGN KEY(source_id,order_ref) REFERENCES planning.largebid_order,
 CHECK((state IN ('RESTORE','WITHHOLD'))=(nullif(trim(owner_ref),'') IS NOT NULL)),
 UNIQUE(source_id,consumption_ref)
);
-- Simulated DP-02-003 feed. B03/B04 jointly over-allocate SO-X. B05 awaits owner review.
INSERT INTO planning.largebid_project
SELECT source_id,'B0'||n,'P0'||n,'L01','O0'||n,'D01',
 CASE WHEN n=1 THEN 300 ELSE 100 END,CASE WHEN n=1 THEN 30 ELSE 0 END,
 CASE WHEN n=2 THEN 0.5 ELSE 1 END,'2027-04-01 09:00+08'
FROM planning.largebid_source CROSS JOIN generate_series(1,6) n;
INSERT INTO planning.largebid_order
SELECT source_id,ref,qty FROM planning.largebid_source
CROSS JOIN (VALUES ('SO-1',80),('SO-2',40),('SO-3',20),('SO-4',40),('SO-X',100),('SO-5',20)) o(ref,qty);
INSERT INTO planning.largebid_conversion
SELECT source_id,ref,'B0'||n,'P0'||n,'L01',ord,qty,
 CASE WHEN n<>5 THEN 'ACTIVE' WHEN source_id='LARGEBID-DEMO-01' THEN 'PENDING' ELSE 'RESTORE' END,
 CASE WHEN n=5 AND source_id='LARGEBID-DEMO-02' THEN 'OWNER-5' END,consumed,ts::timestamptz
FROM planning.largebid_source CROSS JOIN (VALUES
 ('C01',1,'SO-1',80,'ORDER-CONSUME-01','2027-04-01 10:00+08'),
 ('C02',1,'SO-2',40,NULL,'2027-04-01 11:00+08'),
 ('C03',1,'SO-3',20,NULL,'2027-04-02 10:00+08'),
 ('C04',2,'SO-4',40,NULL,'2027-04-01 10:00+08'),
 ('C05',3,'SO-X',60,NULL,'2027-04-01 10:00+08'),
 ('C06',4,'SO-X',50,NULL,'2027-04-01 11:00+08'),
 ('C07',5,'SO-5',20,NULL,'2027-04-01 11:00+08')
) c(ref,n,ord,qty,consumed,ts);
GRANT SELECT ON planning.largebid_project,planning.largebid_order,planning.largebid_conversion,planning.largebid_source TO dp_reader,dp_runtime;
GRANT SELECT ON planning.largebid_line TO dp_reader;
COMMIT;
