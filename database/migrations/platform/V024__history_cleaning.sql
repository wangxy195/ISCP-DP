-- DP-02-008. Preserve input text, including invalid quantities for row-level diagnostics.
BEGIN;
SET LOCAL ROLE dp_migrate;
CREATE TABLE planning.cleaning_line (
 version_id uuid REFERENCES dp.version_header NOT NULL, position integer NOT NULL,
 source_ref text, business_date text, sku_code text, site_code text, history_day text,
 raw_qty text, stockout_flag text, median_qty text,
 change_seq text, event_type text,
 reversal_ref text, updated_at text, received_at text,
 PRIMARY KEY(version_id,position)
);
CREATE INDEX cleaning_business_key ON planning.cleaning_line(version_id,sku_code,site_code,history_day);
CREATE TABLE planning.cleaning_source (
 source_id text PRIMARY KEY REFERENCES dp.source_registry(id),
 upstream text NOT NULL REFERENCES planning.linkage_source, unit text NOT NULL, cutoff timestamptz NOT NULL
);
INSERT INTO dp.sale_access(model,region,actor,metrics,download)
SELECT model,'cleaning:CN-E',actor,metrics,download FROM dp.sale_access
WHERE model='MBG-DEMO' AND region='demand:CN-E';
INSERT INTO dp.source_registry(id,model,region,product_id,expires)
SELECT source_name,model,'cleaning:CN-E',product_id,expires FROM dp.source_registry
CROSS JOIN (VALUES ('CLEAN-DEMO-01'),('CLEAN-DEMO-02')) AS sources(source_name) WHERE id='DICT-01';
INSERT INTO planning.cleaning_source VALUES
 ('CLEAN-DEMO-01','LINK-DEMO-01','件','2027-04-01 18:00:00+08'),
 ('CLEAN-DEMO-02','LINK-DEMO-02','件','2027-04-02 18:00:00+08');
CREATE TABLE planning.cleaning_observation (
 source_id text NOT NULL REFERENCES planning.cleaning_source,
 sku_code text NOT NULL, site_code text NOT NULL, history_day date NOT NULL,
 actual_ref text NOT NULL, raw_qty numeric(24,8) NOT NULL CHECK(raw_qty>=0),
 channel text NOT NULL, phase_code text NOT NULL, evidence_ref text,
 abnormal boolean NOT NULL, received_at timestamptz NOT NULL,
 PRIMARY KEY(source_id,sku_code,site_code,history_day), UNIQUE(source_id,actual_ref),
 CHECK(evidence_ref IS NULL OR length(trim(evidence_ref))>0)
);
-- Synthetic closed actuals. A fourth comparable Thursday arrives on the next snapshot.
INSERT INTO planning.cleaning_observation
SELECT source_id,'K01',site,d::date,ref,qty,ch,phase,evidence,abnormal,arrival::timestamptz
FROM planning.cleaning_source CROSS JOIN (VALUES
 ('DC01','2027-04-01','A01',0,'DIRECT','SALE','OOS01',false,'2027-04-01 09:00+08'),
 ('DC02','2027-04-01','A02',0,'DIRECT','SALE',NULL,false,'2027-04-01 09:00+08'),
 ('DC03','2027-04-01','A03',0,'DIRECT','SALE','OOS03',false,'2027-04-01 09:00+08'),
 ('DC01','2027-03-25','C1',16,'DIRECT','SALE',NULL,false,'2027-03-26 09:00+08'),
 ('DC01','2027-03-18','C2',20,'DIRECT','SALE',NULL,false,'2027-03-19 09:00+08'),
 ('DC01','2027-03-11','C3',24,'DIRECT','SALE',NULL,false,'2027-03-12 09:00+08'),
 ('DC01','2027-03-04','C4',28,'DIRECT','SALE',NULL,false,'2027-04-02 09:00+08'),
 ('DC01','2027-02-25','X1',80,'RETAIL','SALE',NULL,false,'2027-02-26 09:00+08'),
 ('DC01','2027-02-18','X2',80,'DIRECT','RAMP',NULL,false,'2027-02-19 09:00+08'),
 ('DC01','2027-02-11','X3',80,'DIRECT','SALE',NULL,true,'2027-02-12 09:00+08'),
 ('DC01','2027-02-04','X4',0,'DIRECT','SALE','OOS04',false,'2027-02-05 09:00+08')
) AS o(site,d,ref,qty,ch,phase,evidence,abnormal,arrival);
GRANT SELECT ON planning.cleaning_source,planning.cleaning_observation,planning.cleaning_line TO dp_reader;
GRANT SELECT ON planning.cleaning_source,planning.cleaning_observation TO dp_runtime;
COMMIT;
