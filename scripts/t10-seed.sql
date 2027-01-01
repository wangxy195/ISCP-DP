-- DP-01-001 E081, historical V08. SP applied the event but its reply was lost.
UPDATE dp.grant_scope SET quantity=true WHERE role <> 'auditor' AND full_scope;
INSERT INTO dp.fact_snapshot SELECT model,'D04','台',facts FROM dp.mapping_policy;
INSERT INTO dp.mapping_publication(event_id,version_id,model,generation,published_by,published_at,snapshot)
SELECT '00000000-0000-4000-8000-000000000081',id,model,1,'seed','2026-12-30 09:30+08','{"source":"M48"}'
FROM dp.product_version WHERE model='MBG-DEMO' AND version_code='V08';
INSERT INTO dp.mapping_outbox SELECT event_id,target,status FROM dp.mapping_publication
CROSS JOIN (VALUES ('DP-05','acked'),('SP','failed')) t(target,status) WHERE model='MBG-DEMO';
INSERT INTO dp.consumer_receipt(event_id,target)
SELECT event_id,target FROM dp.mapping_outbox WHERE event_id='00000000-0000-4000-8000-000000000081';
INSERT INTO dp.delivery_log
SELECT event_id,target,1,'seed','2026-12-30 09:30:40+08',status,1,'2026-12-30 09:30:10+08',
CASE WHEN target='SP' THEN '回执超时' END, CASE WHEN target='DP-05' THEN ack_ref END
FROM dp.mapping_outbox JOIN dp.consumer_receipt USING(event_id,target);
