-- DP-09-001 frozen local extracts. Facts after cutoff are excluded.
INSERT INTO dp.sale_access(model,region,actor,metrics,download)
SELECT model,'comparison:CN-E',actor,metrics,download FROM dp.sale_access
WHERE model='MBG-DEMO' AND region='freeze:CN-E';
INSERT INTO dp.sale_source(id,model,region,product_id,expires,config)
SELECT sid,model,'comparison:CN-E',product_id,expires,
 '{"upstream":"WIN-01","scope":"EAST","day":"2027-04-01","cutoff":"2027-04-01T16:00:00+08:00",
   "parameters":{"unit":"台","currency":"CNY","bucket":"2027-04"},
   "facts":[{"leaf":"K01","quantity":"100","at":"2027-04-01T16:00:00+08:00","ref":"F-100"},
            {"leaf":"K01","quantity":"999","at":"2027-04-01T16:01:00+08:00","ref":"F-LATE"}]}'::jsonb
 || jsonb_build_object('parent_version',parent,'leaves',(SELECT jsonb_agg('K'||lpad(i::text,greatest(2,length(i::text)),'0')) FROM generate_series(1,100) i))
 || CASE WHEN sid='BASE-02' THEN '{"facts":[{"leaf":"K01","quantity":"100","at":"2027-04-01T15:00:00+08:00","ref":"F-101"},{"leaf":"K02","quantity":"0","at":"2027-04-01T15:00:00+08:00","ref":"F-102"},{"leaf":"K03","quantity":"50","at":"2027-04-01T15:00:00+08:00","ref":"F-103"}]}'::jsonb ELSE '{}'::jsonb END
FROM dp.sale_source CROSS JOIN (VALUES ('BASE-01','V01'),('BASE-02','V02')) AS parents(sid,parent)
WHERE id='WIN-01';
