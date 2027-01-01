INSERT INTO dp.scope VALUES ('T-DEMO','MBG','Z-EMPTY'), ('T-DEMO','MBG','PRIVATE');
INSERT INTO dp.grant_scope VALUES ('editor','T-DEMO','MBG','Z-EMPTY','editor');
INSERT INTO dp.product_version (tenant,bu,model,version_code,snapshot_id,window_from,window_to,is_current)
VALUES ('T-DEMO','MBG','MBG-DEMO','V07','M47','2027-01-01','2027-07-01',false),
('T-DEMO','MBG','MBG-DEMO','V08','M48','2027-01-01','2027-07-01',true),
('T-DEMO','MBG','PRIVATE','V08','HIDDEN','2027-01-01','2027-07-01',true);
INSERT INTO dp.product_path(version_id,sku,family,model_code,mtm,valid_from,valid_to,in_scope)
SELECT v.id,p.sku,p.family,p.model_code,p.mtm,p.start_day::date,p.end_day::date,true
FROM dp.product_version v JOIN (VALUES
('M47','K01','FA','MA','TA','2027-01-01','2027-07-01'),
('M47','K02','FA','MA','TA','2027-01-01','2027-07-01'),
('M48','K01','FA','MA','TA','2027-01-01','2027-04-01'),
('M48','K01','FB','MB','TB','2027-04-01','2027-07-01'),
('M48','K02','FA','MA','TA','2027-01-01','2027-07-01'),
('HIDDEN','PRIVATE-SKU','FC','MC','TC','2027-01-01','2027-07-01')
) p(snapshot,sku,family,model_code,mtm,start_day,end_day) ON v.snapshot_id=p.snapshot;
