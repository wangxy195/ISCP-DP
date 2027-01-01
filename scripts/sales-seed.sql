-- DP-01-002 demo fixtures only. The launch window and permissions are local dates.
INSERT INTO dp.sale_source(id,model,region,product_id,config,expires)
SELECT 'WAVE-E1',model,'CN-E',id,'{
 "country":"CN","zone":"Asia/Shanghai","first":"2027-04-10","last":"2027-06-20",
 "warehouses":["DC-SG","DC-CN"],"channels":["DIRECT","RETAIL","BLOCKED"],
 "permits":[
 {"sku":"*","channel":"DIRECT","start":"2027-01-01","end":"2027-07-01","allow":true},
 {"sku":"*","channel":"RETAIL","start":"2027-01-01","end":"2027-04-01","allow":false},
 {"sku":"*","channel":"RETAIL","start":"2027-04-01","end":"2027-07-01","allow":true},
 {"sku":"K01","channel":"RETAIL","start":"2027-05-01","end":"2027-06-01","allow":false},
 {"sku":"*","channel":"BLOCKED","start":"2027-01-01","end":"2027-07-01","allow":false}
 ]}',now()+interval '30 days'
FROM dp.product_version WHERE model='MBG-DEMO' AND version_code='V08';
INSERT INTO dp.sale_access SELECT DISTINCT model,'CN-E',actor,actor<>'auditor',actor='editor'
FROM dp.grant_scope WHERE model='MBG-DEMO' AND full_scope;
-- Same DC and product, different commercial region. Only editor and reviewer2 have access.
INSERT INTO dp.sale_source(id,model,region,product_id,config,expires)
SELECT 'WAVE-S1',model,'CN-S',product_id,jsonb_set(config,'{first}','"2027-04-15"'),expires
FROM dp.sale_source WHERE id='WAVE-E1';
INSERT INTO dp.sale_access SELECT model,'CN-S',actor,metrics,download FROM dp.sale_access
WHERE region='CN-E' AND actor IN ('editor','reviewer2','publisher');
