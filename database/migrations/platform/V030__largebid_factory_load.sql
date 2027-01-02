-- DP-15-002 simulated specified-factory load, linked to the DP-03-002 project snapshot.
BEGIN;
SET LOCAL ROLE dp_migrate;
CREATE TABLE planning.largebidload_source (
 source_id text PRIMARY KEY REFERENCES dp.source_registry(id),
 upstream_source text NOT NULL REFERENCES planning.largebid_source(source_id),
 unit text NOT NULL, cutoff timestamptz NOT NULL, load_id text NOT NULL,
 load_mode text NOT NULL CHECK(load_mode IN ('FULL','INCREMENTAL')),
 UNIQUE(load_id)
);
CREATE TABLE planning.largebidload_factory (
 source_id text NOT NULL REFERENCES planning.largebidload_source(source_id),
 bid_id text NOT NULL, project_id text NOT NULL, conversion_line text NOT NULL,
 plant_code text NOT NULL, plant_name text NOT NULL,
 valid_from date NOT NULL, valid_to date NOT NULL, eligible boolean NOT NULL,
 PRIMARY KEY(source_id,bid_id,project_id,conversion_line,plant_code),
 CHECK(valid_to>valid_from)
);
CREATE TABLE planning.largebidload_line (
 version_id uuid REFERENCES dp.version_header NOT NULL, position integer NOT NULL,
 source_ref text, business_date text, project_id text, plant_code text, delivery_batch text,
 largebid_total text, plant_name text, included_consensus text,
 PRIMARY KEY(version_id,position)
);
CREATE INDEX largebidload_business_key ON planning.largebidload_line(version_id,project_id,plant_code,delivery_batch);
INSERT INTO dp.sale_access(model,region,actor,metrics,download)
SELECT model,'largebidload:CN-E',actor,metrics,download FROM dp.sale_access
WHERE model='MBG-DEMO' AND region='demand:CN-E';
INSERT INTO dp.source_registry(id,model,region,product_id,expires)
SELECT 'LARGEBID-DEMO-03',model,'largebid:CN-E',product_id,expires FROM dp.source_registry WHERE id='DICT-01';
INSERT INTO planning.largebid_source(source_id,upstream,unit,cutoff)
VALUES ('LARGEBID-DEMO-03','PROJECT-DEMO-03','件','2027-04-03 18:00:00+08');
INSERT INTO planning.largebid_project(source_id,bid_id,project_id,conversion_line,opportunity_id,delivery_batch,
 forecast_qty,cancel_qty,win_rate,received_at)
VALUES ('LARGEBID-DEMO-03','B03','P200','L03','O200','D03',200,0,1,'2027-04-01 09:00+08');
INSERT INTO dp.source_registry(id,model,region,product_id,expires)
SELECT 'LBLOAD-DEMO-01',model,'largebidload:CN-E',product_id,expires FROM dp.source_registry WHERE id='DICT-01';
INSERT INTO planning.largebidload_source VALUES
 ('LBLOAD-DEMO-01','LARGEBID-DEMO-03','件','2027-04-03 18:00:00+08','LBLOAD-01','FULL');
INSERT INTO planning.largebidload_factory VALUES
 ('LBLOAD-DEMO-01','B03','P200','L03','PLANT-A','A厂','2027-01-01','2027-12-31',true),
 ('LBLOAD-DEMO-01','B03','P200','L03','PLANT-OLD','过期厂','2026-01-01','2027-03-31',true),
 ('LBLOAD-DEMO-01','B03','P200','L03','PLANT-NO','未授权厂','2027-01-01','2027-12-31',false);
GRANT SELECT ON planning.largebidload_source,planning.largebidload_factory TO dp_reader,dp_runtime;
GRANT SELECT,INSERT ON planning.largebidload_line TO dp_runtime;
GRANT SELECT ON planning.largebidload_line TO dp_reader;
COMMIT;
