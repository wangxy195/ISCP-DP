-- DP-01-003. Separate grants, shared DP-01-002 region permit snapshot.
INSERT INTO dp.sale_access SELECT model,'channel:'||region,actor,metrics,download
FROM dp.sale_access WHERE model='MBG-DEMO' AND region='CN-E';
INSERT INTO dp.sale_source(id,model,region,product_id,expires,config)
SELECT 'CH-01',model,'channel:'||region,product_id,expires,'{
 "upstream":"WAVE-E1","transaction_types":["线上","线下"],
 "leaves":{"EC":["电商","DIRECT","线上"],"DS":["分销","RETAIL","线下"],"OP":["运营商","DIRECT","线下"],"OFF":["停用","BLOCKED","线下"]},
 "stores":{"S01":[["2027-01-01","2027-04-01","OP"],["2027-04-01","2027-07-01","DS"]],
 "S02":[["2027-04-01","2027-07-01","DS"],["2027-04-01","2027-07-01","EC"]]}
}' FROM dp.sale_source WHERE id='WAVE-E1';
