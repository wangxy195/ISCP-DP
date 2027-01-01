-- DP-10-005. The expected inventory is independent of the path extract.
INSERT INTO dp.sale_access(model,region,actor,metrics,download)
SELECT model,'quality:CN-E',actor,metrics,download FROM dp.sale_access
WHERE model='MBG-DEMO' AND region='CN-E';
WITH inventory AS (
 SELECT jsonb_object_agg(group_id,keys) AS groups FROM (
   SELECT 'PLAN' AS group_id, jsonb_agg('K'||i ORDER BY i) AS keys FROM generate_series(1,100) i
   UNION ALL SELECT 'MULTI','["M1","M2"]'
   UNION ALL SELECT 'EMPTY','[]'
   UNION ALL SELECT 'SET'||i,jsonb_build_array('T'||i) FROM generate_series(1,60) i
 ) g
), paths AS (
 SELECT jsonb_agg(jsonb_build_object('key',k,'path',p,'start','2027-01-01',
    'end',CASE WHEN k='K99' AND p='expired' THEN '2027-04-01' ELSE '2028-01-01' END,
    'at',CASE WHEN p='late' THEN '2027-04-01T16:01:00+08:00' ELSE '2027-04-01T16:00:00+08:00' END)) AS items
 FROM (SELECT 'K'||i k,'P'||i p FROM generate_series(1,98) i
       UNION ALL SELECT 'T'||i,'TP'||i FROM generate_series(1,60) i
       UNION ALL VALUES ('K99','expired'),('K100','late'),('M1','A'),('M2','A'),('M2','B')) rows
)
INSERT INTO dp.sale_source(id,model,region,product_id,expires,config)
SELECT name,model,'quality:CN-E',id,now()+interval '30 days',
 jsonb_build_object('day','2027-04-01','window','APR','cutoff','2027-04-01T16:00:00+08:00',
 'expected',groups,'owner','MDM-DEMO','paths',items || CASE WHEN name='MD-02' THEN
 '[{"key":"K99","path":"P99","start":"2027-04-01","end":"2028-01-01","at":"2027-04-01T15:00:00+08:00"},
   {"key":"K100","path":"P100","start":"2027-04-01","end":"2028-01-01","at":"2027-04-01T15:00:00+08:00"}]'::jsonb
 ELSE '[]'::jsonb END)
FROM dp.product_version CROSS JOIN inventory CROSS JOIN paths CROSS JOIN (VALUES ('MD-01'),('MD-02')) sources(name)
WHERE model='MBG-DEMO' AND version_code='V08';
