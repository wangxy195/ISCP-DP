BEGIN;
ALTER TABLE dp.sale_source RENAME TO source_registry;
CREATE SCHEMA planning AUTHORIZATION dp_migrate;
GRANT USAGE ON SCHEMA planning TO dp_runtime,dp_reader;
CREATE TABLE planning.market (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "country" text,
  "zone" text,
  "first" date,
  "last" date,
  UNIQUE(source_id),
  migration_input jsonb
);
INSERT INTO planning.market (source_id,"country","zone","first","last",migration_input) SELECT q.source_id,(q.item->>'country')::text,(q.item->>'zone')::text,(q.item->>'first')::date,(q.item->>'last')::date,q.item FROM (SELECT id source_id,config item FROM dp.source_registry WHERE position(':' in region)=0) q;
CREATE TABLE planning.market_warehouses (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.market(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "value" text,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.market_warehouses (source_id,parent_id,position,"value") SELECT q.source_id,q.parent_id,q.position,(q.item#>>'{}')::text FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'warehouses' item FROM planning.market) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
CREATE TABLE planning.market_channels (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.market(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "value" text,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.market_channels (source_id,parent_id,position,"value") SELECT q.source_id,q.parent_id,q.position,(q.item#>>'{}')::text FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'channels' item FROM planning.market) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
CREATE TABLE planning.market_permits (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.market(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "sku" text,
  "channel" text,
  "start" date,
  "end" date,
  "allow" boolean,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.market_permits (source_id,parent_id,position,"sku","channel","start","end","allow") SELECT q.source_id,q.parent_id,q.position,(q.item->>'sku')::text,(q.item->>'channel')::text,(q.item->>'start')::date,(q.item->>'end')::date,(q.item->>'allow')::boolean FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'permits' item FROM planning.market) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
ALTER TABLE planning.market DROP COLUMN migration_input;
CREATE TABLE planning.channel (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "upstream" text,
  UNIQUE(source_id),
  migration_input jsonb
);
INSERT INTO planning.channel (source_id,"upstream",migration_input) SELECT q.source_id,(q.item->>'upstream')::text,q.item FROM (SELECT id source_id,config item FROM dp.source_registry WHERE split_part(region,':',1)='channel') q;
CREATE TABLE planning.channel_transaction_types (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.channel(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "value" text,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.channel_transaction_types (source_id,parent_id,position,"value") SELECT q.source_id,q.parent_id,q.position,(q.item#>>'{}')::text FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'transaction_types' item FROM planning.channel) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
CREATE TABLE planning.channel_leaves (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.channel(row_id),
  code text NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "label" text,
  "channel" text,
  "transaction_type" text,
  UNIQUE(parent_id,code)
);
INSERT INTO planning.channel_leaves (source_id,parent_id,code,"label","channel","transaction_type") SELECT q.source_id,q.parent_id,q.code,(q.item->>0)::text,(q.item->>1)::text,(q.item->>2)::text FROM (SELECT e.source_id,e.parent_id,x.code,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'leaves' item FROM planning.channel) e CROSS JOIN LATERAL jsonb_each(e.item) x(code,value)) q;
CREATE TABLE planning.channel_stores (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.channel(row_id),
  code text NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  UNIQUE(parent_id,code),
  migration_input jsonb
);
INSERT INTO planning.channel_stores (source_id,parent_id,code,migration_input) SELECT q.source_id,q.parent_id,q.code,q.item FROM (SELECT e.source_id,e.parent_id,x.code,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'stores' item FROM planning.channel) e CROSS JOIN LATERAL jsonb_each(e.item) x(code,value)) q;
CREATE TABLE planning.channel_stores_entries (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.channel_stores(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "valid_from" date,
  "valid_until" date,
  "leaf" text,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.channel_stores_entries (source_id,parent_id,position,"valid_from","valid_until","leaf") SELECT q.source_id,q.parent_id,q.position,(q.item->>0)::date,(q.item->>1)::date,(q.item->>2)::text FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input item FROM planning.channel_stores) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
ALTER TABLE planning.channel_stores DROP COLUMN migration_input;
ALTER TABLE planning.channel DROP COLUMN migration_input;
CREATE TABLE planning.customer (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "upstream" text,
  "unit" text,
  "channel" text,
  UNIQUE(source_id),
  migration_input jsonb
);
INSERT INTO planning.customer (source_id,"upstream","unit","channel",migration_input) SELECT q.source_id,(q.item->>'upstream')::text,(q.item->>'unit')::text,(q.item->>'channel')::text,q.item FROM (SELECT id source_id,config item FROM dp.source_registry WHERE split_part(region,':',1)='customer') q;
CREATE TABLE planning.customer_sold_to (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.customer(row_id),
  code text NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  UNIQUE(parent_id,code),
  migration_input jsonb
);
INSERT INTO planning.customer_sold_to (source_id,parent_id,code,migration_input) SELECT q.source_id,q.parent_id,q.code,q.item FROM (SELECT e.source_id,e.parent_id,x.code,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'sold_to' item FROM planning.customer) e CROSS JOIN LATERAL jsonb_each(e.item) x(code,value)) q;
CREATE TABLE planning.customer_sold_to_entries (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.customer_sold_to(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "valid_from" date,
  "valid_until" date,
  "customer_group" text,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.customer_sold_to_entries (source_id,parent_id,position,"valid_from","valid_until","customer_group") SELECT q.source_id,q.parent_id,q.position,(q.item->>0)::date,(q.item->>1)::date,(q.item->>2)::text FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input item FROM planning.customer_sold_to) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
ALTER TABLE planning.customer_sold_to DROP COLUMN migration_input;
CREATE TABLE planning.customer_children (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.customer(row_id),
  code text NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  UNIQUE(parent_id,code),
  migration_input jsonb
);
INSERT INTO planning.customer_children (source_id,parent_id,code,migration_input) SELECT q.source_id,q.parent_id,q.code,q.item FROM (SELECT e.source_id,e.parent_id,x.code,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'children' item FROM planning.customer) e CROSS JOIN LATERAL jsonb_each(e.item) x(code,value)) q;
CREATE TABLE planning.customer_children_entries (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.customer_children(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "value" text,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.customer_children_entries (source_id,parent_id,position,"value") SELECT q.source_id,q.parent_id,q.position,(q.item#>>'{}')::text FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input item FROM planning.customer_children) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
ALTER TABLE planning.customer_children DROP COLUMN migration_input;
ALTER TABLE planning.customer DROP COLUMN migration_input;
CREATE TABLE planning.import (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "producer" text,
  "snapshot" text,
  UNIQUE(source_id),
  migration_input jsonb
);
INSERT INTO planning.import (source_id,"producer","snapshot",migration_input) SELECT q.source_id,(q.item->>'producer')::text,(q.item->>'snapshot')::text,q.item FROM (SELECT id source_id,config item FROM dp.source_registry WHERE split_part(region,':',1)='import') q;
CREATE TABLE planning.import_sources (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.import(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "value" text,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.import_sources (source_id,parent_id,position,"value") SELECT q.source_id,q.parent_id,q.position,(q.item#>>'{}')::text FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'sources' item FROM planning.import) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
CREATE TABLE planning.import_totals (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.import(row_id),
  code text NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "origin" text,
  "day" date,
  "unit" text,
  "quantity" numeric,
  UNIQUE(parent_id,code)
);
INSERT INTO planning.import_totals (source_id,parent_id,code,"origin","day","unit","quantity") SELECT q.source_id,q.parent_id,q.code,(q.item->>'origin')::text,(q.item->>'day')::date,(q.item->>'unit')::text,(q.item->>'quantity')::numeric FROM (SELECT e.source_id,e.parent_id,x.code,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'totals' item FROM planning.import) e CROSS JOIN LATERAL jsonb_each(e.item) x(code,value)) q;
ALTER TABLE planning.import DROP COLUMN migration_input;
CREATE TABLE planning.demand (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "upstream" text,
  "base_unit" text,
  UNIQUE(source_id),
  migration_input jsonb
);
INSERT INTO planning.demand (source_id,"upstream","base_unit",migration_input) SELECT q.source_id,(q.item->>'upstream')::text,(q.item->>'base_unit')::text,q.item FROM (SELECT id source_id,config item FROM dp.source_registry WHERE split_part(region,':',1)='demand') q;
CREATE TABLE planning.demand_types (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.demand(row_id),
  code text NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "value" text,
  UNIQUE(parent_id,code)
);
INSERT INTO planning.demand_types (source_id,parent_id,code,"value") SELECT q.source_id,q.parent_id,q.code,(q.item#>>'{}')::text FROM (SELECT e.source_id,e.parent_id,x.code,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'types' item FROM planning.demand) e CROSS JOIN LATERAL jsonb_each(e.item) x(code,value)) q;
CREATE TABLE planning.demand_conversions (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.demand(row_id),
  code text NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  UNIQUE(parent_id,code),
  migration_input jsonb
);
INSERT INTO planning.demand_conversions (source_id,parent_id,code,migration_input) SELECT q.source_id,q.parent_id,q.code,q.item FROM (SELECT e.source_id,e.parent_id,x.code,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'conversions' item FROM planning.demand) e CROSS JOIN LATERAL jsonb_each(e.item) x(code,value)) q;
CREATE TABLE planning.demand_conversions_entries (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.demand_conversions(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "valid_from" date,
  "valid_until" date,
  "factor" numeric,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.demand_conversions_entries (source_id,parent_id,position,"valid_from","valid_until","factor") SELECT q.source_id,q.parent_id,q.position,(q.item->>0)::date,(q.item->>1)::date,(q.item->>2)::numeric FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input item FROM planning.demand_conversions) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
ALTER TABLE planning.demand_conversions DROP COLUMN migration_input;
ALTER TABLE planning.demand DROP COLUMN migration_input;
CREATE TABLE planning.handover (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "day" date,
  "from" date,
  "until" date,
  "upstream" text,
  UNIQUE(source_id),
  migration_input jsonb
);
INSERT INTO planning.handover (source_id,"day","from","until","upstream",migration_input) SELECT q.source_id,(q.item->>'day')::date,(q.item->>'from')::date,(q.item->>'until')::date,(q.item->>'upstream')::text,q.item FROM (SELECT id source_id,config item FROM dp.source_registry WHERE split_part(region,':',1)='handover') q;
CREATE TABLE planning.handover_posts (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.handover(row_id),
  code text NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "owner" text,
  "backup" text,
  "signed_by" text,
  "customer" text,
  "submitter" text,
  "due" text,
  UNIQUE(parent_id,code),
  migration_input jsonb
);
INSERT INTO planning.handover_posts (source_id,parent_id,code,"owner","backup","signed_by","customer","submitter","due",migration_input) SELECT q.source_id,q.parent_id,q.code,(q.item->>'owner')::text,(q.item->>'backup')::text,(q.item->>'signed_by')::text,(q.item->>'customer')::text,(q.item->>'submitter')::text,(q.item->>'due')::text,q.item FROM (SELECT e.source_id,e.parent_id,x.code,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'posts' item FROM planning.handover) e CROSS JOIN LATERAL jsonb_each(e.item) x(code,value)) q;
CREATE TABLE planning.handover_posts_eligible (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.handover_posts(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "value" text,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.handover_posts_eligible (source_id,parent_id,position,"value") SELECT q.source_id,q.parent_id,q.position,(q.item#>>'{}')::text FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'eligible' item FROM planning.handover_posts) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
ALTER TABLE planning.handover_posts DROP COLUMN migration_input;
ALTER TABLE planning.handover DROP COLUMN migration_input;
CREATE TABLE planning.calendar (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "bu" text,
  "weeks" integer,
  "upstream" text,
  "first_week" date,
  UNIQUE(source_id),
  migration_input jsonb
);
INSERT INTO planning.calendar (source_id,"bu","weeks","upstream","first_week",migration_input) SELECT q.source_id,(q.item->>'bu')::text,(q.item->>'weeks')::integer,(q.item->>'upstream')::text,(q.item->>'first_week')::date,q.item FROM (SELECT id source_id,config item FROM dp.source_registry WHERE split_part(region,':',1)='calendar') q;
CREATE TABLE planning.calendar_locations (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.calendar(row_id),
  code text NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "zone" text,
  UNIQUE(parent_id,code),
  migration_input jsonb
);
INSERT INTO planning.calendar_locations (source_id,parent_id,code,"zone",migration_input) SELECT q.source_id,q.parent_id,q.code,(q.item->>'zone')::text,q.item FROM (SELECT e.source_id,e.parent_id,x.code,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'locations' item FROM planning.calendar) e CROSS JOIN LATERAL jsonb_each(e.item) x(code,value)) q;
CREATE TABLE planning.calendar_locations_off (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.calendar_locations(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "value" date,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.calendar_locations_off (source_id,parent_id,position,"value") SELECT q.source_id,q.parent_id,q.position,(q.item#>>'{}')::date FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'off' item FROM planning.calendar_locations) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
CREATE TABLE planning.calendar_locations_extra (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.calendar_locations(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "value" date,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.calendar_locations_extra (source_id,parent_id,position,"value") SELECT q.source_id,q.parent_id,q.position,(q.item#>>'{}')::date FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'extra' item FROM planning.calendar_locations) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
ALTER TABLE planning.calendar_locations DROP COLUMN migration_input;
CREATE TABLE planning.calendar_periods (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.calendar(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "start" date,
  "end" date,
  "month" text,
  "quarter" text,
  "open" boolean,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.calendar_periods (source_id,parent_id,position,"start","end","month","quarter","open") SELECT q.source_id,q.parent_id,q.position,(q.item->>'start')::date,(q.item->>'end')::date,(q.item->>'month')::text,(q.item->>'quarter')::text,(q.item->>'open')::boolean FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'periods' item FROM planning.calendar) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
ALTER TABLE planning.calendar DROP COLUMN migration_input;
CREATE TABLE planning.cycle (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "location" text,
  "upstream" text,
  UNIQUE(source_id),
  migration_input jsonb
);
INSERT INTO planning.cycle (source_id,"location","upstream",migration_input) SELECT q.source_id,(q.item->>'location')::text,(q.item->>'upstream')::text,q.item FROM (SELECT id source_id,config item FROM dp.source_registry WHERE split_part(region,':',1)='cycle') q;
CREATE TABLE planning.cycle_segments (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.cycle(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "id" text,
  "start" date,
  "end" date,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.cycle_segments (source_id,parent_id,position,"id","start","end") SELECT q.source_id,q.parent_id,q.position,(q.item->>'id')::text,(q.item->>'start')::date,(q.item->>'end')::date FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'segments' item FROM planning.cycle) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
ALTER TABLE planning.cycle DROP COLUMN migration_input;
CREATE TABLE planning.freeze (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "last" integer,
  "unit" text,
  "batch" text,
  "upstream" text,
  UNIQUE(source_id),
  migration_input jsonb
);
INSERT INTO planning.freeze (source_id,"last","unit","batch","upstream",migration_input) SELECT q.source_id,(q.item->>'last')::integer,(q.item->>'unit')::text,(q.item->>'batch')::text,(q.item->>'upstream')::text,q.item FROM (SELECT id source_id,config item FROM dp.source_registry WHERE split_part(region,':',1)='freeze') q;
CREATE TABLE planning.freeze_first (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.freeze(row_id),
  code text NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "value" integer,
  UNIQUE(parent_id,code)
);
INSERT INTO planning.freeze_first (source_id,parent_id,code,"value") SELECT q.source_id,q.parent_id,q.code,(q.item#>>'{}')::integer FROM (SELECT e.source_id,e.parent_id,x.code,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'first' item FROM planning.freeze) e CROSS JOIN LATERAL jsonb_each(e.item) x(code,value)) q;
CREATE TABLE planning.freeze_roles (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.freeze(row_id),
  code text NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  UNIQUE(parent_id,code),
  migration_input jsonb
);
INSERT INTO planning.freeze_roles (source_id,parent_id,code,migration_input) SELECT q.source_id,q.parent_id,q.code,q.item FROM (SELECT e.source_id,e.parent_id,x.code,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'roles' item FROM planning.freeze) e CROSS JOIN LATERAL jsonb_each(e.item) x(code,value)) q;
CREATE TABLE planning.freeze_roles_entries (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.freeze_roles(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "value" text,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.freeze_roles_entries (source_id,parent_id,position,"value") SELECT q.source_id,q.parent_id,q.position,(q.item#>>'{}')::text FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input item FROM planning.freeze_roles) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
ALTER TABLE planning.freeze_roles DROP COLUMN migration_input;
ALTER TABLE planning.freeze DROP COLUMN migration_input;
CREATE TABLE planning.template (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "bu" text,
  "upstream" text,
  UNIQUE(source_id),
  migration_input jsonb
);
INSERT INTO planning.template (source_id,"bu","upstream",migration_input) SELECT q.source_id,(q.item->>'bu')::text,(q.item->>'upstream')::text,q.item FROM (SELECT id source_id,config item FROM dp.source_registry WHERE split_part(region,':',1)='template') q;
CREATE TABLE planning.template_items (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.template(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "value" text,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.template_items (source_id,parent_id,position,"value") SELECT q.source_id,q.parent_id,q.position,(q.item#>>'{}')::text FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'items' item FROM planning.template) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
CREATE TABLE planning.template_rules (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.template(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "value" text,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.template_rules (source_id,parent_id,position,"value") SELECT q.source_id,q.parent_id,q.position,(q.item#>>'{}')::text FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'rules' item FROM planning.template) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
CREATE TABLE planning.template_mbg_reviewers (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.template(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "value" text,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.template_mbg_reviewers (source_id,parent_id,position,"value") SELECT q.source_id,q.parent_id,q.position,(q.item#>>'{}')::text FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'mbg_reviewers' item FROM planning.template) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
CREATE TABLE planning.template_templates (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.template(row_id),
  code text NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "pcg" boolean,
  "line" text,
  "mode" text,
  UNIQUE(parent_id,code)
);
INSERT INTO planning.template_templates (source_id,parent_id,code,"pcg","line","mode") SELECT q.source_id,q.parent_id,q.code,(q.item->>'pcg')::boolean,(q.item->>'line')::text,(q.item->>'mode')::text FROM (SELECT e.source_id,e.parent_id,x.code,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'templates' item FROM planning.template) e CROSS JOIN LATERAL jsonb_each(e.item) x(code,value)) q;
ALTER TABLE planning.template DROP COLUMN migration_input;
CREATE TABLE planning.submission (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "upstream" text,
  "auditor" text,
  "submitter" text,
  "escalate_to" text,
  UNIQUE(source_id),
  migration_input jsonb
);
INSERT INTO planning.submission (source_id,"upstream","auditor","submitter","escalate_to",migration_input) SELECT q.source_id,(q.item->>'upstream')::text,(q.item->>'auditor')::text,(q.item->>'submitter')::text,(q.item->>'escalate_to')::text,q.item FROM (SELECT id source_id,config item FROM dp.source_registry WHERE split_part(region,':',1)='submission') q;
CREATE TABLE planning.submission_auditors (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.submission(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "value" text,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.submission_auditors (source_id,parent_id,position,"value") SELECT q.source_id,q.parent_id,q.position,(q.item#>>'{}')::text FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'auditors' item FROM planning.submission) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
CREATE TABLE planning.submission_submitters (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.submission(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "value" text,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.submission_submitters (source_id,parent_id,position,"value") SELECT q.source_id,q.parent_id,q.position,(q.item#>>'{}')::text FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'submitters' item FROM planning.submission) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
CREATE TABLE planning.submission_ranges (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.submission(row_id),
  code text NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "customer" text,
  "machine" text,
  UNIQUE(parent_id,code),
  migration_input jsonb
);
INSERT INTO planning.submission_ranges (source_id,parent_id,code,"customer","machine",migration_input) SELECT q.source_id,q.parent_id,q.code,(q.item->>'customer')::text,(q.item->>'machine')::text,q.item FROM (SELECT e.source_id,e.parent_id,x.code,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'ranges' item FROM planning.submission) e CROSS JOIN LATERAL jsonb_each(e.item) x(code,value)) q;
CREATE TABLE planning.submission_ranges_configs (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.submission_ranges(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "value" text,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.submission_ranges_configs (source_id,parent_id,position,"value") SELECT q.source_id,q.parent_id,q.position,(q.item#>>'{}')::text FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'configs' item FROM planning.submission_ranges) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
ALTER TABLE planning.submission_ranges DROP COLUMN migration_input;
ALTER TABLE planning.submission DROP COLUMN migration_input;
CREATE TABLE planning.comparison (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "day" date,
  "scope" text,
  "upstream" text,
  "cutoff" text,
  "parent_version" text,
  UNIQUE(source_id),
  migration_input jsonb
);
INSERT INTO planning.comparison (source_id,"day","scope","upstream","cutoff","parent_version",migration_input) SELECT q.source_id,(q.item->>'day')::date,(q.item->>'scope')::text,(q.item->>'upstream')::text,(q.item->>'cutoff')::text,(q.item->>'parent_version')::text,q.item FROM (SELECT id source_id,config item FROM dp.source_registry WHERE split_part(region,':',1)='comparison') q;
CREATE TABLE planning.comparison_leaves (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.comparison(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "value" text,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.comparison_leaves (source_id,parent_id,position,"value") SELECT q.source_id,q.parent_id,q.position,(q.item#>>'{}')::text FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'leaves' item FROM planning.comparison) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
CREATE TABLE planning.comparison_parameters (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.comparison(row_id),
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "unit" text,
  "bucket" text,
  "currency" text,
  UNIQUE(parent_id)
);
INSERT INTO planning.comparison_parameters (source_id,parent_id,"unit","bucket","currency") SELECT q.source_id,q.parent_id,(q.item->>'unit')::text,(q.item->>'bucket')::text,(q.item->>'currency')::text FROM (SELECT source_id,row_id parent_id,migration_input->'parameters' item FROM planning.comparison) q;
CREATE TABLE planning.comparison_facts (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.comparison(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "leaf" text,
  "quantity" numeric,
  "at" text,
  "ref" text,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.comparison_facts (source_id,parent_id,position,"leaf","quantity","at","ref") SELECT q.source_id,q.parent_id,q.position,(q.item->>'leaf')::text,(q.item->>'quantity')::numeric,(q.item->>'at')::text,(q.item->>'ref')::text FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'facts' item FROM planning.comparison) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
ALTER TABLE planning.comparison DROP COLUMN migration_input;
CREATE TABLE planning.audit (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "day" date,
  "cutoff" text,
  "upstream" text,
  UNIQUE(source_id),
  migration_input jsonb
);
INSERT INTO planning.audit (source_id,"day","cutoff","upstream",migration_input) SELECT q.source_id,(q.item->>'day')::date,(q.item->>'cutoff')::text,(q.item->>'upstream')::text,q.item FROM (SELECT id source_id,config item FROM dp.source_registry WHERE split_part(region,':',1)='audit') q;
CREATE TABLE planning.audit_actions (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.audit(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "status" text,
  "diff_ref" text,
  "operator" text,
  "revision" text,
  "object_id" text,
  "principal" text,
  "request_no" text,
  "source_ref" text,
  "after_value" text,
  "occurred_at" text,
  "audit_action" text,
  "before_value" text,
  "change_reason" text,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.audit_actions (source_id,parent_id,position,"status","diff_ref","operator","revision","object_id","principal","request_no","source_ref","after_value","occurred_at","audit_action","before_value","change_reason") SELECT q.source_id,q.parent_id,q.position,(q.item->>'status')::text,(q.item->>'diff_ref')::text,(q.item->>'operator')::text,(q.item->>'revision')::text,(q.item->>'object_id')::text,(q.item->>'principal')::text,(q.item->>'request_no')::text,(q.item->>'source_ref')::text,(q.item->>'after_value')::text,(q.item->>'occurred_at')::text,(q.item->>'audit_action')::text,(q.item->>'before_value')::text,(q.item->>'change_reason')::text FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'actions' item FROM planning.audit) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
ALTER TABLE planning.audit DROP COLUMN migration_input;
CREATE TABLE planning.quality (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "day" date,
  "owner" text,
  "window" text,
  "cutoff" text,
  UNIQUE(source_id),
  migration_input jsonb
);
INSERT INTO planning.quality (source_id,"day","owner","window","cutoff",migration_input) SELECT q.source_id,(q.item->>'day')::date,(q.item->>'owner')::text,(q.item->>'window')::text,(q.item->>'cutoff')::text,q.item FROM (SELECT id source_id,config item FROM dp.source_registry WHERE split_part(region,':',1)='quality') q;
CREATE TABLE planning.quality_expected (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.quality(row_id),
  code text NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  UNIQUE(parent_id,code),
  migration_input jsonb
);
INSERT INTO planning.quality_expected (source_id,parent_id,code,migration_input) SELECT q.source_id,q.parent_id,q.code,q.item FROM (SELECT e.source_id,e.parent_id,x.code,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'expected' item FROM planning.quality) e CROSS JOIN LATERAL jsonb_each(e.item) x(code,value)) q;
CREATE TABLE planning.quality_expected_entries (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.quality_expected(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "value" text,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.quality_expected_entries (source_id,parent_id,position,"value") SELECT q.source_id,q.parent_id,q.position,(q.item#>>'{}')::text FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input item FROM planning.quality_expected) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
ALTER TABLE planning.quality_expected DROP COLUMN migration_input;
CREATE TABLE planning.quality_paths (
  source_id text NOT NULL REFERENCES dp.source_registry(id),
  parent_id bigint NOT NULL REFERENCES planning.quality(row_id),
  position bigint NOT NULL,
  row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  "key" text,
  "path" text,
  "start" date,
  "end" date,
  "at" text,
  UNIQUE(parent_id,position)
);
INSERT INTO planning.quality_paths (source_id,parent_id,position,"key","path","start","end","at") SELECT q.source_id,q.parent_id,q.position,(q.item->>'key')::text,(q.item->>'path')::text,(q.item->>'start')::date,(q.item->>'end')::date,(q.item->>'at')::text FROM (SELECT e.source_id,e.parent_id,x.position,x.value item FROM (SELECT source_id,row_id parent_id,migration_input->'paths' item FROM planning.quality) e CROSS JOIN LATERAL jsonb_array_elements(e.item) WITH ORDINALITY x(value,position)) q;
ALTER TABLE planning.quality DROP COLUMN migration_input;
CREATE VIEW dp.sale_source AS SELECT id,model,region,product_id,CASE
WHEN position(':' in region)=0 THEN (SELECT jsonb_build_object('country',t0."country",'zone',t0."zone",'first',t0."first",'last',t0."last",'warehouses',(SELECT coalesce(jsonb_agg(t1."value" ORDER BY t1.position),'[]'::jsonb) FROM planning.market_warehouses t1 WHERE t1.parent_id=t0.row_id),'channels',(SELECT coalesce(jsonb_agg(t1."value" ORDER BY t1.position),'[]'::jsonb) FROM planning.market_channels t1 WHERE t1.parent_id=t0.row_id),'permits',(SELECT coalesce(jsonb_agg(jsonb_build_object('sku',t1."sku",'channel',t1."channel",'start',t1."start",'end',t1."end",'allow',t1."allow") ORDER BY t1.position),'[]'::jsonb) FROM planning.market_permits t1 WHERE t1.parent_id=t0.row_id)) FROM planning.market t0 WHERE t0.source_id=s.id)
WHEN split_part(region,':',1)='channel' THEN (SELECT jsonb_build_object('upstream',t0."upstream",'transaction_types',(SELECT coalesce(jsonb_agg(t1."value" ORDER BY t1.position),'[]'::jsonb) FROM planning.channel_transaction_types t1 WHERE t1.parent_id=t0.row_id),'leaves',(SELECT coalesce(jsonb_object_agg(t1.code,jsonb_build_array(t1."label",t1."channel",t1."transaction_type")),'{}'::jsonb) FROM planning.channel_leaves t1 WHERE t1.parent_id=t0.row_id),'stores',(SELECT coalesce(jsonb_object_agg(t1.code,(SELECT coalesce(jsonb_agg(jsonb_build_array(t2."valid_from",t2."valid_until",t2."leaf") ORDER BY t2.position),'[]'::jsonb) FROM planning.channel_stores_entries t2 WHERE t2.parent_id=t1.row_id)),'{}'::jsonb) FROM planning.channel_stores t1 WHERE t1.parent_id=t0.row_id)) FROM planning.channel t0 WHERE t0.source_id=s.id)
WHEN split_part(region,':',1)='customer' THEN (SELECT jsonb_build_object('upstream',t0."upstream",'unit',t0."unit",'channel',t0."channel",'sold_to',(SELECT coalesce(jsonb_object_agg(t1.code,(SELECT coalesce(jsonb_agg(jsonb_build_array(t2."valid_from",t2."valid_until",t2."customer_group") ORDER BY t2.position),'[]'::jsonb) FROM planning.customer_sold_to_entries t2 WHERE t2.parent_id=t1.row_id)),'{}'::jsonb) FROM planning.customer_sold_to t1 WHERE t1.parent_id=t0.row_id),'children',(SELECT coalesce(jsonb_object_agg(t1.code,(SELECT coalesce(jsonb_agg(t2."value" ORDER BY t2.position),'[]'::jsonb) FROM planning.customer_children_entries t2 WHERE t2.parent_id=t1.row_id)),'{}'::jsonb) FROM planning.customer_children t1 WHERE t1.parent_id=t0.row_id)) FROM planning.customer t0 WHERE t0.source_id=s.id)
WHEN split_part(region,':',1)='import' THEN (SELECT jsonb_build_object('producer',t0."producer",'snapshot',t0."snapshot",'sources',(SELECT coalesce(jsonb_agg(t1."value" ORDER BY t1.position),'[]'::jsonb) FROM planning.import_sources t1 WHERE t1.parent_id=t0.row_id),'totals',(SELECT coalesce(jsonb_object_agg(t1.code,jsonb_build_object('origin',t1."origin",'day',t1."day",'unit',t1."unit",'quantity',t1."quantity"::text)),'{}'::jsonb) FROM planning.import_totals t1 WHERE t1.parent_id=t0.row_id)) FROM planning.import t0 WHERE t0.source_id=s.id)
WHEN split_part(region,':',1)='demand' THEN (SELECT jsonb_build_object('upstream',t0."upstream",'base_unit',t0."base_unit",'types',(SELECT coalesce(jsonb_object_agg(t1.code,t1."value"),'{}'::jsonb) FROM planning.demand_types t1 WHERE t1.parent_id=t0.row_id),'conversions',(SELECT coalesce(jsonb_object_agg(t1.code,(SELECT coalesce(jsonb_agg(jsonb_build_array(t2."valid_from",t2."valid_until",t2."factor"::text) ORDER BY t2.position),'[]'::jsonb) FROM planning.demand_conversions_entries t2 WHERE t2.parent_id=t1.row_id)),'{}'::jsonb) FROM planning.demand_conversions t1 WHERE t1.parent_id=t0.row_id)) FROM planning.demand t0 WHERE t0.source_id=s.id)
WHEN split_part(region,':',1)='handover' THEN (SELECT jsonb_build_object('day',t0."day",'from',t0."from",'until',t0."until",'upstream',t0."upstream",'posts',(SELECT coalesce(jsonb_object_agg(t1.code,jsonb_build_object('owner',t1."owner",'backup',t1."backup",'signed_by',t1."signed_by",'customer',t1."customer",'submitter',t1."submitter",'due',t1."due",'eligible',(SELECT coalesce(jsonb_agg(t2."value" ORDER BY t2.position),'[]'::jsonb) FROM planning.handover_posts_eligible t2 WHERE t2.parent_id=t1.row_id))),'{}'::jsonb) FROM planning.handover_posts t1 WHERE t1.parent_id=t0.row_id)) FROM planning.handover t0 WHERE t0.source_id=s.id)
WHEN split_part(region,':',1)='calendar' THEN (SELECT jsonb_build_object('bu',t0."bu",'weeks',t0."weeks",'upstream',t0."upstream",'first_week',t0."first_week",'locations',(SELECT coalesce(jsonb_object_agg(t1.code,jsonb_build_object('zone',t1."zone",'off',(SELECT coalesce(jsonb_agg(t2."value" ORDER BY t2.position),'[]'::jsonb) FROM planning.calendar_locations_off t2 WHERE t2.parent_id=t1.row_id),'extra',(SELECT coalesce(jsonb_agg(t2."value" ORDER BY t2.position),'[]'::jsonb) FROM planning.calendar_locations_extra t2 WHERE t2.parent_id=t1.row_id))),'{}'::jsonb) FROM planning.calendar_locations t1 WHERE t1.parent_id=t0.row_id),'periods',(SELECT coalesce(jsonb_agg(jsonb_build_object('start',t1."start",'end',t1."end",'month',t1."month",'quarter',t1."quarter",'open',t1."open") ORDER BY t1.position),'[]'::jsonb) FROM planning.calendar_periods t1 WHERE t1.parent_id=t0.row_id)) FROM planning.calendar t0 WHERE t0.source_id=s.id)
WHEN split_part(region,':',1)='cycle' THEN (SELECT jsonb_build_object('location',t0."location",'upstream',t0."upstream",'segments',(SELECT coalesce(jsonb_agg(jsonb_build_object('id',t1."id",'start',t1."start",'end',t1."end") ORDER BY t1.position),'[]'::jsonb) FROM planning.cycle_segments t1 WHERE t1.parent_id=t0.row_id)) FROM planning.cycle t0 WHERE t0.source_id=s.id)
WHEN split_part(region,':',1)='freeze' THEN (SELECT jsonb_build_object('last',t0."last",'unit',t0."unit",'batch',t0."batch",'upstream',t0."upstream",'first',(SELECT coalesce(jsonb_object_agg(t1.code,t1."value"),'{}'::jsonb) FROM planning.freeze_first t1 WHERE t1.parent_id=t0.row_id),'roles',(SELECT coalesce(jsonb_object_agg(t1.code,(SELECT coalesce(jsonb_agg(t2."value" ORDER BY t2.position),'[]'::jsonb) FROM planning.freeze_roles_entries t2 WHERE t2.parent_id=t1.row_id)),'{}'::jsonb) FROM planning.freeze_roles t1 WHERE t1.parent_id=t0.row_id)) FROM planning.freeze t0 WHERE t0.source_id=s.id)
WHEN split_part(region,':',1)='template' THEN (SELECT jsonb_build_object('bu',t0."bu",'upstream',t0."upstream",'items',(SELECT coalesce(jsonb_agg(t1."value" ORDER BY t1.position),'[]'::jsonb) FROM planning.template_items t1 WHERE t1.parent_id=t0.row_id),'rules',(SELECT coalesce(jsonb_agg(t1."value" ORDER BY t1.position),'[]'::jsonb) FROM planning.template_rules t1 WHERE t1.parent_id=t0.row_id),'mbg_reviewers',(SELECT coalesce(jsonb_agg(t1."value" ORDER BY t1.position),'[]'::jsonb) FROM planning.template_mbg_reviewers t1 WHERE t1.parent_id=t0.row_id),'templates',(SELECT coalesce(jsonb_object_agg(t1.code,jsonb_build_object('pcg',t1."pcg",'line',t1."line",'mode',t1."mode")),'{}'::jsonb) FROM planning.template_templates t1 WHERE t1.parent_id=t0.row_id)) FROM planning.template t0 WHERE t0.source_id=s.id)
WHEN split_part(region,':',1)='submission' THEN (SELECT jsonb_build_object('upstream',t0."upstream",'auditor',t0."auditor",'submitter',t0."submitter",'escalate_to',t0."escalate_to",'auditors',(SELECT coalesce(jsonb_agg(t1."value" ORDER BY t1.position),'[]'::jsonb) FROM planning.submission_auditors t1 WHERE t1.parent_id=t0.row_id),'submitters',(SELECT coalesce(jsonb_agg(t1."value" ORDER BY t1.position),'[]'::jsonb) FROM planning.submission_submitters t1 WHERE t1.parent_id=t0.row_id),'ranges',(SELECT coalesce(jsonb_object_agg(t1.code,jsonb_build_object('customer',t1."customer",'machine',t1."machine",'configs',(SELECT coalesce(jsonb_agg(t2."value" ORDER BY t2.position),'[]'::jsonb) FROM planning.submission_ranges_configs t2 WHERE t2.parent_id=t1.row_id))),'{}'::jsonb) FROM planning.submission_ranges t1 WHERE t1.parent_id=t0.row_id)) FROM planning.submission t0 WHERE t0.source_id=s.id)
WHEN split_part(region,':',1)='comparison' THEN (SELECT jsonb_build_object('day',t0."day",'scope',t0."scope",'upstream',t0."upstream",'cutoff',t0."cutoff",'parent_version',t0."parent_version",'leaves',(SELECT coalesce(jsonb_agg(t1."value" ORDER BY t1.position),'[]'::jsonb) FROM planning.comparison_leaves t1 WHERE t1.parent_id=t0.row_id),'parameters',(SELECT jsonb_build_object('unit',t1."unit",'bucket',t1."bucket",'currency',t1."currency") FROM planning.comparison_parameters t1 WHERE t1.parent_id=t0.row_id),'facts',(SELECT coalesce(jsonb_agg(jsonb_build_object('leaf',t1."leaf",'quantity',t1."quantity"::text,'at',t1."at",'ref',t1."ref") ORDER BY t1.position),'[]'::jsonb) FROM planning.comparison_facts t1 WHERE t1.parent_id=t0.row_id)) FROM planning.comparison t0 WHERE t0.source_id=s.id)
WHEN split_part(region,':',1)='audit' THEN (SELECT jsonb_build_object('day',t0."day",'cutoff',t0."cutoff",'upstream',t0."upstream",'actions',(SELECT coalesce(jsonb_agg(jsonb_build_object('status',t1."status",'diff_ref',t1."diff_ref",'operator',t1."operator",'revision',t1."revision",'object_id',t1."object_id",'principal',t1."principal",'request_no',t1."request_no",'source_ref',t1."source_ref",'after_value',t1."after_value",'occurred_at',t1."occurred_at",'audit_action',t1."audit_action",'before_value',t1."before_value",'change_reason',t1."change_reason") ORDER BY t1.position),'[]'::jsonb) FROM planning.audit_actions t1 WHERE t1.parent_id=t0.row_id)) FROM planning.audit t0 WHERE t0.source_id=s.id)
WHEN split_part(region,':',1)='quality' THEN (SELECT jsonb_build_object('day',t0."day",'owner',t0."owner",'window',t0."window",'cutoff',t0."cutoff",'expected',(SELECT coalesce(jsonb_object_agg(t1.code,(SELECT coalesce(jsonb_agg(t2."value" ORDER BY t2.position),'[]'::jsonb) FROM planning.quality_expected_entries t2 WHERE t2.parent_id=t1.row_id)),'{}'::jsonb) FROM planning.quality_expected t1 WHERE t1.parent_id=t0.row_id),'paths',(SELECT coalesce(jsonb_agg(jsonb_build_object('key',t1."key",'path',t1."path",'start',t1."start",'end',t1."end",'at',t1."at") ORDER BY t1.position),'[]'::jsonb) FROM planning.quality_paths t1 WHERE t1.parent_id=t0.row_id)) FROM planning.quality t0 WHERE t0.source_id=s.id)
END AS config,active,expires,available FROM dp.source_registry s;
DO $$ BEGIN
 IF EXISTS (SELECT FROM dp.source_registry r LEFT JOIN dp.sale_source s USING(id)
            WHERE r.config IS DISTINCT FROM s.config) THEN
  RAISE EXCEPTION 'Source reconstruction differs, aborting migration';
 END IF;
END $$;
ALTER TABLE dp.source_registry DROP COLUMN config;
GRANT SELECT ON dp.sale_source TO dp_runtime,dp_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA planning TO dp_reader;
COMMIT;
