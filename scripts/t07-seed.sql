-- V09 contains a proposed full-period TA assignment, independent of released V08.
INSERT INTO dp.mapping_draft(base_id,code,source_ref,rev,catalog)
SELECT id,'V09','M49-DEMO',11,
'{"attributes":{"K01":{"color":"黑","memory_gb":8,"storage_gb":256},"K02":{"color":"黑","memory_gb":8,"storage_gb":256}},"required_skus" :["K01","K02"],"eligible":{"K01":["TA","TB","TC"],"K02":["TA","TB","TC"]},"skus":{"K01":["2027-01-01","2027-07-01"],"K02":["2027-01-01","2027-07-01"],"K03":["2027-01-01","2027-07-01"]},
"parents":{"TA":{"family":"FA","model_code":"MA","start":"2027-01-01","end":"2027-07-01"},
"TB":{"family":"FB","model_code":"MB","start":"2027-01-01","end":"2027-07-01"},
"TC":{"family":"FC","model_code":"MC","start":"2027-01-01","end":"2027-05-01"}}}'::jsonb
FROM dp.product_version WHERE model='MBG-DEMO' AND is_current;
INSERT INTO dp.mapping_revision(draft_id,rev,paths,substitutions,actor,action,request_id,idem,payload)
SELECT id,rev,
'[{"path_id":"P1","sku":"K01","mtm":"TA","valid_from":"2027-01-01","valid_to":"2027-07-01"},
{"path_id":"P2","sku":"K02","mtm":"TA","valid_from":"2027-01-01","valid_to":"2027-07-01"}]',
'[]','seed','seed',gen_random_uuid(),'seed','{}' FROM dp.mapping_draft WHERE rev=11 AND NOT EXISTS (SELECT 1 FROM dp.mapping_revision WHERE draft_id=dp.mapping_draft.id);
