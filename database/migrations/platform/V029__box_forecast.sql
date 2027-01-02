-- DP-15-001. Simulated Box Forecast scope, frozen product hierarchy and staging rows.
BEGIN;
SET LOCAL ROLE dp_migrate;
CREATE TABLE planning.boxload_source (
 source_id text PRIMARY KEY REFERENCES dp.source_registry(id),
 upstream text NOT NULL, unit text NOT NULL, cutoff timestamptz NOT NULL,
 load_id text NOT NULL, subgeo text NOT NULL, forecast_period text NOT NULL,
 product_level text NOT NULL CHECK(product_level IN ('CTO','MTM','UNDECLARED')),
 load_mode text NOT NULL CHECK(load_mode IN ('FULL','INCREMENTAL')),
 included_mtm_qty numeric(24,8) NOT NULL CHECK(included_mtm_qty>=0),
 included_ref text NOT NULL,
 UNIQUE(load_id,subgeo,forecast_period)
);
CREATE TABLE planning.boxload_line (
 version_id uuid REFERENCES dp.version_header NOT NULL, position integer NOT NULL,
 source_ref text, business_date text, subgeo text, object_code text, forecast_period text,
 cto_qty text, mtm_qty text, product_level text,
 PRIMARY KEY(version_id,position)
);
CREATE INDEX boxload_scope ON planning.boxload_line(version_id,subgeo,forecast_period,object_code);
INSERT INTO dp.sale_access(model,region,actor,metrics,download)
SELECT model,'boxload:CN-E',actor,metrics,download FROM dp.sale_access
WHERE model='MBG-DEMO' AND region='demand:CN-E';
INSERT INTO dp.source_registry(id,model,region,product_id,expires)
SELECT source_name,model,'boxload:CN-E',product_id,expires FROM dp.source_registry
CROSS JOIN (VALUES ('BOXLOAD-DEMO-01'),('BOXLOAD-DEMO-02'),('BOXLOAD-DEMO-03')) AS sources(source_name)
WHERE id='DICT-01';
INSERT INTO planning.boxload_source VALUES
 ('BOXLOAD-DEMO-01','DP-01-001/V08','件','2027-04-01 18:00+08','LOAD-01','CN-E','2027-04','CTO','FULL',60,'MAP-01'),
 ('BOXLOAD-DEMO-02','DP-01-001/V08','件','2027-04-02 18:00+08','LOAD-02','CN-E','2027-04','MTM','FULL',0,'MAP-02'),
 ('BOXLOAD-DEMO-03','DP-01-001/V08','件','2027-04-02 18:00+08','LOAD-03','CN-E','2027-04','UNDECLARED','FULL',0,'MAP-03');
GRANT SELECT ON planning.boxload_source TO dp_reader,dp_runtime;
GRANT SELECT,INSERT ON planning.boxload_line TO dp_runtime;
GRANT SELECT ON planning.boxload_line TO dp_reader;
COMMIT;
