-- DP-01-012 synthetic local dates, ROL periods and Monday-based MFG weeks.
INSERT INTO dp.sale_access(model,region,actor,metrics,download)
SELECT model,'calendar:CN-E',actor,metrics,download FROM dp.sale_access
WHERE model='MBG-DEMO' AND region='CN-E';
INSERT INTO dp.sale_source(id,model,region,product_id,expires,config)
SELECT rev,model,'calendar:CN-E',product_id,expires,
 jsonb_build_object('upstream','WAVE-E1','bu','MBG','first_week','2027-03-29','weeks',61,
 'locations','{"DC-CN":{"zone":"Asia/Shanghai","off":["2027-03-29"],"extra":["2027-04-03"]},
               "DC-SG":{"zone":"Asia/Singapore","off":["2027-03-29","2027-03-30","2027-03-31","2027-04-01","2027-04-02"],"extra":[]}}'::jsonb,
 'periods',(SELECT jsonb_agg(jsonb_build_object('month',to_char(d,'YYYY-MM'),'quarter',to_char(d,'YYYY-"Q"Q'),
 'start',d::date+CASE WHEN d::date='2027-04-01' AND rev IN ('ROL-02','ROL-GAP') THEN 1 ELSE 0 END,
 'end',(d+interval '1 month')::date+CASE WHEN d::date='2027-03-01' AND rev='ROL-02' THEN 1 ELSE 0 END,
 'open',d::date<'2028-05-01') ORDER BY d)
 FROM generate_series(timestamp '2027-03-01',timestamp '2028-06-01',interval '1 month') d))
FROM dp.sale_source CROSS JOIN (VALUES ('ROL-01'),('ROL-02'),('ROL-GAP')) r(rev) WHERE id='WAVE-E1';
