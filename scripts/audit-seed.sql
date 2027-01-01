-- DP-09-005 isolated DP-09-001 action extract. Q70 failed and Q71 arrived after cutoff.
INSERT INTO dp.sale_access(model,region,actor,metrics,download)
SELECT model,'audit:CN-E',actor,metrics,download FROM dp.sale_access
WHERE model='MBG-DEMO' AND region='comparison:CN-E';
WITH actions AS (
 SELECT jsonb_agg(jsonb_build_object(
  'object_id','PLAN','revision','R1','request_no','Q'||i,'source_ref',CASE WHEN i=9 THEN 'S01' ELSE 'S'||i END,
  'before_value',CASE WHEN i=10 THEN NULL WHEN i=11 THEN '0' ELSE '100' END,'after_value','130',
  'audit_action',CASE i WHEN 10 THEN '审批' WHEN 11 THEN '发布' ELSE '编辑' END,
  'operator','OP-A','principal','OWNER-B','change_reason','计划调整',
  'occurred_at',CASE WHEN i=71 THEN '2027-04-01T16:01:00+08:00' ELSE '2027-04-01T16:00:00+08:00' END,
  'diff_ref','DIFF-'||i,'status',CASE WHEN i=70 THEN 'failed' ELSE 'success' END) ORDER BY i) AS items
 FROM generate_series(9,71) i)
INSERT INTO dp.sale_source(id,model,region,product_id,expires,config)
SELECT 'LOG-01',model,'audit:CN-E',product_id,expires,
 jsonb_build_object('upstream',id,'day','2027-04-01','cutoff','2027-04-01T16:00:00+08:00','actions',items)
FROM dp.sale_source CROSS JOIN actions WHERE id='BASE-01';
