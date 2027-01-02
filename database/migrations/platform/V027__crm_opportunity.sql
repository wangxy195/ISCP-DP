-- DP-03-001. Preserve input text, including invalid quantities for row-level diagnostics.
BEGIN;
SET LOCAL ROLE dp_migrate;
CREATE TABLE planning.opportunity_line (
 version_id uuid REFERENCES dp.version_header NOT NULL, position integer NOT NULL,
 source_ref text, business_date text, opportunity_id text, product_code text, delivery_week text,
 remaining_qty text, win_rate text, week_count text,
 change_seq text, event_type text,
 reversal_ref text, updated_at text, received_at text,
 PRIMARY KEY(version_id,position)
);
CREATE INDEX opportunity_business_key ON planning.opportunity_line(version_id,opportunity_id,product_code,delivery_week);
CREATE TABLE planning.opportunity_source (
 source_id text PRIMARY KEY REFERENCES dp.source_registry(id),
 upstream text NOT NULL, unit text NOT NULL, cutoff timestamptz NOT NULL
);
INSERT INTO dp.sale_access(model,region,actor,metrics,download)
SELECT model,'opportunity:CN-E',actor,metrics,download FROM dp.sale_access
WHERE model='MBG-DEMO' AND region='demand:CN-E';
INSERT INTO dp.source_registry(id,model,region,product_id,expires)
SELECT source_name,model,'opportunity:CN-E',product_id,expires FROM dp.source_registry
CROSS JOIN (VALUES ('OPPORTUNITY-DEMO-01'),('OPPORTUNITY-DEMO-02')) AS sources(source_name) WHERE id='DICT-01';
INSERT INTO planning.opportunity_source VALUES
 ('OPPORTUNITY-DEMO-01','PROJECT-DEMO-01','件','2027-04-01 18:00:00+08'),
 ('OPPORTUNITY-DEMO-02','PROJECT-DEMO-02','件','2027-04-02 18:00:00+08');
-- DP-02-003 synthetic CRM snapshots. An empty allocation array means approved equal installments.
CREATE TABLE planning.opportunity_project (
 source_id text NOT NULL REFERENCES planning.opportunity_source,
 opportunity_id text NOT NULL, product_code text NOT NULL, project_ref text NOT NULL,
 stage_code text NOT NULL, total_qty numeric(24,8) NOT NULL CHECK(total_qty>=0),
 converted_qty numeric(24,8) NOT NULL CHECK(converted_qty BETWEEN 0 AND total_qty),
 order_ref text, large_order_ref text,
 win_rate numeric(9,8) NOT NULL CHECK(win_rate BETWEEN 0 AND 1),
 close_date date NOT NULL, offset_days integer NOT NULL CHECK(offset_days BETWEEN 0 AND 3650),
 week_count integer NOT NULL CHECK(week_count BETWEEN 1 AND 52),
 approved_shares numeric(9,8)[] NOT NULL, received_at timestamptz NOT NULL,
 PRIMARY KEY(source_id,opportunity_id,product_code),
 CHECK(converted_qty=0 OR order_ref IS NOT NULL),
 CHECK(cardinality(approved_shares) IN (0,week_count))
);
INSERT INTO planning.opportunity_project
SELECT source_id,opp,'K01','CRM-'||opp,stage,total,
 CASE WHEN opp='O01' AND source_id='OPPORTUNITY-DEMO-02' THEN 20 ELSE converted END,
 CASE WHEN converted>0 OR (opp='O01' AND source_id='OPPORTUNITY-DEMO-02') THEN 'SO-'||opp END,
 big,rate,'2027-04-01',7,weeks,shares::numeric[],'2027-04-01 09:00+08'
FROM planning.opportunity_source CROSS JOIN (VALUES
 ('O01','PROPOSAL',200,0,NULL,0.6,3,'{}'),
 ('O02','QUALIFIED',100,40,NULL,0.5,1,'{}'),
 ('O03','PROPOSAL',200,0,'BIG-03',0.6,3,'{}'),
 ('O04','PROPOSAL',200,0,NULL,0.6,3,'{0.5,0.25,0.1}'),
 ('O05','WON',100,100,NULL,1,1,'{}')
) AS project(opp,stage,total,converted,big,rate,weeks,shares);
GRANT SELECT ON planning.opportunity_project,planning.opportunity_source TO dp_reader,dp_runtime;
GRANT SELECT ON planning.opportunity_line TO dp_reader;
COMMIT;
