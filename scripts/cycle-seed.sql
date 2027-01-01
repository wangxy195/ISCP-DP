-- DP-01-007 synthetic S&OP schedule, tied to a BU calendar revision.
INSERT INTO dp.sale_access(model,region,actor,metrics,download)
SELECT model,'cycle:CN-E',actor,metrics,download FROM dp.sale_access
WHERE model='MBG-DEMO' AND region='calendar:CN-E';
INSERT INTO dp.sale_source(id,model,region,product_id,expires,config)
SELECT 'SOP-01',model,'cycle:CN-E',product_id,expires,
 '{"upstream":"ROL-01","location":"DC-CN","segments":[
 {"start":"2027-03-01","end":"2027-04-01","id":"MAR"},
 {"start":"2027-04-01","end":"2028-05-01","id":"APR+"}]}'::jsonb
FROM dp.sale_source WHERE id='ROL-01';
