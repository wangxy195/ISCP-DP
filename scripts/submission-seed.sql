-- DP-01-011 synthetic customer/model responsibilities on the DP-01-007 schedule.
INSERT INTO dp.sale_access(model,region,actor,metrics,download)
SELECT model,'submission:CN-E',actor,metrics,download FROM dp.sale_access
WHERE model='MBG-DEMO' AND region='cycle:CN-E';
INSERT INTO dp.sale_source(id,model,region,product_id,expires,config)
SELECT 'FLOW-01',model,'submission:CN-E',product_id,expires,
 '{"upstream":"SOP-01","submitters":["SALES-A","SALES-B"],"auditors":["LEAD-A","SALES-A"],
   "escalate_to":"reviewer","submitter":"SALES-A","auditor":"LEAD-A"}'::jsonb
 || jsonb_build_object('ranges',(SELECT jsonb_object_agg('E'||i,jsonb_build_object(
 'customer','C'||i,'machine','M'||i,'configs',jsonb_build_array('K'||i||'-1','K'||i||'-2','K'||i||'-3')))
 FROM generate_series(1,100) i))
FROM dp.sale_source WHERE id='SOP-01';
