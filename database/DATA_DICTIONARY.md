# 本地 PostgreSQL 数据字典

共 151 张物理表、1133 个字段。字段按库内顺序排列。约束及索引来自 PostgreSQL 系统目录。

## 待迁移的 JSONB 列

本清单只统计物理存储，共 0 列。兼容视图在查询时生成的接口对象不计入。


## 表和字段

### dp.alembic_version

平台基础、授权、审批和审计

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_num|character varying(32)|是||version num|

- `PRIMARY KEY (version_num)`
- `CREATE UNIQUE INDEX alembic_version_pkc ON dp.alembic_version USING btree (version_num)`

### dp.audit

平台基础、授权、审批和审计

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|request_id|uuid|是||请求标识|
|actor|text|是||操作人|
|model|text|是||计划范围|
|action|text|是||action|
|result|text|是||操作结果|
|at_time|timestamp with time zone|否|now()|at time|

- `PRIMARY KEY (request_id)`
- `CREATE UNIQUE INDEX audit_pkey ON dp.audit USING btree (request_id)`

### dp.catalog_eligibility

平台基础、授权、审批和审计

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|set_id|bigint|是||set id|
|sku|text|是||产品编码|
|ordinal|integer|是||ordinal|
|mtm|text|否||mtm|

- `PRIMARY KEY (set_id, sku, ordinal)`
- `FOREIGN KEY (set_id, mtm) REFERENCES dp.catalog_parent(set_id, mtm)`
- `FOREIGN KEY (set_id, sku) REFERENCES dp.catalog_sku(set_id, sku)`
- `CREATE UNIQUE INDEX catalog_eligibility_pkey ON dp.catalog_eligibility USING btree (set_id, sku, ordinal)`

### dp.catalog_parent

平台基础、授权、审批和审计

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|set_id|bigint|是||set id|
|mtm|text|是||mtm|
|family|text|否||family|
|model_code|text|否||model code|
|valid_from|date|否||生效日|
|valid_to|date|否||失效日（不含）|

- `PRIMARY KEY (set_id, mtm)`
- `FOREIGN KEY (set_id) REFERENCES dp.evidence_set(id)`
- `CREATE UNIQUE INDEX catalog_parent_pkey ON dp.catalog_parent USING btree (set_id, mtm)`

### dp.catalog_sku

平台基础、授权、审批和审计

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|set_id|bigint|是||set id|
|sku|text|是||产品编码|
|valid_from|date|否||生效日|
|valid_to|date|否||失效日（不含）|
|required_order|integer|否||required order|
|color|text|否||color|
|memory_gb|integer|否||memory gb|
|storage_gb|integer|否||storage gb|

- `PRIMARY KEY (set_id, sku)`
- `FOREIGN KEY (set_id) REFERENCES dp.evidence_set(id)`
- `CREATE UNIQUE INDEX catalog_sku_pkey ON dp.catalog_sku USING btree (set_id, sku)`

### dp.consumer_receipt

DP-01-001 产品、配置映射与发布

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|event_id|uuid|是||发布事件|
|target|text|是||目标系统|
|ack_ref|uuid|是|gen_random_uuid()|ack ref|

- `UNIQUE (ack_ref)`
- `FOREIGN KEY (event_id, target) REFERENCES dp.mapping_outbox(event_id, target)`
- `PRIMARY KEY (event_id, target)`
- `CREATE UNIQUE INDEX consumer_receipt_ack_ref_key ON dp.consumer_receipt USING btree (ack_ref)`
- `CREATE UNIQUE INDEX consumer_receipt_pkey ON dp.consumer_receipt USING btree (event_id, target)`

### dp.cycle_entry

DP-01-007 周月节奏

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|source_ref|text|是||来源引用|
|revision|integer|是||revision|
|actor|text|是||操作人|
|note|text|是||note|
|status|text|是||执行状态|
|recorded_at|timestamp with time zone|是||recorded at|
|request_id|uuid|是||请求标识|

- `PRIMARY KEY (version_id, source_ref, revision)`
- `UNIQUE (request_id)`
- `CHECK ((status = ANY (ARRAY['draft'::text, 'submitted'::text, 'late'::text])))`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE UNIQUE INDEX cycle_entry_pkey ON dp.cycle_entry USING btree (version_id, source_ref, revision)`
- `CREATE UNIQUE INDEX cycle_entry_request_id_key ON dp.cycle_entry USING btree (request_id)`

### dp.delivery

平台基础、授权、审批和审计

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|event_id|uuid|是||发布事件|
|target|text|是||目标系统|
|attempt|integer|是|0|attempt|
|lease_until|timestamp with time zone|否||lease until|
|lease_id|uuid|否||lease id|
|ack_at|timestamp with time zone|否||ack at|

- `FOREIGN KEY (event_id) REFERENCES dp.review(id)`
- `PRIMARY KEY (event_id, target)`
- `CREATE UNIQUE INDEX delivery_pkey ON dp.delivery USING btree (event_id, target)`

### dp.delivery_log

平台基础、授权、审批和审计

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|event_id|uuid|是||发布事件|
|target|text|是||目标系统|
|seq|integer|是||seq|
|actor|text|是||操作人|
|observed_at|timestamp with time zone|是|clock_timestamp()|observed at|
|status|text|是||执行状态|
|attempts|integer|是||attempts|
|sent_at|timestamp with time zone|否||sent at|
|last_error|text|否||last error|
|ack_ref|uuid|否||ack ref|

- `FOREIGN KEY (ack_ref) REFERENCES dp.consumer_receipt(ack_ref)`
- `CHECK (((status = 'acked'::text) = (ack_ref IS NOT NULL)))`
- `FOREIGN KEY (event_id, target) REFERENCES dp.mapping_outbox(event_id, target)`
- `PRIMARY KEY (event_id, target, seq)`
- `CHECK ((status = ANY (ARRAY['queued'::text, 'failed'::text, 'acked'::text, 'suspended'::text])))`
- `CREATE UNIQUE INDEX delivery_log_pkey ON dp.delivery_log USING btree (event_id, target, seq)`

### dp.evidence_field

平台基础、授权、审批和审计

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|set_id|bigint|是||set id|
|path|text[]|是||path|
|parent_path|text[]|否||parent path|
|field_name|text|否||field name|
|ordinal|integer|否||ordinal|
|kind|text|是||kind|
|text_value|text|否||text value|
|number_value|numeric|否||number value|
|boolean_value|boolean|否||boolean value|

- `CHECK (((text_value IS NOT NULL) = (kind = 'string'::text)))`
- `CHECK (((number_value IS NOT NULL) = (kind = 'number'::text)))`
- `CHECK (((boolean_value IS NOT NULL) = (kind = 'boolean'::text)))`
- `CHECK ((kind = ANY (ARRAY['object'::text, 'array'::text, 'null'::text, 'string'::text, 'boolean'::text, 'number'::text])))`
- `PRIMARY KEY (set_id, path)`
- `FOREIGN KEY (set_id) REFERENCES dp.evidence_set(id) ON DELETE CASCADE`
- `FOREIGN KEY (set_id, parent_path) REFERENCES dp.evidence_field(set_id, path) DEFERRABLE INITIALLY DEFERRED`
- `CREATE UNIQUE INDEX evidence_field_pkey ON dp.evidence_field USING btree (set_id, path)`
- `CREATE INDEX evidence_members ON dp.evidence_field USING btree (set_id, parent_path)`

### dp.evidence_set

平台基础、授权、审批和审计

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|id|bigint|是|IDENTITY|记录标识|
|origin|text|是||origin|
|created_at|timestamp with time zone|是|clock_timestamp()|created at|

- `PRIMARY KEY (id)`
- `CREATE UNIQUE INDEX evidence_set_pkey ON dp.evidence_set USING btree (id)`

### dp.export_column

平台基础、授权、审批和审计

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|set_id|bigint|是||set id|
|ordinal|integer|是||ordinal|
|field_name|text|是||field name|

- `PRIMARY KEY (set_id, ordinal)`
- `FOREIGN KEY (set_id) REFERENCES dp.evidence_set(id)`
- `CREATE UNIQUE INDEX export_column_pkey ON dp.export_column USING btree (set_id, ordinal)`

### dp.fact_snapshot_header

DP-01-001 产品、配置映射与发布

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|model|text|是||计划范围|
|ref|text|是||ref|
|unit|text|是||计量单位|
|facts_set_id|bigint|是||facts set id|

- `FOREIGN KEY (facts_set_id) REFERENCES dp.evidence_set(id)`
- `FOREIGN KEY (model) REFERENCES dp.mapping_policy_header(model)`
- `PRIMARY KEY (model, ref)`
- `CREATE UNIQUE INDEX fact_snapshot_pkey ON dp.fact_snapshot_header USING btree (model, ref)`

### dp.grant_scope

平台基础、授权、审批和审计

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|actor|text|是||操作人|
|tenant|text|是||租户|
|bu|text|是||业务单元|
|model|text|是||计划范围|
|role|text|是||角色|
|full_scope|boolean|是|true|full scope|
|quantity|boolean|是|false|数量或数量可见权限|

- `PRIMARY KEY (actor, tenant, bu, model, role)`
- `CHECK ((role = ANY (ARRAY['editor'::text, 'reviewer'::text, 'publisher'::text, 'auditor'::text])))`
- `FOREIGN KEY (tenant, bu, model) REFERENCES dp.scope(tenant, bu, model)`
- `CREATE UNIQUE INDEX grant_scope_pkey ON dp.grant_scope USING btree (actor, tenant, bu, model, role)`

### dp.mapping_action_header

DP-01-001 产品、配置映射与发布

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|request_id|uuid|是||请求标识|
|draft_id|bigint|否||draft id|
|actor|text|是||操作人|
|action|text|是||action|
|idem|text|是||幂等键|
|payload_set_id|bigint|是||payload set id|
|result_set_id|bigint|是||result set id|
|created_at|timestamp with time zone|否|now()|created at|

- `UNIQUE (draft_id, actor, action, idem)`
- `FOREIGN KEY (draft_id) REFERENCES dp.mapping_draft_header(id)`
- `FOREIGN KEY (payload_set_id) REFERENCES dp.evidence_set(id)`
- `FOREIGN KEY (result_set_id) REFERENCES dp.evidence_set(id)`
- `PRIMARY KEY (request_id)`
- `CREATE UNIQUE INDEX mapping_action_draft_id_actor_action_idem_key ON dp.mapping_action_header USING btree (draft_id, actor, action, idem)`
- `CREATE UNIQUE INDEX mapping_action_pkey ON dp.mapping_action_header USING btree (request_id)`

### dp.mapping_check_header

DP-01-001 产品、配置映射与发布

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|id|uuid|是||记录标识|
|draft_id|bigint|是||draft id|
|rev|bigint|是||修订号|
|content_hash|text|是||content hash|
|generation|bigint|是||发布代次|
|evidence_set_id|bigint|是||evidence set id|
|created_at|timestamp with time zone|否|now()|created at|

- `FOREIGN KEY (draft_id, rev) REFERENCES dp.mapping_revision_header(draft_id, rev)`
- `FOREIGN KEY (evidence_set_id) REFERENCES dp.evidence_set(id)`
- `PRIMARY KEY (id)`
- `CREATE UNIQUE INDEX mapping_check_pkey ON dp.mapping_check_header USING btree (id)`

### dp.mapping_draft_header

DP-01-001 产品、配置映射与发布

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|id|bigint|是|IDENTITY|记录标识|
|base_id|bigint|是||base id|
|code|text|是||业务键|
|source_ref|text|是||来源引用|
|catalog_set_id|bigint|是||catalog set id|
|rev|bigint|是||修订号|
|state|text|是|'draft'::text|流程状态|

- `UNIQUE (base_id, code)`
- `FOREIGN KEY (base_id) REFERENCES dp.product_version(id)`
- `FOREIGN KEY (catalog_set_id) REFERENCES dp.evidence_set(id)`
- `PRIMARY KEY (id)`
- `CHECK ((rev > 0))`
- `CREATE UNIQUE INDEX mapping_draft_base_id_code_key ON dp.mapping_draft_header USING btree (base_id, code)`
- `CREATE UNIQUE INDEX mapping_draft_pkey ON dp.mapping_draft_header USING btree (id)`

### dp.mapping_import_header

DP-01-001 产品、配置映射与发布

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|id|uuid|是||记录标识|
|draft_id|bigint|是||draft id|
|actor|text|是||操作人|
|base_rev|bigint|是||base rev|
|source_hash|text|是||来源摘要|
|filename|text|是||filename|
|raw_data|bytea|是||raw data|
|file_hash|text|是||file hash|
|idem|text|是||幂等键|
|status|text|是|'RECEIVED'::text|执行状态|
|created_at|timestamp with time zone|是|now()|created at|
|started|timestamp with time zone|否||started|
|expires_at|timestamp with time zone|否||expires at|
|report_set_id|bigint|否||report set id|
|digest|text|否||digest|
|receipt_set_id|bigint|否||receipt set id|

- `UNIQUE (draft_id, actor, idem)`
- `FOREIGN KEY (draft_id) REFERENCES dp.mapping_draft_header(id)`
- `FOREIGN KEY (receipt_set_id) REFERENCES dp.evidence_set(id)`
- `FOREIGN KEY (report_set_id) REFERENCES dp.evidence_set(id)`
- `PRIMARY KEY (id)`
- `CHECK ((status = ANY (ARRAY['RECEIVED'::text, 'CHECKING'::text, 'READY'::text, 'REJECTED'::text, 'APPLIED'::text, 'EXPIRED'::text])))`
- `CREATE INDEX import_pending ON dp.mapping_import_header USING btree (created_at) WHERE (status = ANY (ARRAY['RECEIVED'::text, 'CHECKING'::text]))`
- `CREATE UNIQUE INDEX mapping_import_draft_id_actor_idem_key ON dp.mapping_import_header USING btree (draft_id, actor, idem)`
- `CREATE UNIQUE INDEX mapping_import_pkey ON dp.mapping_import_header USING btree (id)`

### dp.mapping_notice

DP-01-001 产品、配置映射与发布

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|task_id|uuid|是||task id|
|kind|text|是||kind|
|recipient|text|是||recipient|
|created_at|timestamp with time zone|否|now()|created at|

- `PRIMARY KEY (task_id, kind, recipient)`
- `FOREIGN KEY (task_id) REFERENCES dp.mapping_task(id)`
- `CREATE UNIQUE INDEX mapping_notice_pkey ON dp.mapping_notice USING btree (task_id, kind, recipient)`

### dp.mapping_outbox

DP-01-001 产品、配置映射与发布

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|event_id|uuid|是||发布事件|
|target|text|是||目标系统|
|status|text|是|'pending'::text|执行状态|

- `FOREIGN KEY (event_id) REFERENCES dp.mapping_publication_header(event_id)`
- `PRIMARY KEY (event_id, target)`
- `CREATE UNIQUE INDEX mapping_outbox_pkey ON dp.mapping_outbox USING btree (event_id, target)`

### dp.mapping_policy_header

DP-01-001 产品、配置映射与发布

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|model|text|是||计划范围|
|tenant|text|是|'T-DEMO'::text|租户|
|bu|text|是|'MBG'::text|业务单元|
|generation|bigint|是|1|发布代次|
|calendar|text|否||calendar|
|facts_set_id|bigint|是||facts set id|

- `FOREIGN KEY (facts_set_id) REFERENCES dp.evidence_set(id)`
- `PRIMARY KEY (model)`
- `FOREIGN KEY (tenant, bu, model) REFERENCES dp.scope(tenant, bu, model)`
- `CREATE UNIQUE INDEX mapping_policy_pkey ON dp.mapping_policy_header USING btree (model)`

### dp.mapping_preview_header

DP-01-001 产品、配置映射与发布

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|token|uuid|是||token|
|draft_id|bigint|否||draft id|
|actor|text|是||操作人|
|rev|bigint|是||修订号|
|payload_set_id|bigint|是||payload set id|
|proposed_set_id|bigint|是||proposed set id|
|expires|timestamp with time zone|是||到期时间|

- `FOREIGN KEY (draft_id) REFERENCES dp.mapping_draft_header(id)`
- `FOREIGN KEY (payload_set_id) REFERENCES dp.evidence_set(id)`
- `FOREIGN KEY (proposed_set_id) REFERENCES dp.evidence_set(id)`
- `PRIMARY KEY (token)`
- `CREATE UNIQUE INDEX mapping_preview_pkey ON dp.mapping_preview_header USING btree (token)`

### dp.mapping_publication_header

DP-01-001 产品、配置映射与发布

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|event_id|uuid|是||发布事件|
|version_id|bigint|否||版本标识|
|task_id|uuid|否||task id|
|model|text|是||计划范围|
|generation|bigint|是||发布代次|
|published_by|text|是||published by|
|published_at|timestamp with time zone|否|now()|published at|
|snapshot_set_id|bigint|是||snapshot set id|

- `FOREIGN KEY (snapshot_set_id) REFERENCES dp.evidence_set(id)`
- `UNIQUE (model, generation)`
- `PRIMARY KEY (event_id)`
- `FOREIGN KEY (task_id) REFERENCES dp.mapping_task(id)`
- `UNIQUE (task_id)`
- `FOREIGN KEY (version_id) REFERENCES dp.product_version(id)`
- `UNIQUE (version_id)`
- `CREATE UNIQUE INDEX mapping_publication_model_generation_key ON dp.mapping_publication_header USING btree (model, generation)`
- `CREATE UNIQUE INDEX mapping_publication_pkey ON dp.mapping_publication_header USING btree (event_id)`
- `CREATE UNIQUE INDEX mapping_publication_task_id_key ON dp.mapping_publication_header USING btree (task_id)`
- `CREATE UNIQUE INDEX mapping_publication_version_id_key ON dp.mapping_publication_header USING btree (version_id)`

### dp.mapping_revision_header

DP-01-001 产品、配置映射与发布

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|draft_id|bigint|是||draft id|
|rev|bigint|是||修订号|
|paths_set_id|bigint|是||paths set id|
|substitutions_set_id|bigint|是||substitutions set id|
|actor|text|是||操作人|
|action|text|是||action|
|request_id|uuid|是||请求标识|
|idem|text|是||幂等键|
|payload_set_id|bigint|是||payload set id|
|created_at|timestamp with time zone|否|now()|created at|

- `UNIQUE (draft_id, actor, action, idem)`
- `FOREIGN KEY (draft_id) REFERENCES dp.mapping_draft_header(id)`
- `FOREIGN KEY (paths_set_id) REFERENCES dp.evidence_set(id)`
- `FOREIGN KEY (payload_set_id) REFERENCES dp.evidence_set(id)`
- `FOREIGN KEY (substitutions_set_id) REFERENCES dp.evidence_set(id)`
- `PRIMARY KEY (draft_id, rev)`
- `UNIQUE (request_id)`
- `CREATE UNIQUE INDEX mapping_revision_draft_id_actor_action_idem_key ON dp.mapping_revision_header USING btree (draft_id, actor, action, idem)`
- `CREATE UNIQUE INDEX mapping_revision_pkey ON dp.mapping_revision_header USING btree (draft_id, rev)`
- `CREATE UNIQUE INDEX mapping_revision_request_id_key ON dp.mapping_revision_header USING btree (request_id)`

### dp.mapping_task

DP-01-001 产品、配置映射与发布

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|id|uuid|是||记录标识|
|draft_id|bigint|否||draft id|
|round_no|integer|是||round no|
|task_rev|integer|是|1|task rev|
|report_id|uuid|否||报告标识|
|submitter|text|是||submitter|
|submitted_at|timestamp with time zone|否|now()|submitted at|
|due_at|timestamp with time zone|是||due at|
|remind_at|timestamp with time zone|是||remind at|
|owner_name|text|否||owner name|
|status|text|是||执行状态|
|decision|text|否||decision|
|issue|text|否||issue|
|decided_at|timestamp with time zone|否||decided at|

- `CHECK ((owner_name <> submitter))`
- `FOREIGN KEY (draft_id) REFERENCES dp.mapping_draft_header(id)`
- `UNIQUE (draft_id, round_no)`
- `PRIMARY KEY (id)`
- `FOREIGN KEY (report_id) REFERENCES dp.mapping_check_header(id)`
- `UNIQUE (report_id)`
- `CREATE UNIQUE INDEX mapping_task_draft_id_round_no_key ON dp.mapping_task USING btree (draft_id, round_no)`
- `CREATE UNIQUE INDEX mapping_task_pkey ON dp.mapping_task USING btree (id)`
- `CREATE UNIQUE INDEX mapping_task_report_id_key ON dp.mapping_task USING btree (report_id)`
- `CREATE UNIQUE INDEX one_mapping_task ON dp.mapping_task USING btree (draft_id) WHERE (status = ANY (ARRAY['waiting'::text, 'claimed'::text, 'approved'::text]))`

### dp.master_observation

DP-10-005 共享主数据问题跟踪

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|ticket_id|uuid|是||ticket id|
|check_id|uuid|是||check id|
|outcome|text|是||outcome|
|observed|timestamp with time zone|是|clock_timestamp()|observed|

- `FOREIGN KEY (check_id) REFERENCES dp.sale_check_header(id) DEFERRABLE INITIALLY DEFERRED`
- `CHECK ((outcome = ANY (ARRAY['OPEN'::text, 'RETEST_OK'::text])))`
- `PRIMARY KEY (ticket_id, check_id)`
- `FOREIGN KEY (ticket_id) REFERENCES dp.master_ticket(id)`
- `CREATE UNIQUE INDEX master_observation_pkey ON dp.master_observation USING btree (ticket_id, check_id)`

### dp.master_ticket

DP-10-005 共享主数据问题跟踪

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|id|uuid|是||记录标识|
|model|text|是||计划范围|
|region|text|是||功能分区及区域|
|issue_key|text|是||issue key|
|owner_code|text|是||owner code|
|prior_id|uuid|否||prior id|
|opened|timestamp with time zone|是|clock_timestamp()|opened|
|last_seen|timestamp with time zone|是|clock_timestamp()|last seen|
|closed|timestamp with time zone|否||closed|

- `PRIMARY KEY (id)`
- `FOREIGN KEY (prior_id) REFERENCES dp.master_ticket(id)`
- `CREATE UNIQUE INDEX master_open ON dp.master_ticket USING btree (model, region, issue_key) WHERE (closed IS NULL)`
- `CREATE UNIQUE INDEX master_ticket_pkey ON dp.master_ticket USING btree (id)`

### dp.plan_receipt

DP-01-001 产品、配置映射与发布

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|model|text|是||计划范围|
|batch|text|是||batch|
|request_id|uuid|是||请求标识|
|created_at|timestamp with time zone|是|clock_timestamp()|created at|

- `PRIMARY KEY (model, batch)`
- `FOREIGN KEY (request_id) REFERENCES dp.resolution_header(request_id)`
- `UNIQUE (request_id)`
- `CREATE UNIQUE INDEX plan_receipt_pkey ON dp.plan_receipt USING btree (model, batch)`
- `CREATE UNIQUE INDEX plan_receipt_request_id_key ON dp.plan_receipt USING btree (request_id)`

### dp.product_fact

DP-01-001 产品、配置映射与发布

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|set_id|bigint|是||set id|
|ordinal|integer|是||ordinal|
|id|text|是||记录标识|
|sku|text|是||产品编码|
|day|date|是||业务日期|
|qty|numeric|是||qty|

- `PRIMARY KEY (set_id, ordinal)`
- `FOREIGN KEY (set_id) REFERENCES dp.evidence_set(id)`
- `CREATE UNIQUE INDEX product_fact_pkey ON dp.product_fact USING btree (set_id, ordinal)`

### dp.product_path

DP-01-001 产品、配置映射与发布

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|bigint|是||版本标识|
|sku|text|是||产品编码|
|family|text|是||family|
|model_code|text|是||model code|
|mtm|text|是||mtm|
|valid_from|date|是||生效日|
|valid_to|date|是||失效日（不含）|
|in_scope|boolean|是||in scope|
|color|text|否||color|
|memory|text|否||memory|
|storage|text|否||storage|

- `CHECK ((valid_from < valid_to))`
- `PRIMARY KEY (version_id, sku, valid_from)`
- `FOREIGN KEY (version_id) REFERENCES dp.product_version(id)`
- `CREATE UNIQUE INDEX product_path_pkey ON dp.product_path USING btree (version_id, sku, valid_from)`

### dp.product_version

DP-01-001 产品、配置映射与发布

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|id|bigint|是|IDENTITY|记录标识|
|tenant|text|是||租户|
|bu|text|是||业务单元|
|model|text|是||计划范围|
|version_code|text|是||version code|
|snapshot_id|text|是||snapshot id|
|window_from|date|是||window from|
|window_to|date|是||window to|
|is_current|boolean|是||is current|

- `CHECK ((window_from < window_to))`
- `PRIMARY KEY (id)`
- `FOREIGN KEY (tenant, bu, model) REFERENCES dp.scope(tenant, bu, model)`
- `UNIQUE (tenant, bu, model, version_code)`
- `CREATE UNIQUE INDEX product_current ON dp.product_version USING btree (tenant, bu, model) WHERE is_current`
- `CREATE UNIQUE INDEX product_version_pkey ON dp.product_version USING btree (id)`
- `CREATE UNIQUE INDEX product_version_tenant_bu_model_version_code_key ON dp.product_version USING btree (tenant, bu, model, version_code)`

### dp.report_export_header

T10 与 S02 报表、导出

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|id|uuid|是||记录标识|
|report_id|uuid|否||报告标识|
|fields_set_id|bigint|是||fields set id|
|checksum|text|是||checksum|
|expires_at|timestamp with time zone|否|(clock_timestamp() + '24:00:00'::interval)|expires at|

- `FOREIGN KEY (fields_set_id) REFERENCES dp.evidence_set(id)`
- `PRIMARY KEY (id)`
- `FOREIGN KEY (report_id) REFERENCES dp.report_snapshot_header(id)`
- `CREATE UNIQUE INDEX report_export_pkey ON dp.report_export_header USING btree (id)`

### dp.report_snapshot_header

T10 与 S02 报表、导出

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|id|uuid|是||记录标识|
|actor|text|是||操作人|
|model|text|是||计划范围|
|kind|text|是||kind|
|needs_quantity|boolean|是||needs quantity|
|needs_file|boolean|是||needs file|
|filters_set_id|bigint|是||filters set id|
|rows_set_id|bigint|是||rows set id|
|created_at|timestamp with time zone|否|clock_timestamp()|created at|
|region|text|否||功能分区及区域|
|idem|text|否||幂等键|

- `FOREIGN KEY (filters_set_id) REFERENCES dp.evidence_set(id)`
- `FOREIGN KEY (rows_set_id) REFERENCES dp.evidence_set(id)`
- `PRIMARY KEY (id)`
- `CREATE UNIQUE INDEX report_request_scope ON dp.report_snapshot_header USING btree (model, region, actor, idem) WHERE (idem IS NOT NULL)`
- `CREATE UNIQUE INDEX report_snapshot_pkey ON dp.report_snapshot_header USING btree (id)`

### dp.resolution_header

DP-01-001 产品、配置映射与发布

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|request_id|uuid|是||请求标识|
|version_id|bigint|是||版本标识|
|actor|text|是||操作人|
|batch|text|否||batch|
|inputs_set_id|bigint|是||inputs set id|
|result_set_id|bigint|是||result set id|
|created_at|timestamp with time zone|是|clock_timestamp()|created at|

- `FOREIGN KEY (inputs_set_id) REFERENCES dp.evidence_set(id)`
- `FOREIGN KEY (result_set_id) REFERENCES dp.evidence_set(id)`
- `PRIMARY KEY (request_id)`
- `FOREIGN KEY (request_id) REFERENCES dp.audit(request_id)`
- `FOREIGN KEY (version_id) REFERENCES dp.product_version(id)`
- `CREATE UNIQUE INDEX resolution_pkey ON dp.resolution_header USING btree (request_id)`

### dp.review

平台基础、授权、审批和审计

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|id|uuid|是||记录标识|
|tenant|text|是||租户|
|bu|text|是||业务单元|
|model|text|是||计划范围|
|editor|text|是||编辑人|
|reviewer|text|否||复核人|
|rev|bigint|是|1|修订号|
|state|text|是|'submitted'::text|流程状态|

- `CHECK ((editor <> reviewer))`
- `CHECK (((state = 'submitted'::text) = (reviewer IS NULL)))`
- `PRIMARY KEY (id)`
- `CHECK ((state = ANY (ARRAY['submitted'::text, 'approved'::text, 'published'::text])))`
- `FOREIGN KEY (tenant, bu, model) REFERENCES dp.scope(tenant, bu, model)`
- `CREATE UNIQUE INDEX review_pkey ON dp.review USING btree (id)`

### dp.revision_path

平台基础、授权、审批和审计

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|set_id|bigint|是||set id|
|ordinal|integer|是||ordinal|
|path_id|text|是||path id|
|sku|text|是||产品编码|
|mtm|text|是||mtm|
|valid_from|date|是||生效日|
|valid_to|date|是||失效日（不含）|
|reason|text|否||reason|
|source_row|integer|否||source row|

- `CHECK ((valid_from < valid_to))`
- `PRIMARY KEY (set_id, ordinal)`
- `FOREIGN KEY (set_id) REFERENCES dp.evidence_set(id)`
- `UNIQUE (set_id, path_id)`
- `CREATE UNIQUE INDEX revision_path_pkey ON dp.revision_path USING btree (set_id, ordinal)`
- `CREATE UNIQUE INDEX revision_path_set_id_path_id_key ON dp.revision_path USING btree (set_id, path_id)`

### dp.revision_substitution

平台基础、授权、审批和审计

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|set_id|bigint|是||set id|
|ordinal|integer|是||ordinal|
|from_sku|text|是||from sku|
|to_sku|text|是||to sku|
|valid_from|date|是||生效日|
|valid_to|date|是||失效日（不含）|
|approval_ref|text|是||approval ref|

- `CHECK ((valid_from < valid_to))`
- `PRIMARY KEY (set_id, ordinal)`
- `FOREIGN KEY (set_id) REFERENCES dp.evidence_set(id)`
- `CREATE UNIQUE INDEX revision_substitution_pkey ON dp.revision_substitution USING btree (set_id, ordinal)`

### dp.sale_access

S02 共享来源与流程

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|model|text|是||计划范围|
|region|text|是||功能分区及区域|
|actor|text|是||操作人|
|metrics|boolean|否|true|metrics|
|download|boolean|否|false|download|
|customer_ids|text[]|否||customer ids|

- `PRIMARY KEY (model, region, actor)`
- `CREATE UNIQUE INDEX sale_access_pkey ON dp.sale_access USING btree (model, region, actor)`

### dp.sale_action_header

S02 共享来源与流程

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|request_id|uuid|是||请求标识|
|model|text|否||计划范围|
|region|text|否||功能分区及区域|
|actor|text|否||操作人|
|op|text|否||op|
|idem|text|否||幂等键|
|fingerprint|text|否||fingerprint|
|version_id|uuid|否||版本标识|
|result_set_id|bigint|是||result set id|
|note|text|否||note|
|created|timestamp with time zone|否|clock_timestamp()|创建时刻|

- `FOREIGN KEY (result_set_id) REFERENCES dp.evidence_set(id)`
- `UNIQUE (model, region, actor, idem)`
- `PRIMARY KEY (request_id)`
- `FOREIGN KEY (request_id) REFERENCES dp.audit(request_id)`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE UNIQUE INDEX sale_action_model_region_actor_idem_key ON dp.sale_action_header USING btree (model, region, actor, idem)`
- `CREATE UNIQUE INDEX sale_action_pkey ON dp.sale_action_header USING btree (request_id)`

### dp.sale_check_header

S02 共享来源与流程

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|id|uuid|是||记录标识|
|version_id|uuid|否||版本标识|
|rev|integer|是||修订号|
|evidence_set_id|bigint|是||evidence set id|
|created|timestamp with time zone|否|clock_timestamp()|创建时刻|

- `FOREIGN KEY (evidence_set_id) REFERENCES dp.evidence_set(id)`
- `PRIMARY KEY (id)`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE UNIQUE INDEX sale_check_pkey ON dp.sale_check_header USING btree (id)`

### dp.sale_delivery

S02 共享来源与流程

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|event_id|uuid|是||发布事件|
|target|text|是||目标系统|
|seq|integer|是||seq|
|status|text|否||执行状态|
|created|timestamp with time zone|否|clock_timestamp()|创建时刻|

- `FOREIGN KEY (event_id) REFERENCES dp.sale_event_header(id)`
- `PRIMARY KEY (event_id, target, seq)`
- `CREATE UNIQUE INDEX sale_delivery_pkey ON dp.sale_delivery USING btree (event_id, target, seq)`

### dp.sale_event_header

S02 共享来源与流程

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|id|uuid|是||记录标识|
|version_id|uuid|否||版本标识|
|model|text|否||计划范围|
|region|text|否||功能分区及区域|
|generation|integer|否||发布代次|
|payload_set_id|bigint|是||payload set id|
|created|timestamp with time zone|否|clock_timestamp()|创建时刻|

- `FOREIGN KEY (payload_set_id) REFERENCES dp.evidence_set(id)`
- `UNIQUE (model, region, generation)`
- `PRIMARY KEY (id)`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `UNIQUE (version_id)`
- `CREATE UNIQUE INDEX sale_event_model_region_generation_key ON dp.sale_event_header USING btree (model, region, generation)`
- `CREATE UNIQUE INDEX sale_event_pkey ON dp.sale_event_header USING btree (id)`
- `CREATE UNIQUE INDEX sale_event_version_id_key ON dp.sale_event_header USING btree (version_id)`

### dp.sale_notice

S02 共享来源与流程

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|task|text|是||task|
|kind|text|是||kind|
|created|timestamp with time zone|否|now()|创建时刻|

- `PRIMARY KEY (task, kind)`
- `CREATE UNIQUE INDEX sale_notice_pkey ON dp.sale_notice USING btree (task, kind)`

### dp.scope

平台基础、授权、审批和审计

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|tenant|text|是||租户|
|bu|text|是||业务单元|
|model|text|是||计划范围|
|rev|bigint|是|1|修订号|

- `CHECK (((tenant <> ''::text) AND (bu <> ''::text) AND (model <> ''::text)))`
- `PRIMARY KEY (tenant, bu, model)`
- `CHECK ((rev > 0))`
- `CREATE UNIQUE INDEX scope_pkey ON dp.scope USING btree (tenant, bu, model)`

### dp.source_registry

S02 共享来源与流程

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|id|text|是||记录标识|
|model|text|是||计划范围|
|region|text|是||功能分区及区域|
|product_id|bigint|是||product id|
|active|boolean|是|true|active|
|expires|timestamp with time zone|是||到期时间|
|available|timestamp with time zone|是|now()|available|

- `PRIMARY KEY (id)`
- `FOREIGN KEY (product_id) REFERENCES dp.product_version(id)`
- `CREATE UNIQUE INDEX sale_source_pkey ON dp.source_registry USING btree (id)`

### dp.version_header

S02 共享来源与流程

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|id|uuid|是||记录标识|
|model|text|是||计划范围|
|region|text|是||功能分区及区域|
|source_id|text|否||来源标识|
|rev|integer|是||修订号|
|state|text|是||流程状态|
|created|timestamp with time zone|否|clock_timestamp()|创建时刻|
|base|integer|否||基线代次|
|source_hash|text|否||来源摘要|
|round|integer|否||审批轮次|
|job|uuid|否||后台作业|
|requested_by|text|否||requested by|
|report_id|uuid|否||报告标识|

- `PRIMARY KEY (id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX sale_candidate ON dp.version_header USING btree (model, region) WHERE (state <> 'CONFIRMED'::text)`
- `CREATE UNIQUE INDEX sale_version_pkey ON dp.version_header USING btree (id)`

### planning.attainment_line

DP-02-010 客户预测与兑现率 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|customer_code|text|否||客户编码|
|sku_code|text|否||SKU 编码|
|target_period|text|否||目标期|
|lead_time|text|否||提前期编码|
|due_qty|text|否||到期原报|
|shipped_qty|text|否||发运量原值|
|next_qty|text|否||下期原报|
|source_line|text|否||业务来源行|
|change_seq|text|否||来源变更序号|
|event_type|text|否||快照、修订、发运或冲销|
|reversal_ref|text|否||被冲销来源行|
|updated_at|text|否||来源更新时间|
|received_at|text|否||来源接收时间|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE INDEX attainment_business_key ON planning.attainment_line USING btree (version_id, customer_code, sku_code, target_period, lead_time, source_line)`
- `CREATE UNIQUE INDEX attainment_line_pkey ON planning.attainment_line USING btree (version_id, "position")`

### planning.attainment_period

DP-02-010 客户预测与兑现率 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|target_period|text|是||目标期|
|due_date|date|是||目标到期日|
|closed_at|timestamp with time zone|否||关账时间|

- `CHECK (((closed_at IS NULL) OR (((closed_at AT TIME ZONE 'Asia/Shanghai'::text))::date >= due_date)))`
- `PRIMARY KEY (source_id, target_period)`
- `FOREIGN KEY (source_id) REFERENCES planning.attainment_source(source_id)`
- `CREATE UNIQUE INDEX attainment_period_pkey ON planning.attainment_period USING btree (source_id, target_period)`

### planning.attainment_source

DP-02-010 客户预测与兑现率 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|upstream|text|是||上游截面|
|unit|text|是||计量单位|
|cutoff|timestamp with time zone|是||截面截止时间|

- `PRIMARY KEY (source_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `FOREIGN KEY (upstream) REFERENCES planning.orders_source(source_id)`
- `CREATE UNIQUE INDEX attainment_source_pkey ON planning.attainment_source USING btree (source_id)`

### planning.audit

DP-09-005 业务审计 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|row_id|bigint|是|IDENTITY|行主键|
|day|date|否||业务日期|
|cutoff|text|否||截面截止时间|
|upstream|text|否||上游截面|

- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `UNIQUE (source_id)`
- `CREATE UNIQUE INDEX audit_pkey ON planning.audit USING btree (row_id)`
- `CREATE UNIQUE INDEX audit_source_id_key ON planning.audit USING btree (source_id)`

### planning.audit_actions

DP-09-005 业务审计 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|status|text|否||执行状态|
|diff_ref|text|否||diff ref|
|operator|text|否||operator|
|revision|text|否||revision|
|object_id|text|否||object id|
|principal|text|否||principal|
|request_no|text|否||request no|
|source_ref|text|否||来源引用|
|after_value|text|否||after value|
|occurred_at|text|否||occurred at|
|audit_action|text|否||audit action|
|before_value|text|否||before value|
|change_reason|text|否||change reason|

- `FOREIGN KEY (parent_id) REFERENCES planning.audit(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX audit_actions_parent_id_position_key ON planning.audit_actions USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX audit_actions_pkey ON planning.audit_actions USING btree (row_id)`

### planning.audit_line

DP-09-005 业务审计 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|object_id|text|否||object id|
|revision|text|否||revision|
|request_no|text|否||request no|
|before_value|text|否||before value|
|after_value|text|否||after value|
|request_ref|text|否||request ref|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE UNIQUE INDEX audit_line_pkey ON planning.audit_line USING btree (version_id, "position")`

### planning.boxload_line

DP-15-001 Box Forecast整机装载 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|subgeo|text|否||SUBGEO|
|object_code|text|否||CTO或MTM对象编码|
|forecast_period|text|否||预测期间|
|cto_qty|text|否||CTO总量|
|mtm_qty|text|否||下属MTM构成量|
|product_level|text|否||声明计量层|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE UNIQUE INDEX boxload_line_pkey ON planning.boxload_line USING btree (version_id, "position")`
- `CREATE INDEX boxload_scope ON planning.boxload_line USING btree (version_id, subgeo, forecast_period, object_code)`

### planning.boxload_source

DP-15-001 Box Forecast整机装载 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|upstream|text|是||上游截面|
|unit|text|是||计量单位|
|cutoff|timestamp with time zone|是||截面截止时间|
|load_id|text|是||装载号|
|subgeo|text|是||SUBGEO|
|forecast_period|text|是||预测期间|
|product_level|text|是||声明计量层|
|load_mode|text|是||装载模式|
|included_mtm_qty|numeric(24,8)|是||included mtm qty|
|included_ref|text|是||已含配置引用|

- `CHECK ((included_mtm_qty >= (0)::numeric))`
- `UNIQUE (load_id, subgeo, forecast_period)`
- `CHECK ((load_mode = ANY (ARRAY['FULL'::text, 'INCREMENTAL'::text])))`
- `PRIMARY KEY (source_id)`
- `CHECK ((product_level = ANY (ARRAY['CTO'::text, 'MTM'::text, 'UNDECLARED'::text])))`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX boxload_source_load_id_subgeo_forecast_period_key ON planning.boxload_source USING btree (load_id, subgeo, forecast_period)`
- `CREATE UNIQUE INDEX boxload_source_pkey ON planning.boxload_source USING btree (source_id)`

### planning.calendar

DP-01-012 日历 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|row_id|bigint|是|IDENTITY|行主键|
|bu|text|否||业务单元|
|weeks|integer|否||weeks|
|upstream|text|否||上游截面|
|first_week|date|否||first week|

- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `UNIQUE (source_id)`
- `CREATE UNIQUE INDEX calendar_pkey ON planning.calendar USING btree (row_id)`
- `CREATE UNIQUE INDEX calendar_source_id_key ON planning.calendar USING btree (source_id)`

### planning.calendar_line

DP-01-012 日历 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|bu|text|否||业务单元|
|mfg_week|text|否||mfg week|
|fiscal_month|text|否||fiscal month|
|days_a|text|否||days a|
|days_b|text|否||days b|
|week_qty|text|否||week qty|
|location|text|否||location|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE UNIQUE INDEX calendar_line_pkey ON planning.calendar_line USING btree (version_id, "position")`

### planning.calendar_locations

DP-01-012 日历 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|code|text|是||业务键|
|row_id|bigint|是|IDENTITY|行主键|
|zone|text|否||zone|

- `UNIQUE (parent_id, code)`
- `FOREIGN KEY (parent_id) REFERENCES planning.calendar(row_id)`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX calendar_locations_parent_id_code_key ON planning.calendar_locations USING btree (parent_id, code)`
- `CREATE UNIQUE INDEX calendar_locations_pkey ON planning.calendar_locations USING btree (row_id)`

### planning.calendar_locations_extra

DP-01-012 日历 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|value|date|否||条目值|

- `FOREIGN KEY (parent_id) REFERENCES planning.calendar_locations(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX calendar_locations_extra_parent_id_position_key ON planning.calendar_locations_extra USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX calendar_locations_extra_pkey ON planning.calendar_locations_extra USING btree (row_id)`

### planning.calendar_locations_off

DP-01-012 日历 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|value|date|否||条目值|

- `FOREIGN KEY (parent_id) REFERENCES planning.calendar_locations(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX calendar_locations_off_parent_id_position_key ON planning.calendar_locations_off USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX calendar_locations_off_pkey ON planning.calendar_locations_off USING btree (row_id)`

### planning.calendar_periods

DP-01-012 日历 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|start|date|否||开始日期|
|end|date|否||结束日期|
|month|text|否||month|
|quarter|text|否||quarter|
|open|boolean|否||open|

- `FOREIGN KEY (parent_id) REFERENCES planning.calendar(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX calendar_periods_parent_id_position_key ON planning.calendar_periods USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX calendar_periods_pkey ON planning.calendar_periods USING btree (row_id)`

### planning.channel

DP-01-003 渠道 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|row_id|bigint|是|IDENTITY|行主键|
|upstream|text|否||上游截面|

- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `UNIQUE (source_id)`
- `CREATE UNIQUE INDEX channel_pkey ON planning.channel USING btree (row_id)`
- `CREATE UNIQUE INDEX channel_source_id_key ON planning.channel USING btree (source_id)`

### planning.channel_leaves

DP-01-003 渠道 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|code|text|是||业务键|
|row_id|bigint|是|IDENTITY|行主键|
|label|text|否||label|
|channel|text|否||渠道编码|
|transaction_type|text|否||transaction type|

- `UNIQUE (parent_id, code)`
- `FOREIGN KEY (parent_id) REFERENCES planning.channel(row_id)`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX channel_leaves_parent_id_code_key ON planning.channel_leaves USING btree (parent_id, code)`
- `CREATE UNIQUE INDEX channel_leaves_pkey ON planning.channel_leaves USING btree (row_id)`

### planning.channel_line

DP-01-003 渠道 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|transaction_line|text|否||transaction line|
|channel_key|text|否||channel key|
|day_key|text|否||day key|
|store_id|text|否||store id|
|transaction_type|text|否||transaction type|
|channel_id|text|否||channel id|
|ticket_id|text|否||ticket id|
|original_line|text|否||original line|
|original_version|text|否||original version|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE UNIQUE INDEX channel_line_pkey ON planning.channel_line USING btree (version_id, "position")`

### planning.channel_stores

DP-01-003 渠道 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|code|text|是||业务键|
|row_id|bigint|是|IDENTITY|行主键|

- `UNIQUE (parent_id, code)`
- `FOREIGN KEY (parent_id) REFERENCES planning.channel(row_id)`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX channel_stores_parent_id_code_key ON planning.channel_stores USING btree (parent_id, code)`
- `CREATE UNIQUE INDEX channel_stores_pkey ON planning.channel_stores USING btree (row_id)`

### planning.channel_stores_entries

DP-01-003 渠道 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|valid_from|date|否||生效日|
|valid_until|date|否||valid until|
|leaf|text|否||leaf|

- `FOREIGN KEY (parent_id) REFERENCES planning.channel_stores(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX channel_stores_entries_parent_id_position_key ON planning.channel_stores_entries USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX channel_stores_entries_pkey ON planning.channel_stores_entries USING btree (row_id)`

### planning.channel_transaction_types

DP-01-003 渠道 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|value|text|否||条目值|

- `FOREIGN KEY (parent_id) REFERENCES planning.channel(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX channel_transaction_types_parent_id_position_key ON planning.channel_transaction_types USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX channel_transaction_types_pkey ON planning.channel_transaction_types USING btree (row_id)`

### planning.cleaning_line

DP-02-008 历史清洗与缺货标识 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|sku_code|text|否||SKU 编码|
|site_code|text|否||地点编码|
|history_day|text|否||历史日|
|raw_qty|text|否||原始关账量|
|stockout_flag|text|否||缺货标志|
|median_qty|text|否||送入核对的同类日中位数|
|change_seq|text|否||来源变更序号|
|event_type|text|否||快照、修订、发运或冲销|
|reversal_ref|text|否||被冲销来源行|
|updated_at|text|否||来源更新时间|
|received_at|text|否||来源接收时间|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE INDEX cleaning_business_key ON planning.cleaning_line USING btree (version_id, sku_code, site_code, history_day)`
- `CREATE UNIQUE INDEX cleaning_line_pkey ON planning.cleaning_line USING btree (version_id, "position")`

### planning.cleaning_observation

DP-02-008 历史清洗与缺货标识 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|sku_code|text|是||SKU 编码|
|site_code|text|是||地点编码|
|history_day|date|是||历史日|
|actual_ref|text|是||关账实绩引用|
|raw_qty|numeric(24,8)|是||原始关账量|
|channel|text|是||渠道编码|
|phase_code|text|是||生命周期阶段|
|evidence_ref|text|否||缺货证据引用|
|abnormal|boolean|是||异常日标识|
|received_at|timestamp with time zone|是||来源接收时间|

- `CHECK (((evidence_ref IS NULL) OR (length(TRIM(BOTH FROM evidence_ref)) > 0)))`
- `PRIMARY KEY (source_id, sku_code, site_code, history_day)`
- `CHECK ((raw_qty >= (0)::numeric))`
- `UNIQUE (source_id, actual_ref)`
- `FOREIGN KEY (source_id) REFERENCES planning.cleaning_source(source_id)`
- `CREATE UNIQUE INDEX cleaning_observation_pkey ON planning.cleaning_observation USING btree (source_id, sku_code, site_code, history_day)`
- `CREATE UNIQUE INDEX cleaning_observation_source_id_actual_ref_key ON planning.cleaning_observation USING btree (source_id, actual_ref)`

### planning.cleaning_source

DP-02-008 历史清洗与缺货标识 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|upstream|text|是||上游截面|
|unit|text|是||计量单位|
|cutoff|timestamp with time zone|是||截面截止时间|

- `PRIMARY KEY (source_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `FOREIGN KEY (upstream) REFERENCES planning.linkage_source(source_id)`
- `CREATE UNIQUE INDEX cleaning_source_pkey ON planning.cleaning_source USING btree (source_id)`

### planning.comparison

DP-09-001 比较 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|row_id|bigint|是|IDENTITY|行主键|
|day|date|否||业务日期|
|scope|text|否||scope|
|upstream|text|否||上游截面|
|cutoff|text|否||截面截止时间|
|parent_version|text|否||parent version|

- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `UNIQUE (source_id)`
- `CREATE UNIQUE INDEX comparison_pkey ON planning.comparison USING btree (row_id)`
- `CREATE UNIQUE INDEX comparison_source_id_key ON planning.comparison USING btree (source_id)`

### planning.comparison_facts

DP-09-001 比较 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|leaf|text|否||leaf|
|quantity|numeric|否||数量或数量可见权限|
|at|text|否||at|
|ref|text|否||ref|

- `FOREIGN KEY (parent_id) REFERENCES planning.comparison(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX comparison_facts_parent_id_position_key ON planning.comparison_facts USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX comparison_facts_pkey ON planning.comparison_facts USING btree (row_id)`

### planning.comparison_leaves

DP-09-001 比较 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|value|text|否||条目值|

- `FOREIGN KEY (parent_id) REFERENCES planning.comparison(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX comparison_leaves_parent_id_position_key ON planning.comparison_leaves USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX comparison_leaves_pkey ON planning.comparison_leaves USING btree (row_id)`

### planning.comparison_line

DP-09-001 比较 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|parent_version|text|否||parent version|
|range_id|text|否||range id|
|leaf_key|text|否||leaf key|
|base_qty|text|否||base qty|
|derived_qty|text|否||derived qty|
|relation|text|否||relation|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE UNIQUE INDEX comparison_line_pkey ON planning.comparison_line USING btree (version_id, "position")`

### planning.comparison_parameters

DP-09-001 比较 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|row_id|bigint|是|IDENTITY|行主键|
|unit|text|否||计量单位|
|bucket|text|否||bucket|
|currency|text|否||currency|

- `FOREIGN KEY (parent_id) REFERENCES planning.comparison(row_id)`
- `UNIQUE (parent_id)`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX comparison_parameters_parent_id_key ON planning.comparison_parameters USING btree (parent_id)`
- `CREATE UNIQUE INDEX comparison_parameters_pkey ON planning.comparison_parameters USING btree (row_id)`

### planning.customer

DP-01-004 客户 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|row_id|bigint|是|IDENTITY|行主键|
|upstream|text|否||上游截面|
|unit|text|否||计量单位|
|channel|text|否||渠道编码|

- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `UNIQUE (source_id)`
- `CREATE UNIQUE INDEX customer_pkey ON planning.customer USING btree (row_id)`
- `CREATE UNIQUE INDEX customer_source_id_key ON planning.customer USING btree (source_id)`

### planning.customer_children

DP-01-004 客户 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|code|text|是||业务键|
|row_id|bigint|是|IDENTITY|行主键|

- `UNIQUE (parent_id, code)`
- `FOREIGN KEY (parent_id) REFERENCES planning.customer(row_id)`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX customer_children_parent_id_code_key ON planning.customer_children USING btree (parent_id, code)`
- `CREATE UNIQUE INDEX customer_children_pkey ON planning.customer_children USING btree (row_id)`

### planning.customer_children_entries

DP-01-004 客户 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|value|text|否||条目值|

- `FOREIGN KEY (parent_id) REFERENCES planning.customer_children(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX customer_children_entries_parent_id_position_key ON planning.customer_children_entries USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX customer_children_entries_pkey ON planning.customer_children_entries USING btree (row_id)`

### planning.customer_line

DP-01-004 客户 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|sold_to_id|text|否||sold to id|
|group_key|text|否||group key|
|period|text|否||period|
|group_id|text|否||group id|
|child_a|text|否||child a|
|child_b|text|否||child b|
|group_target|text|否||group target|
|unit|text|否||计量单位|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE UNIQUE INDEX customer_line_pkey ON planning.customer_line USING btree (version_id, "position")`

### planning.customer_sold_to

DP-01-004 客户 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|code|text|是||业务键|
|row_id|bigint|是|IDENTITY|行主键|

- `UNIQUE (parent_id, code)`
- `FOREIGN KEY (parent_id) REFERENCES planning.customer(row_id)`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX customer_sold_to_parent_id_code_key ON planning.customer_sold_to USING btree (parent_id, code)`
- `CREATE UNIQUE INDEX customer_sold_to_pkey ON planning.customer_sold_to USING btree (row_id)`

### planning.customer_sold_to_entries

DP-01-004 客户 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|valid_from|date|否||生效日|
|valid_until|date|否||valid until|
|customer_group|text|否||customer group|

- `FOREIGN KEY (parent_id) REFERENCES planning.customer_sold_to(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX customer_sold_to_entries_parent_id_position_key ON planning.customer_sold_to_entries USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX customer_sold_to_entries_pkey ON planning.customer_sold_to_entries USING btree (row_id)`

### planning.cycle

DP-01-007 节奏 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|row_id|bigint|是|IDENTITY|行主键|
|location|text|否||location|
|upstream|text|否||上游截面|

- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `UNIQUE (source_id)`
- `CREATE UNIQUE INDEX cycle_pkey ON planning.cycle USING btree (row_id)`
- `CREATE UNIQUE INDEX cycle_source_id_key ON planning.cycle USING btree (source_id)`

### planning.cycle_line

DP-01-007 节奏 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|bu|text|否||业务单元|
|cycle_id|text|否||cycle id|
|stage|text|否||stage|
|cutoff|text|否||截面截止时间|
|lock|text|否||lock|
|review|text|否||review|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE UNIQUE INDEX cycle_line_pkey ON planning.cycle_line USING btree (version_id, "position")`

### planning.cycle_segments

DP-01-007 节奏 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|id|text|否||记录标识|
|start|date|否||开始日期|
|end|date|否||结束日期|

- `FOREIGN KEY (parent_id) REFERENCES planning.cycle(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX cycle_segments_parent_id_position_key ON planning.cycle_segments USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX cycle_segments_pkey ON planning.cycle_segments USING btree (row_id)`

### planning.demand

DP-01-005 计量 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|row_id|bigint|是|IDENTITY|行主键|
|upstream|text|否||上游截面|
|base_unit|text|否||base unit|

- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `UNIQUE (source_id)`
- `CREATE UNIQUE INDEX demand_pkey ON planning.demand USING btree (row_id)`
- `CREATE UNIQUE INDEX demand_source_id_key ON planning.demand USING btree (source_id)`

### planning.demand_conversions

DP-01-005 计量 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|code|text|是||业务键|
|row_id|bigint|是|IDENTITY|行主键|

- `UNIQUE (parent_id, code)`
- `FOREIGN KEY (parent_id) REFERENCES planning.demand(row_id)`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX demand_conversions_parent_id_code_key ON planning.demand_conversions USING btree (parent_id, code)`
- `CREATE UNIQUE INDEX demand_conversions_pkey ON planning.demand_conversions USING btree (row_id)`

### planning.demand_conversions_entries

DP-01-005 计量 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|valid_from|date|否||生效日|
|valid_until|date|否||valid until|
|factor|numeric|否||factor|

- `FOREIGN KEY (parent_id) REFERENCES planning.demand_conversions(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX demand_conversions_entries_parent_id_position_key ON planning.demand_conversions_entries USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX demand_conversions_entries_pkey ON planning.demand_conversions_entries USING btree (row_id)`

### planning.demand_line

DP-01-005 计量 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|origin|text|否||origin|
|demand_type|text|否||demand type|
|unit|text|否||计量单位|
|quantity|text|否||数量或数量可见权限|
|units_per_box|text|否||units per box|
|measure_kind|text|否||measure kind|
|included|boolean|否||included|
|parent_ref|text|否||派生父项|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE UNIQUE INDEX demand_line_pkey ON planning.demand_line USING btree (version_id, "position")`

### planning.demand_types

DP-01-005 计量 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|code|text|是||业务键|
|row_id|bigint|是|IDENTITY|行主键|
|value|text|否||条目值|

- `UNIQUE (parent_id, code)`
- `FOREIGN KEY (parent_id) REFERENCES planning.demand(row_id)`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX demand_types_parent_id_code_key ON planning.demand_types USING btree (parent_id, code)`
- `CREATE UNIQUE INDEX demand_types_pkey ON planning.demand_types USING btree (row_id)`

### planning.freeze

DP-01-008 冻结 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|row_id|bigint|是|IDENTITY|行主键|
|last|integer|否||last|
|unit|text|否||计量单位|
|batch|text|否||batch|
|upstream|text|否||上游截面|

- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `UNIQUE (source_id)`
- `CREATE UNIQUE INDEX freeze_pkey ON planning."freeze" USING btree (row_id)`
- `CREATE UNIQUE INDEX freeze_source_id_key ON planning."freeze" USING btree (source_id)`

### planning.freeze_first

DP-01-008 冻结 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|code|text|是||业务键|
|row_id|bigint|是|IDENTITY|行主键|
|value|integer|否||条目值|

- `UNIQUE (parent_id, code)`
- `FOREIGN KEY (parent_id) REFERENCES planning."freeze"(row_id)`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX freeze_first_parent_id_code_key ON planning.freeze_first USING btree (parent_id, code)`
- `CREATE UNIQUE INDEX freeze_first_pkey ON planning.freeze_first USING btree (row_id)`

### planning.freeze_line

DP-01-008 冻结 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|version_type|text|否||version type|
|bucket|text|否||bucket|
|role|text|否||角色|
|ordinal|text|否||ordinal|
|frozen|text|否||frozen|
|applicant|text|否||applicant|
|object_id|text|否||object id|
|quantity|text|否||数量或数量可见权限|
|expires_at|text|否||expires at|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE UNIQUE INDEX freeze_line_pkey ON planning.freeze_line USING btree (version_id, "position")`

### planning.freeze_roles

DP-01-008 冻结 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|code|text|是||业务键|
|row_id|bigint|是|IDENTITY|行主键|

- `UNIQUE (parent_id, code)`
- `FOREIGN KEY (parent_id) REFERENCES planning."freeze"(row_id)`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX freeze_roles_parent_id_code_key ON planning.freeze_roles USING btree (parent_id, code)`
- `CREATE UNIQUE INDEX freeze_roles_pkey ON planning.freeze_roles USING btree (row_id)`

### planning.freeze_roles_entries

DP-01-008 冻结 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|value|text|否||条目值|

- `FOREIGN KEY (parent_id) REFERENCES planning.freeze_roles(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX freeze_roles_entries_parent_id_position_key ON planning.freeze_roles_entries USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX freeze_roles_entries_pkey ON planning.freeze_roles_entries USING btree (row_id)`

### planning.handover

DP-01-009 岗位 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|row_id|bigint|是|IDENTITY|行主键|
|day|date|否||业务日期|
|from|date|否||from|
|until|date|否||until|
|upstream|text|否||上游截面|

- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `UNIQUE (source_id)`
- `CREATE UNIQUE INDEX handover_pkey ON planning.handover USING btree (row_id)`
- `CREATE UNIQUE INDEX handover_source_id_key ON planning.handover USING btree (source_id)`

### planning.handover_line

DP-01-009 岗位 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|person|text|否||person|
|post|text|否||post|
|data_scope|text|否||data scope|
|outgoing|text|否||outgoing|
|successor|text|否||successor|
|handover_at|text|否||handover at|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE UNIQUE INDEX handover_line_pkey ON planning.handover_line USING btree (version_id, "position")`

### planning.handover_posts

DP-01-009 岗位 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|code|text|是||业务键|
|row_id|bigint|是|IDENTITY|行主键|
|owner|text|否||责任人|
|backup|text|否||backup|
|signed_by|text|否||signed by|
|customer|text|否||customer|
|submitter|text|否||submitter|
|due|text|否||due|

- `UNIQUE (parent_id, code)`
- `FOREIGN KEY (parent_id) REFERENCES planning.handover(row_id)`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX handover_posts_parent_id_code_key ON planning.handover_posts USING btree (parent_id, code)`
- `CREATE UNIQUE INDEX handover_posts_pkey ON planning.handover_posts USING btree (row_id)`

### planning.handover_posts_eligible

DP-01-009 岗位 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|value|text|否||条目值|

- `FOREIGN KEY (parent_id) REFERENCES planning.handover_posts(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX handover_posts_eligible_parent_id_position_key ON planning.handover_posts_eligible USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX handover_posts_eligible_pkey ON planning.handover_posts_eligible USING btree (row_id)`

### planning.import

DP-01-005 导入来源 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|row_id|bigint|是|IDENTITY|行主键|
|producer|text|否||producer|
|snapshot|text|否||snapshot|

- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `UNIQUE (source_id)`
- `CREATE UNIQUE INDEX import_pkey ON planning.import USING btree (row_id)`
- `CREATE UNIQUE INDEX import_source_id_key ON planning.import USING btree (source_id)`

### planning.import_sources

DP-01-005 导入来源 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|value|text|否||条目值|

- `FOREIGN KEY (parent_id) REFERENCES planning.import(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX import_sources_parent_id_position_key ON planning.import_sources USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX import_sources_pkey ON planning.import_sources USING btree (row_id)`

### planning.import_totals

DP-01-005 导入来源 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|code|text|是||业务键|
|row_id|bigint|是|IDENTITY|行主键|
|origin|text|否||origin|
|day|date|否||业务日期|
|unit|text|否||计量单位|
|quantity|numeric|否||数量或数量可见权限|

- `UNIQUE (parent_id, code)`
- `FOREIGN KEY (parent_id) REFERENCES planning.import(row_id)`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX import_totals_parent_id_code_key ON planning.import_totals USING btree (parent_id, code)`
- `CREATE UNIQUE INDEX import_totals_pkey ON planning.import_totals USING btree (row_id)`

### planning.independent_line

DP-02-004 独立需求导入 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|source_line|text|否||业务来源行|
|product_code|text|否||产品编码|
|customer_code|text|否||客户编码|
|demand_week|text|否||需求周|
|old_qty|text|否||原版量|
|new_qty|text|否||新版量|
|derived|text|否||派生标志|
|parent_ref|text|否||派生父项|
|change_seq|text|否||来源变更序号|
|event_type|text|否||快照、修订、发运或冲销|
|reversal_ref|text|否||被冲销来源行|
|updated_at|text|否||来源更新时间|
|received_at|text|否||来源接收时间|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE INDEX independent_business_key ON planning.independent_line USING btree (version_id, source_line, product_code, customer_code, demand_week)`
- `CREATE UNIQUE INDEX independent_line_pkey ON planning.independent_line USING btree (version_id, "position")`

### planning.independent_source

DP-02-004 独立需求导入 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|upstream|text|是||上游截面|
|unit|text|是||计量单位|
|cutoff|timestamp with time zone|是||截面截止时间|

- `PRIMARY KEY (source_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `FOREIGN KEY (upstream) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX independent_source_pkey ON planning.independent_source USING btree (source_id)`

### planning.largebid_conversion

DP-03-002 大单转预测及转单追踪 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|conversion_ref|text|是||转换引用|
|bid_id|text|是||标段|
|project_id|text|是||项目编号|
|conversion_line|text|是||转单行|
|order_ref|text|是||已转订单引用|
|share_qty|numeric(24,8)|是||分配量|
|state|text|是||流程状态|
|owner_ref|text|否||项目负责人确认引用|
|consumption_ref|text|否||已发布预测的订单消耗引用|
|received_at|timestamp with time zone|是||来源接收时间|

- `CHECK (((state = ANY (ARRAY['RESTORE'::text, 'WITHHOLD'::text])) = (NULLIF(TRIM(BOTH FROM owner_ref), ''::text) IS NOT NULL)))`
- `PRIMARY KEY (source_id, conversion_ref)`
- `CHECK ((share_qty > (0)::numeric))`
- `FOREIGN KEY (source_id, bid_id, project_id, conversion_line) REFERENCES planning.largebid_project(source_id, bid_id, project_id, conversion_line)`
- `UNIQUE (source_id, consumption_ref)`
- `FOREIGN KEY (source_id, order_ref) REFERENCES planning.largebid_order(source_id, order_ref)`
- `CHECK ((state = ANY (ARRAY['ACTIVE'::text, 'PENDING'::text, 'RESTORE'::text, 'WITHHOLD'::text])))`
- `CREATE UNIQUE INDEX largebid_conversion_pkey ON planning.largebid_conversion USING btree (source_id, conversion_ref)`
- `CREATE UNIQUE INDEX largebid_conversion_source_id_consumption_ref_key ON planning.largebid_conversion USING btree (source_id, consumption_ref)`

### planning.largebid_line

DP-03-002 大单转预测及转单追踪 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|bid_id|text|否||标段|
|project_id|text|否||项目编号|
|conversion_line|text|否||转单行|
|forecast_qty|text|否||项目预测|
|converted_qty|text|否||已转订单量|
|cancel_qty|text|否||取消项目量|
|change_seq|text|否||来源变更序号|
|event_type|text|否||快照、修订、发运或冲销|
|reversal_ref|text|否||被冲销来源行|
|updated_at|text|否||来源更新时间|
|received_at|text|否||来源接收时间|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE INDEX largebid_business_key ON planning.largebid_line USING btree (version_id, bid_id, project_id, conversion_line)`
- `CREATE UNIQUE INDEX largebid_line_pkey ON planning.largebid_line USING btree (version_id, "position")`

### planning.largebid_order

DP-03-002 大单转预测及转单追踪 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|order_ref|text|是||已转订单引用|
|order_qty|numeric(24,8)|是||订单量|

- `CHECK ((order_qty > (0)::numeric))`
- `PRIMARY KEY (source_id, order_ref)`
- `FOREIGN KEY (source_id) REFERENCES planning.largebid_source(source_id)`
- `CREATE UNIQUE INDEX largebid_order_pkey ON planning.largebid_order USING btree (source_id, order_ref)`

### planning.largebid_project

DP-03-002 大单转预测及转单追踪 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|bid_id|text|是||标段|
|project_id|text|是||项目编号|
|conversion_line|text|是||转单行|
|opportunity_id|text|是||商机编码|
|delivery_batch|text|是||交付批次|
|forecast_qty|numeric(24,8)|是||项目预测|
|cancel_qty|numeric(24,8)|是||取消项目量|
|win_rate|numeric(9,8)|是||校准赢率|
|received_at|timestamp with time zone|是||来源接收时间|

- `CHECK (((cancel_qty >= (0)::numeric) AND (cancel_qty <= forecast_qty)))`
- `CHECK ((forecast_qty >= (0)::numeric))`
- `PRIMARY KEY (source_id, bid_id, project_id, conversion_line)`
- `FOREIGN KEY (source_id) REFERENCES planning.largebid_source(source_id)`
- `UNIQUE (source_id, project_id, delivery_batch)`
- `CHECK (((win_rate >= (0)::numeric) AND (win_rate <= (1)::numeric)))`
- `CREATE UNIQUE INDEX largebid_project_pkey ON planning.largebid_project USING btree (source_id, bid_id, project_id, conversion_line)`
- `CREATE UNIQUE INDEX largebid_project_source_id_project_id_delivery_batch_key ON planning.largebid_project USING btree (source_id, project_id, delivery_batch)`

### planning.largebid_source

DP-03-002 大单转预测及转单追踪 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|upstream|text|是||上游截面|
|unit|text|是||计量单位|
|cutoff|timestamp with time zone|是||截面截止时间|

- `PRIMARY KEY (source_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX largebid_source_pkey ON planning.largebid_source USING btree (source_id)`

### planning.largebidload_factory

DP-15-002 Large-Bid指定厂装载 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|bid_id|text|是||标段|
|project_id|text|是||项目编号|
|conversion_line|text|是||转单行|
|plant_code|text|是||plant code|
|plant_name|text|是||指定厂名称|
|valid_from|date|是||生效日|
|valid_to|date|是||失效日（不含）|
|eligible|boolean|是||具备制造资格|

- `CHECK ((valid_to > valid_from))`
- `PRIMARY KEY (source_id, bid_id, project_id, conversion_line, plant_code)`
- `FOREIGN KEY (source_id) REFERENCES planning.largebidload_source(source_id)`
- `CREATE UNIQUE INDEX largebidload_factory_pkey ON planning.largebidload_factory USING btree (source_id, bid_id, project_id, conversion_line, plant_code)`

### planning.largebidload_line

DP-15-002 Large-Bid指定厂装载 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|project_id|text|否||项目编号|
|plant_code|text|否||plant code|
|delivery_batch|text|否||交付批次|
|largebid_total|text|否||大单总量|
|plant_name|text|否||指定厂名称|
|included_consensus|text|否||已含共识|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE INDEX largebidload_business_key ON planning.largebidload_line USING btree (version_id, project_id, plant_code, delivery_batch)`
- `CREATE UNIQUE INDEX largebidload_line_pkey ON planning.largebidload_line USING btree (version_id, "position")`

### planning.largebidload_source

DP-15-002 Large-Bid指定厂装载 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|upstream_source|text|是||大单来源截面|
|unit|text|是||计量单位|
|cutoff|timestamp with time zone|是||截面截止时间|
|load_id|text|是||装载号|
|load_mode|text|是||装载模式|

- `UNIQUE (load_id)`
- `CHECK ((load_mode = ANY (ARRAY['FULL'::text, 'INCREMENTAL'::text])))`
- `PRIMARY KEY (source_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `FOREIGN KEY (upstream_source) REFERENCES planning.largebid_source(source_id)`
- `CREATE UNIQUE INDEX largebidload_source_load_id_key ON planning.largebidload_source USING btree (load_id)`
- `CREATE UNIQUE INDEX largebidload_source_pkey ON planning.largebidload_source USING btree (source_id)`

### planning.ledger_line

DP-02-009 多信号账本 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|channel_code|text|否||渠道编码|
|sku_code|text|否||SKU 编码|
|feed_code|text|否||信号来源编码|
|signal_day|text|否||信号日期|
|shipped_qty|text|否||发运量原值|
|sold_qty|text|否||售出量|
|activated_qty|text|否||激活量|
|ordered_qty|text|否||订购量原值|
|inventory_qty|text|否||库存量|
|inventory_at|text|否||库存有效时点|
|source_line|text|否||业务来源行|
|change_seq|text|否||来源变更序号|
|event_type|text|否||快照、修订、发运或冲销|
|reversal_ref|text|否||被冲销来源行|
|updated_at|text|否||来源更新时间|
|received_at|text|否||来源接收时间|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE INDEX ledger_business_key ON planning.ledger_line USING btree (version_id, channel_code, sku_code, feed_code, signal_day, source_line)`
- `CREATE UNIQUE INDEX ledger_line_pkey ON planning.ledger_line USING btree (version_id, "position")`

### planning.ledger_source

DP-02-009 多信号账本 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|upstream|text|是||上游截面|
|unit|text|是||计量单位|
|cutoff|timestamp with time zone|是||截面截止时间|

- `PRIMARY KEY (source_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `FOREIGN KEY (upstream) REFERENCES planning.linkage_source(source_id)`
- `CREATE UNIQUE INDEX ledger_source_pkey ON planning.ledger_source USING btree (source_id)`

### planning.lifecycle_line

DP-02-006 生命周期接入 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|product_code|text|否||产品编码|
|region_code|text|否||区域编码|
|lifecycle_node|text|否||区域波次节点|
|launch_date|text|否||上市日|
|end_date|text|否||退市截止日（含）|
|evaluation_date|text|否||阶段判定日|
|approval_status|text|否||节点批准状态|
|replacement_product|text|否||替代产品编码|
|change_seq|text|否||来源变更序号|
|event_type|text|否||快照、修订、发运或冲销|
|reversal_ref|text|否||被冲销来源行|
|updated_at|text|否||来源更新时间|
|received_at|text|否||来源接收时间|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE INDEX lifecycle_business_key ON planning.lifecycle_line USING btree (version_id, product_code, region_code, lifecycle_node)`
- `CREATE UNIQUE INDEX lifecycle_line_pkey ON planning.lifecycle_line USING btree (version_id, "position")`

### planning.lifecycle_source

DP-02-006 生命周期接入 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|cutoff|timestamp with time zone|是||截面截止时间|

- `PRIMARY KEY (source_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX lifecycle_source_pkey ON planning.lifecycle_source USING btree (source_id)`

### planning.linkage_bridge

DP-02-007 订单、出货与 POS 关联 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|business_date|date|是||业务日期原值|
|order_line|text|是||订单行编码|
|shipment_line|text|是||发运行编码|
|pos_ref|text|是||零售流水编码|
|link_share|numeric(9,8)|是||授权关联份额|

- `CHECK (((link_share >= (0)::numeric) AND (link_share <= (1)::numeric)))`
- `PRIMARY KEY (source_id, business_date, order_line, shipment_line, pos_ref)`
- `FOREIGN KEY (source_id) REFERENCES planning.linkage_source(source_id)`
- `CREATE UNIQUE INDEX linkage_bridge_pkey ON planning.linkage_bridge USING btree (source_id, business_date, order_line, shipment_line, pos_ref)`

### planning.linkage_line

DP-02-007 订单、出货与 POS 关联 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|order_line|text|否||订单行编码|
|shipment_line|text|否||发运行编码|
|pos_ref|text|否||零售流水编码|
|ordered_qty|text|否||订购量原值|
|shipped_qty|text|否||发运量原值|
|pos_qty|text|否||终端售出量原值|
|change_seq|text|否||来源变更序号|
|event_type|text|否||快照、修订、发运或冲销|
|reversal_ref|text|否||被冲销来源行|
|updated_at|text|否||来源更新时间|
|received_at|text|否||来源接收时间|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE INDEX linkage_business_key ON planning.linkage_line USING btree (version_id, order_line, shipment_line, pos_ref)`
- `CREATE UNIQUE INDEX linkage_line_pkey ON planning.linkage_line USING btree (version_id, "position")`

### planning.linkage_source

DP-02-007 订单、出货与 POS 关联 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|upstream|text|是||上游截面|
|unit|text|是||计量单位|
|cutoff|timestamp with time zone|是||截面截止时间|

- `PRIMARY KEY (source_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `FOREIGN KEY (upstream) REFERENCES planning.orders_source(source_id)`
- `CREATE UNIQUE INDEX linkage_source_pkey ON planning.linkage_source USING btree (source_id)`

### planning.market

DP-01-002 区域与可售 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|row_id|bigint|是|IDENTITY|行主键|
|country|text|否||country|
|zone|text|否||zone|
|first|date|否||first|
|last|date|否||last|

- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `UNIQUE (source_id)`
- `CREATE UNIQUE INDEX market_pkey ON planning.market USING btree (row_id)`
- `CREATE UNIQUE INDEX market_source_id_key ON planning.market USING btree (source_id)`

### planning.market_channels

DP-01-002 区域与可售 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|value|text|否||条目值|

- `FOREIGN KEY (parent_id) REFERENCES planning.market(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX market_channels_parent_id_position_key ON planning.market_channels USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX market_channels_pkey ON planning.market_channels USING btree (row_id)`

### planning.market_line

DP-01-002 区域与可售 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|country_code|text|否||country code|
|region_code|text|否||区域编码|
|sku_code|text|否||SKU 编码|
|day_key|text|否||day key|
|sales_region|text|否||sales region|
|launch_date|text|否||上市日|
|demand_date|text|否||demand date|
|channel|text|否||渠道编码|
|dc|text|否||dc|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE UNIQUE INDEX market_line_pkey ON planning.market_line USING btree (version_id, "position")`

### planning.market_permits

DP-01-002 区域与可售 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|sku|text|否||产品编码|
|channel|text|否||渠道编码|
|start|date|否||开始日期|
|end|date|否||结束日期|
|allow|boolean|否||allow|

- `FOREIGN KEY (parent_id) REFERENCES planning.market(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX market_permits_parent_id_position_key ON planning.market_permits USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX market_permits_pkey ON planning.market_permits USING btree (row_id)`

### planning.market_warehouses

DP-01-002 区域与可售 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|value|text|否||条目值|

- `FOREIGN KEY (parent_id) REFERENCES planning.market(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX market_warehouses_parent_id_position_key ON planning.market_warehouses USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX market_warehouses_pkey ON planning.market_warehouses USING btree (row_id)`

### planning.opportunity_line

DP-03-001 CRM商机加权与交付分期 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|opportunity_id|text|否||商机编码|
|product_code|text|否||产品编码|
|delivery_week|text|否||首交付周|
|remaining_qty|text|否||未转余额|
|win_rate|text|否||校准赢率|
|week_count|text|否||交付周数|
|change_seq|text|否||来源变更序号|
|event_type|text|否||快照、修订、发运或冲销|
|reversal_ref|text|否||被冲销来源行|
|updated_at|text|否||来源更新时间|
|received_at|text|否||来源接收时间|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE INDEX opportunity_business_key ON planning.opportunity_line USING btree (version_id, opportunity_id, product_code, delivery_week)`
- `CREATE UNIQUE INDEX opportunity_line_pkey ON planning.opportunity_line USING btree (version_id, "position")`

### planning.opportunity_project

DP-03-001 CRM商机加权与交付分期 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|opportunity_id|text|是||商机编码|
|product_code|text|是||产品编码|
|project_ref|text|是||原始项目引用|
|stage_code|text|是||商机阶段|
|total_qty|numeric(24,8)|是||原始商机量|
|converted_qty|numeric(24,8)|是||已转订单量|
|order_ref|text|否||已转订单引用|
|large_order_ref|text|否||指定大单引用|
|win_rate|numeric(9,8)|是||校准赢率|
|close_date|date|是||预计成交日|
|offset_days|integer|是||交付偏移天数|
|week_count|integer|是||交付周数|
|approved_shares|numeric(9,8)[]|是||各周批准分期比例，空数组代表等分|
|received_at|timestamp with time zone|是||来源接收时间|

- `CHECK (((converted_qty >= (0)::numeric) AND (converted_qty <= total_qty)))`
- `CHECK (((converted_qty = (0)::numeric) OR (order_ref IS NOT NULL)))`
- `CHECK (((cardinality(approved_shares) = 0) OR (cardinality(approved_shares) = week_count)))`
- `CHECK (((offset_days >= 0) AND (offset_days <= 3650)))`
- `PRIMARY KEY (source_id, opportunity_id, product_code)`
- `FOREIGN KEY (source_id) REFERENCES planning.opportunity_source(source_id)`
- `CHECK ((total_qty >= (0)::numeric))`
- `CHECK (((week_count >= 1) AND (week_count <= 52)))`
- `CHECK (((win_rate >= (0)::numeric) AND (win_rate <= (1)::numeric)))`
- `CREATE UNIQUE INDEX opportunity_project_pkey ON planning.opportunity_project USING btree (source_id, opportunity_id, product_code)`

### planning.opportunity_source

DP-03-001 CRM商机加权与交付分期 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|upstream|text|是||上游截面|
|unit|text|是||计量单位|
|cutoff|timestamp with time zone|是||截面截止时间|

- `PRIMARY KEY (source_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX opportunity_source_pkey ON planning.opportunity_source USING btree (source_id)`

### planning.orders_line

DP-02-001 订单与出货接入 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|order_no|text|否||订单号|
|line_no|text|否||订单行号|
|delivery_batch|text|否||交付批次|
|ordered_qty|text|否||订购量原值|
|shipped_qty|text|否||发运量原值|
|cancelled_qty|text|否||取消量原值|
|change_seq|text|否||来源变更序号|
|event_type|text|否||快照、修订、发运或冲销|
|shipment_id|text|否||唯一发运行|
|reversal_ref|text|否||被冲销来源行|
|updated_at|text|否||来源更新时间|
|received_at|text|否||来源接收时间|
|source_system|text|否||来源系统|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE INDEX orders_business_key ON planning.orders_line USING btree (version_id, order_no, line_no, delivery_batch)`
- `CREATE UNIQUE INDEX orders_line_pkey ON planning.orders_line USING btree (version_id, "position")`

### planning.orders_source

DP-02-001 订单与出货接入 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|upstream|text|是||上游截面|
|source_system|text|是||来源系统|
|unit|text|是||计量单位|
|cutoff|timestamp with time zone|是||截面截止时间|

- `PRIMARY KEY (source_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `FOREIGN KEY (upstream) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX orders_source_pkey ON planning.orders_source USING btree (source_id)`

### planning.parent_fact

跨功能版本与审批 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|leaf|text|是||leaf|
|quantity|numeric|否||数量或数量可见权限|
|ref|text|否||ref|
|at|text|否||at|

- `PRIMARY KEY (version_id, leaf)`
- `FOREIGN KEY (version_id) REFERENCES planning.version_parent(version_id) ON DELETE CASCADE`
- `CREATE UNIQUE INDEX parent_fact_pkey ON planning.parent_fact USING btree (version_id, leaf)`

### planning.quality

DP-10-005 主数据校验 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|row_id|bigint|是|IDENTITY|行主键|
|day|date|否||业务日期|
|owner|text|否||责任人|
|window|text|否||window|
|cutoff|text|否||截面截止时间|

- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `UNIQUE (source_id)`
- `CREATE UNIQUE INDEX quality_pkey ON planning.quality USING btree (row_id)`
- `CREATE UNIQUE INDEX quality_source_id_key ON planning.quality USING btree (source_id)`

### planning.quality_expected

DP-10-005 主数据校验 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|code|text|是||业务键|
|row_id|bigint|是|IDENTITY|行主键|

- `UNIQUE (parent_id, code)`
- `FOREIGN KEY (parent_id) REFERENCES planning.quality(row_id)`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX quality_expected_parent_id_code_key ON planning.quality_expected USING btree (parent_id, code)`
- `CREATE UNIQUE INDEX quality_expected_pkey ON planning.quality_expected USING btree (row_id)`

### planning.quality_expected_entries

DP-10-005 主数据校验 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|value|text|否||条目值|

- `FOREIGN KEY (parent_id) REFERENCES planning.quality_expected(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX quality_expected_entries_parent_id_position_key ON planning.quality_expected_entries USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX quality_expected_entries_pkey ON planning.quality_expected_entries USING btree (row_id)`

### planning.quality_line

DP-10-005 主数据校验 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|master_version|text|否||master version|
|object_id|text|否||object id|
|validity|text|否||validity|
|expected|text|否||expected|
|unique_valid|text|否||unique valid|
|missing|text|否||missing|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE UNIQUE INDEX quality_line_pkey ON planning.quality_line USING btree (version_id, "position")`

### planning.quality_paths

DP-10-005 主数据校验 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|key|text|否||key|
|path|text|否||path|
|start|date|否||开始日期|
|end|date|否||结束日期|
|at|text|否||at|

- `FOREIGN KEY (parent_id) REFERENCES planning.quality(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX quality_paths_parent_id_position_key ON planning.quality_paths USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX quality_paths_pkey ON planning.quality_paths USING btree (row_id)`

### planning.sourcing_line

DP-02-005 外部供源信号 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|source_code|text|否||来源编码|
|product_code|text|否||产品编码|
|candidate_plant|text|否||候选厂|
|supply_period|text|否||供源期间|
|plant|text|否||外部建议工厂|
|source_hint|text|否||外部供源建议比例原值|
|available_qty|text|否||外部可供量原值|
|change_seq|text|否||来源变更序号|
|event_type|text|否||快照、修订、发运或冲销|
|reversal_ref|text|否||被冲销来源行|
|updated_at|text|否||来源更新时间|
|received_at|text|否||来源接收时间|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE INDEX sourcing_business_key ON planning.sourcing_line USING btree (version_id, source_code, product_code, candidate_plant, supply_period)`
- `CREATE UNIQUE INDEX sourcing_line_pkey ON planning.sourcing_line USING btree (version_id, "position")`

### planning.sourcing_path

DP-02-005 外部供源信号 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|source_code|text|是||来源编码|
|product_code|text|是||产品编码|
|plant|text|是||外部建议工厂|
|valid_from|date|是||生效日|
|valid_to|date|是||失效日（不含）|

- `CHECK ((valid_from < valid_to))`
- `PRIMARY KEY (source_id, source_code, product_code, plant, valid_from)`
- `FOREIGN KEY (source_id) REFERENCES planning.sourcing_source(source_id)`
- `CREATE UNIQUE INDEX sourcing_path_pkey ON planning.sourcing_path USING btree (source_id, source_code, product_code, plant, valid_from)`

### planning.sourcing_source

DP-02-005 外部供源信号 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|unit|text|是||计量单位|
|cutoff|timestamp with time zone|是||截面截止时间|

- `PRIMARY KEY (source_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX sourcing_source_pkey ON planning.sourcing_source USING btree (source_id)`

### planning.submission

DP-01-011 提报 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|row_id|bigint|是|IDENTITY|行主键|
|upstream|text|否||上游截面|
|auditor|text|否||auditor|
|submitter|text|否||submitter|
|escalate_to|text|否||escalate to|

- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `UNIQUE (source_id)`
- `CREATE UNIQUE INDEX submission_pkey ON planning.submission USING btree (row_id)`
- `CREATE UNIQUE INDEX submission_source_id_key ON planning.submission USING btree (source_id)`

### planning.submission_auditors

DP-01-011 提报 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|value|text|否||条目值|

- `FOREIGN KEY (parent_id) REFERENCES planning.submission(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX submission_auditors_parent_id_position_key ON planning.submission_auditors USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX submission_auditors_pkey ON planning.submission_auditors USING btree (row_id)`

### planning.submission_line

DP-01-011 提报 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|cycle_id|text|否||cycle id|
|level_id|text|否||level id|
|responsibility|text|否||responsibility|
|plan_level|text|否||plan level|
|submit_level|text|否||submit level|
|child_count|text|否||child count|
|submitter|text|否||submitter|
|auditor|text|否||auditor|
|mode|text|否||mode|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE UNIQUE INDEX submission_line_pkey ON planning.submission_line USING btree (version_id, "position")`

### planning.submission_ranges

DP-01-011 提报 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|code|text|是||业务键|
|row_id|bigint|是|IDENTITY|行主键|
|customer|text|否||customer|
|machine|text|否||machine|

- `UNIQUE (parent_id, code)`
- `FOREIGN KEY (parent_id) REFERENCES planning.submission(row_id)`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX submission_ranges_parent_id_code_key ON planning.submission_ranges USING btree (parent_id, code)`
- `CREATE UNIQUE INDEX submission_ranges_pkey ON planning.submission_ranges USING btree (row_id)`

### planning.submission_ranges_configs

DP-01-011 提报 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|value|text|否||条目值|

- `FOREIGN KEY (parent_id) REFERENCES planning.submission_ranges(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX submission_ranges_configs_parent_id_position_key ON planning.submission_ranges_configs USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX submission_ranges_configs_pkey ON planning.submission_ranges_configs USING btree (row_id)`

### planning.submission_submitters

DP-01-011 提报 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|value|text|否||条目值|

- `FOREIGN KEY (parent_id) REFERENCES planning.submission(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX submission_submitters_parent_id_position_key ON planning.submission_submitters USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX submission_submitters_pkey ON planning.submission_submitters USING btree (row_id)`

### planning.template

DP-01-013 模板 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|row_id|bigint|是|IDENTITY|行主键|
|bu|text|否||业务单元|
|upstream|text|否||上游截面|

- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `UNIQUE (source_id)`
- `CREATE UNIQUE INDEX template_pkey ON planning.template USING btree (row_id)`
- `CREATE UNIQUE INDEX template_source_id_key ON planning.template USING btree (source_id)`

### planning.template_items

DP-01-013 模板 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|value|text|否||条目值|

- `FOREIGN KEY (parent_id) REFERENCES planning.template(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX template_items_parent_id_position_key ON planning.template_items USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX template_items_pkey ON planning.template_items USING btree (row_id)`

### planning.template_line

DP-01-013 模板 · 候选输入明细

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|source_ref|text|否||来源引用|
|business_date|text|否||业务日期原值|
|bu|text|否||业务单元|
|template_id|text|否||template id|
|rule_item|text|否||rule item|
|default_window|text|否||default window|
|bu_window|text|否||bu window|
|category_window|text|否||category window|
|valid_from|text|否||生效日|
|valid_to|text|否||失效日（不含）|

- `PRIMARY KEY (version_id, "position")`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE UNIQUE INDEX template_line_pkey ON planning.template_line USING btree (version_id, "position")`

### planning.template_mbg_reviewers

DP-01-013 模板 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|value|text|否||条目值|

- `FOREIGN KEY (parent_id) REFERENCES planning.template(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX template_mbg_reviewers_parent_id_position_key ON planning.template_mbg_reviewers USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX template_mbg_reviewers_pkey ON planning.template_mbg_reviewers USING btree (row_id)`

### planning.template_rules

DP-01-013 模板 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|position|bigint|是||集合内次序|
|row_id|bigint|是|IDENTITY|行主键|
|value|text|否||条目值|

- `FOREIGN KEY (parent_id) REFERENCES planning.template(row_id)`
- `UNIQUE (parent_id, "position")`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX template_rules_parent_id_position_key ON planning.template_rules USING btree (parent_id, "position")`
- `CREATE UNIQUE INDEX template_rules_pkey ON planning.template_rules USING btree (row_id)`

### planning.template_templates

DP-01-013 模板 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|source_id|text|是||来源标识|
|parent_id|bigint|是||上级记录|
|code|text|是||业务键|
|row_id|bigint|是|IDENTITY|行主键|
|pcg|boolean|否||pcg|
|line|text|否||line|
|mode|text|否||mode|

- `UNIQUE (parent_id, code)`
- `FOREIGN KEY (parent_id) REFERENCES planning.template(row_id)`
- `PRIMARY KEY (row_id)`
- `FOREIGN KEY (source_id) REFERENCES dp.source_registry(id)`
- `CREATE UNIQUE INDEX template_templates_parent_id_code_key ON planning.template_templates USING btree (parent_id, code)`
- `CREATE UNIQUE INDEX template_templates_pkey ON planning.template_templates USING btree (row_id)`

### planning.version_editor

跨功能版本与审批 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|position|integer|是||集合内次序|
|actor|text|是||操作人|

- `PRIMARY KEY (version_id, "position")`
- `UNIQUE (version_id, actor)`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE UNIQUE INDEX version_editor_pkey ON planning.version_editor USING btree (version_id, "position")`
- `CREATE UNIQUE INDEX version_editor_version_id_actor_key ON planning.version_editor USING btree (version_id, actor)`

### planning.version_parent

跨功能版本与审批 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|parent_version|text|否||parent version|
|cutoff|text|否||截面截止时间|
|unit|text|否||计量单位|
|bucket|text|否||bucket|
|currency|text|否||currency|
|master_snapshot|text|否||master snapshot|
|source_id|text|否||来源标识|
|snapshot|text|否||snapshot|
|source_hash|text|否||来源摘要|

- `PRIMARY KEY (version_id)`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE UNIQUE INDEX version_parent_pkey ON planning.version_parent USING btree (version_id)`

### planning.version_task

跨功能版本与审批 · 业务关系

|字段|类型|非空|默认值|说明|
|---|---|---|---|---|
|version_id|uuid|是||版本标识|
|id|uuid|是||记录标识|
|rev|integer|否||修订号|
|owner|text|否||责任人|
|submitter|text|否||submitter|
|round|integer|否||审批轮次|
|due|text|否||due|
|remind|text|否||remind|
|decision|text|否||decision|
|note|text|否||note|
|confirmed_by|text|否||confirmed by|
|confirmed_report|uuid|否||confirmed report|
|confirmed_rev|integer|否||confirmed rev|

- `UNIQUE (id)`
- `PRIMARY KEY (version_id)`
- `FOREIGN KEY (version_id) REFERENCES dp.version_header(id)`
- `CREATE UNIQUE INDEX version_task_id_key ON planning.version_task USING btree (id)`
- `CREATE UNIQUE INDEX version_task_pkey ON planning.version_task USING btree (version_id)`
