-- DP-01-009. Synthetic identities have no configuration rights.
INSERT INTO dp.grant_scope
SELECT actor,'T-DEMO','MBG','MBG-DEMO','auditor',false,true
FROM (VALUES ('u1'),('u2'),('u3'),('u4')) a(actor);
INSERT INTO dp.sale_access(model,region,actor,metrics,download)
SELECT model,'handover:CN-E',actor,metrics,download FROM dp.sale_access
WHERE model='MBG-DEMO' AND region='CN-E';
INSERT INTO dp.sale_source(id,model,region,product_id,expires,config)
SELECT 'IAM-01',model,'handover:CN-E',product_id,expires,
 jsonb_build_object('upstream','CU-01','day','2027-04-01','from','2027-01-01','until','2028-01-01',
 'posts',(SELECT jsonb_object_agg(CASE WHEN i=1 THEN 'PLAN' ELSE 'PLAN-'||i END,
 jsonb_build_object('owner','U1','eligible',ARRAY['U2','U3'],'customer','001',
 'submitter','U3','backup',CASE WHEN i=2 THEN NULL ELSE 'U4' END,
 'signed_by','U1','due','2027-04-05T17:00:00+08:00')) FROM generate_series(1,61) i))
 FROM dp.sale_source WHERE id='CU-01';
