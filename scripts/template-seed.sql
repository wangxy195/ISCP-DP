-- DP-01-013 synthetic template catalog. PCG entries are reviewed in the MBG scope.
INSERT INTO dp.sale_access(model,region,actor,metrics,download)
SELECT model,'template:CN-E',actor,metrics,download FROM dp.sale_access
WHERE model='MBG-DEMO' AND region='freeze:CN-E';
INSERT INTO dp.sale_source(id,model,region,product_id,expires,config)
SELECT 'TPL-01',model,'template:CN-E',product_id,expires,
 '{"upstream":"WIN-01","bu":"MBG","mbg_reviewers":["reviewer"],
   "templates":{"STANDARD":{"line":"Mobile","mode":"常规","pcg":false},
                "PCG":{"line":"PC","mode":"PCG专属","pcg":true}},
   "rules":["WINDOW","PCG-WINDOW"]}'::jsonb
 || jsonb_build_object('items',(SELECT jsonb_agg('RULE-'||i) FROM generate_series(1,100) i))
FROM dp.sale_source WHERE id='WIN-01';
