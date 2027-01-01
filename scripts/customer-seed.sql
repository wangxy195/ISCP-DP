-- DP-01-004. Synthetic account manager has no global model rights.
INSERT INTO dp.grant_scope VALUES ('manager','T-DEMO','MBG','MBG-DEMO','auditor',false,true);
INSERT INTO dp.sale_access(model,region,actor,metrics,download,customer_ids)
SELECT model,'customer:CN-E',actor,metrics,download,ARRAY['*']
FROM dp.sale_access WHERE model='MBG-DEMO' AND region='channel:CN-E';
INSERT INTO dp.sale_access VALUES ('MBG-DEMO','customer:CN-E','manager',true,false,ARRAY['A']);
INSERT INTO dp.sale_source(id,model,region,product_id,expires,config)
SELECT 'CU-01',model,'customer:CN-E',product_id,expires,'{
 "upstream":"CH-01","unit":"台","channel":"EC",
 "sold_to":{
  "001":[["2027-01-01","2027-04-01","G0"],["2027-04-01","2028-01-01","G1"]],
  "002":[["2027-01-01","2028-01-01","G2"]],
  "003":[["2027-01-01","2028-01-01","G1"],["2027-04-01","2027-05-01","G2"]]
 },
 "children":{"001":["A","B"],"002":["C","D"],"003":["E","F"]}
}' FROM dp.sale_source WHERE id='CH-01';
