-- DP-01-008 local role grants and open-bucket positions by DP cycle segment.
INSERT INTO dp.sale_access(model,region,actor,metrics,download)
SELECT model,'freeze:CN-E',actor,metrics,download FROM dp.sale_access
WHERE model='MBG-DEMO' AND region='cycle:CN-E';
INSERT INTO dp.sale_source(id,model,region,product_id,expires,config)
SELECT 'WIN-01',model,'freeze:CN-E',product_id,expires,
 '{"upstream":"SOP-01","first":{"MAR":1,"APR+":2},"last":65,
   "roles":{"销售":["editor"],"观察员":[]},"unit":"MBG-E","batch":"FB-04"}'::jsonb
FROM dp.sale_source WHERE id='SOP-01';
