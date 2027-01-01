-- DP-01-005. Simulated independent import and its versioned conversion dictionary.
INSERT INTO dp.sale_access(model,region,actor,metrics,download)
SELECT model,'demand:CN-E',actor,metrics,download FROM dp.sale_access
WHERE model='MBG-DEMO' AND region='CN-E';
INSERT INTO dp.sale_source(id,model,region,product_id,expires,config)
SELECT 'IMPORT-01',model,'import:CN-E',product_id,expires,'{
 "producer":"DP-02-004","snapshot":"IMPORT-01",
 "sources":["PLAN","PROMO","ERP"],
 "totals":{"TOTAL-01":{"origin":"PLAN","day":"2027-04-01","unit":"件","quantity":"120"}}
}' FROM dp.sale_source WHERE id='WAVE-E1';
INSERT INTO dp.sale_source(id,model,region,product_id,expires,config)
SELECT 'DICT-01',model,'demand:CN-E',product_id,expires,'{
 "upstream":"IMPORT-01","base_unit":"件",
 "types":{"TOTAL":"总量","INC":"增量","REF":"参考","ORDER":"订单"},
 "conversions":{"箱":[["2027-01-01","2027-04-01","10"],["2027-04-01","2027-07-01","12"]],
                "件":[["2027-01-01","2028-01-01","1"]]}
}' FROM dp.sale_source WHERE id='IMPORT-01';
