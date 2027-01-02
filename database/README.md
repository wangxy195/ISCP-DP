# DP 本地开发库

本机 PostgreSQL 17 实例使用 127.0.0.1 的 15432 端口和 dp_dev 数据库。实例目录为项目下的 .runtime/postgres/data。该目录、备份、账号口令和 DBeaver 用户配置不进入 Git。开发数据和测试库分开，业务应用只在本机监听。仅使用合成演示数据。

## 连接与维护

1. 在工程根目录运行 `bash scripts/database.sh`。首次初始化创建独立集群，加载 S01 和 S02 样例，按顺序运行迁移。已有集群只启动和升级。请勿删除 .runtime 目录。
2. 在 DBeaver 打开已保存的 ISCP-DP Local 连接。用户为 dp_reader，首次连接如提示口令，在终端运行 `pbcopy < .runtime/postgres/dp_reader.local` 后粘贴到本机密码框。不要发送或提交密码。刷新 Schemas 下的 dp 和 planning。
3. `bash scripts/database.sh backup` 在受限的本机目录生成带时间戳的自定义格式备份。用 `bash scripts/restore_check.sh` 将当前库完整恢复至新建的验证库，对比行数后自动清理该验证库。保留备份的手工恢复应指定新建空库作为 pg_restore 的目标。
4. 停止应用后用 `bash scripts/database.sh stop` 安全关闭数据库，数据在下次启动后保留。Unix socket 的 trust 仅用于此本机受限目录，TCP 连接使用 SCRAM。正式环境需要独立身份和密钥管理。
5. `backend/.venv/bin/python scripts/data_dictionary.py` 从系统目录重新生成[字段字典](DATA_DICTIONARY.md)和[外键关系](RELATIONSHIPS.md)。迁移后同时运行 `backend/.venv/bin/python scripts/version_check.py`，覆盖 13 个业务域的版本行及任务回读，测试事务回滚。

## 业务模型

|功能|主要表|
|---|---|
|权限和模拟审批|dp.scope、grant_scope、review、audit、delivery|
|DP-01-001 产品、配置、导入、复核、追溯及解析|dp.product_version、product_path、mapping_*、fact_snapshot、report_*、resolution、plan_receipt|
|DP-01-002 至 005|planning.market_*、channel_*、customer_*、demand_*、import_*|
|DP-01-007 至 009|planning.cycle_*、freeze_*、handover_*|
|DP-01-011 至 013|planning.submission_*、calendar_*、template_*|
|DP-03-001 CRM商机加权与交付分期|planning.opportunity_source、planning.opportunity_project、planning.opportunity_line|
|DP-03-002 大单转预测及转单追踪|planning.largebid_source、planning.largebid_project、planning.largebid_order、planning.largebid_conversion、planning.largebid_line|
|DP-15-001 Box Forecast整机装载|planning.boxload_source、planning.boxload_line|
|DP-02-010 客户预测与兑现率|planning.attainment_source、planning.attainment_period、planning.attainment_line、planning.orders_source|
|DP-02-009 多信号账本|planning.ledger_source、planning.ledger_line、planning.linkage_source|
|DP-02-008 历史清洗与缺货标识|planning.cleaning_source、planning.cleaning_observation、planning.cleaning_line、planning.linkage_source|
|DP-02-007 订单、出货与 POS 关联|planning.linkage_source、planning.linkage_bridge、planning.linkage_line、planning.orders_source|
|DP-02-006 生命周期接入|planning.lifecycle_source、planning.lifecycle_line、dp.product_path|
|DP-02-005 外部供源信号|planning.sourcing_source、planning.sourcing_path、planning.sourcing_line、dp.product_path|
|DP-02-004 独立需求导入|planning.independent_source、planning.independent_line、dp.version_header|
|DP-02-001 订单与出货|planning.orders_source、planning.orders_line、dp.version_header|
|DP-09-001、DP-09-005、DP-10-005|planning.comparison_*、audit_*、quality_*、dp.master_ticket、master_observation|
|跨功能|dp.source_registry、version_header、planning.version_editor、version_task、version_parent、parent_fact、dp.sale_check、sale_delivery|

迁移基线为 migrations/versions 的 14 个 Alembic 版本。migrations/platform 中的 V015 拆分来源并在提交前校验重建结果，V016 拆分版本头、编辑人、流程和各域输入行。输入行在校验前允许错误日期和数量，因此按原始字符保留。dp.sale_source 和 dp.sale_version 是兼容旧接口的视图。隔离测试脚本仍使用原有 Alembic 基线。

```sql
SELECT source_id, sku, channel, "start", "end", allow
FROM planning.market_permits ORDER BY source_id, position;

SELECT h.region,h.rev,h.state,q.object_id,q.expected,q.missing
FROM dp.version_header h JOIN planning.quality_line q ON q.version_id=h.id;
```

V017 由 evidence.py 在同一事务中执行 V017__evidence.sql 并迁移现有列。产品目录、路径、替代、事实和导出列使用专表。结构随业务变化的历史证据、输入、响应及报表内容由 evidence_set 和 evidence_field 按层级、顺序和标量类型保存。它们依靠外键关联，数据库通过兼容视图重建接口对象。迁移和写入时检查回读结果。V018 补充路径修改原因及来源行号。没有把 JSON 文件作为数据源。完整测试用 `bash scripts/platform_smoke.sh`，它使用独立路径和 15433 端口，需先构建 Java 应用。

```sql
SELECT table_schema, table_name, column_name
FROM information_schema.columns JOIN information_schema.tables
USING (table_schema,table_name)
WHERE table_schema IN ('dp','planning') AND table_type='BASE TABLE'
AND data_type IN ('json','jsonb');
```

## V019 订单与出货

迁移前由 scripts/database.sh 自动备份。planning.orders_source 绑定 ERP-DEMO-01、ERP-DEMO-02 与 DICT-01，截止分别为上海时间 2027 年 4 月 1 日、2 日 18 时。planning.orders_line 以版本和行序为主键，保留源字符供错误定位，订单数量由 Java 使用 BigDecimal 处理。批次核验与发布沿用 dp.sale_check 和 dp.sale_event 视图，物理证据存于关系表。只在隔离库运行 scripts/check_orders.py。

```sql
SELECT v.id, v.state, l.position, l.order_no, l.line_no, l.delivery_batch,
       l.change_seq, l.event_type, l.shipment_id, l.reversal_ref
FROM dp.version_header v JOIN planning.orders_line l ON v.id=l.version_id
WHERE v.model='MBG-DEMO' AND v.region='orders:CN-E'
ORDER BY v.created DESC, l.position;
```

## V020 独立需求导入

scripts/database.sh 先备份，再建立 planning.independent_source 和 planning.independent_line。来源表引用 dp.source_registry 的模拟截面与上游 DICT-01。输入表按版本与物理行序保存原始字符，按来源行、产品、客户、周建立复合索引。修订按整数比较，Java 用 BigDecimal 计算。已确认结果与差异通过共享核验证据和发布版本回查。[接口与合成样例](../contracts/openapi/DP-02-004.md)

```sql
SELECT v.id, v.state, l.position, l.source_line, l.product_code, l.customer_code, l.demand_week,
       l.change_seq, l.old_qty, l.new_qty, l.derived, l.parent_ref
FROM dp.version_header v JOIN planning.independent_line l ON v.id=l.version_id
WHERE v.model='MBG-DEMO' AND v.region='independent:CN-E'
ORDER BY v.id,l.position;
```

## V021 外部供源信号

scripts/database.sh 迁移前自动备份。planning.sourcing_source 通过 dp.source_registry 绑定产品版本，planning.sourcing_path 存放该截面的来源、产品、工厂和有效区间。planning.sourcing_line 以版本和物理行序定位原始文本，按四项业务键建立索引。Java 校验时将外部路径与 dp.product_path 的有效期取交集。引用和结果沿用共享核验、发布及审计表。DP-16 负责资格及分配。[接口与样例](../contracts/openapi/DP-02-005.md)

```sql
SELECT i.source_id, v.version_code, p.source_code, p.product_code, p.plant, p.valid_from, p.valid_to
FROM planning.sourcing_source i
JOIN dp.source_registry s ON s.id=i.source_id
JOIN dp.product_version v ON v.id=s.product_id
JOIN planning.sourcing_path p ON i.source_id=p.source_id
WHERE s.model='MBG-DEMO' AND s.region='sourcing:CN-E'
ORDER BY i.source_id, p.source_code, p.product_code, p.plant, p.valid_from;
```

## V022 生命周期接入

迁移前由 scripts/database.sh 备份。planning.lifecycle_source 通过 dp.source_registry 关联产品版本与授权区域，cutoff 保存含时区的截止时刻。planning.lifecycle_line 用版本和物理行序定位输入，按产品、区域、节点建立联合索引。日期和时间保留来源文本，支持逐行回显格式错误。核验、事件和签收使用共享流程表。参见[字段字典](DATA_DICTIONARY.md)和[接口说明](../contracts/openapi/DP-02-006.md)。

```sql
SELECT s.id, s.region, v.version_code, i.cutoff
FROM planning.lifecycle_source i
JOIN dp.source_registry s ON s.id=i.source_id
JOIN dp.product_version v ON v.id=s.product_id
WHERE s.model='MBG-DEMO' AND s.region='lifecycle:CN-E'
ORDER BY i.cutoff;
```

## V023 订单、出货与 POS 关联

迁移前自动备份。planning.linkage_source 关联区域授权和 DP-02-001 订单截面。planning.linkage_bridge 按截面、业务日、订单行、发运行、流水号保存授权份额，运行角色只读。planning.linkage_line 保留各阶段输入原值，主键为版本与物理行序。共享核验流程保存结果和发布事件。参见[数据字典](DATA_DICTIONARY.md)与[接口说明](../contracts/openapi/DP-02-007.md)。

```sql
SELECT i.upstream, i.cutoff, b.*
FROM planning.linkage_source i
JOIN planning.linkage_bridge b USING(source_id)
WHERE i.source_id='LINK-DEMO-01'
ORDER BY b.business_date,b.order_line;
```

## V024 历史清洗与缺货标识

迁移前自动备份。planning.cleaning_source 引用 DP-02-007 的截面。planning.cleaning_observation 按来源、SKU、地点和历史日保留只读关账实绩、渠道、阶段、异常标识与缺货证据。planning.cleaning_line 按版本和物理行序保留原始输入。修补结果、掩码和样本引用另存于共享版本核验及发布记录，精度评估使用关账量。参见[数据字典](DATA_DICTIONARY.md)与[接口说明](../contracts/openapi/DP-02-008.md)。

```sql
SELECT i.upstream,o.history_day,o.raw_qty,o.actual_ref,o.evidence_ref,o.abnormal
FROM planning.cleaning_source i
JOIN planning.cleaning_observation o USING(source_id)
WHERE i.source_id='CLEAN-DEMO-01' AND o.received_at<=i.cutoff
  AND o.sku_code='K01' AND o.site_code='DC01'
ORDER BY o.history_day;
```

## V025 多信号账本

迁移前自动备份。planning.ledger_source 绑定上游关联截面、单位与截止时间。planning.ledger_line 按版本和物理行号保留输入原值，业务索引包含四键和来源行。有效修订、冲销及信号口径通过共享核验与发布记录追溯。参见[数据字典](DATA_DICTIONARY.md)和[接口说明](../contracts/openapi/DP-02-009.md)。

```sql
SELECT source_id, upstream, unit, cutoff FROM planning.ledger_source ORDER BY source_id;
```

## V026 客户预测与兑现率

迁移前自动备份。planning.attainment_source 引用订单来源，planning.attainment_period 按截面与目标期绑定到期日和关账时间。planning.attainment_line 按版本和物理行序保留原报、对应出货和修订输入。核验结果与发布记录保留样本合计和建议。参见[数据字典](DATA_DICTIONARY.md)和[接口说明](../contracts/openapi/DP-02-010.md)。

```sql
SELECT s.source_id, s.upstream, s.cutoff, p.target_period, p.due_date, p.closed_at
FROM planning.attainment_source s JOIN planning.attainment_period p USING(source_id)
ORDER BY s.source_id, p.target_period;
```

## V027 CRM商机加权与交付分期

迁移前自动备份。planning.opportunity_source 记录上游项目截面、单位和截止时间。planning.opportunity_project 按截面、商机和产品保留 CRM 原项目、阶段、转单和交付依据。planning.opportunity_line 保存版本输入。共享核验与发布记录保留加权量、分期和例外。参见[数据字典](DATA_DICTIONARY.md)与[接口说明](../contracts/openapi/DP-03-001.md)。

```sql
SELECT s.upstream, p.opportunity_id, p.product_code, p.total_qty - p.converted_qty AS remaining_qty,
       p.win_rate, p.close_date + p.offset_days AS delivery_date, p.large_order_ref
FROM planning.opportunity_source s JOIN planning.opportunity_project p USING(source_id)
WHERE p.received_at <= s.cutoff ORDER BY s.source_id, p.opportunity_id, p.product_code;
```

## V028 大单转预测及转单追踪

迁移前自动备份。项目表按交付批次保存 CRM 分配量，订单表保存同截面下的订单总量，转换表保存逐笔份额、消耗引用及撤单决定。版本输入保留原始文本以便定位错误。通过 [数据字典](DATA_DICTIONARY.md) 查看约束，通过[接口约定](../contracts/openapi/DP-03-002.md) 查看候选及挂起口径。下面的查询返回每个截面的超量订单。

```sql
SELECT source_id, order_ref, order_qty, sum(share_qty) AS allocated
FROM planning.largebid_source
JOIN planning.largebid_order USING(source_id)
JOIN planning.largebid_conversion c USING(source_id,order_ref)
JOIN planning.largebid_project p USING(source_id,bid_id,project_id,conversion_line)
WHERE c.received_at <= cutoff AND p.received_at <= cutoff AND c.state='ACTIVE'
GROUP BY source_id, order_ref, order_qty
HAVING sum(share_qty)>order_qty;
```

## V029 Box Forecast整机装载

迁移前自动备份。`planning.boxload_source` 固定来源声明的产品层级、SUBGEO、预测期间、装载模式和产品主数据上游截面。`planning.boxload_line` 以版本和物理行序保存原始字段，并按 SUBGEO、对象编码和期间建立索引。CTO 来源计入整机总量，MTM 构成保留为证据，不重复累加。FULL 仅替换声明范围，INCREMENTAL 按业务键更新。核验与发布记录沿用共享版本流程。详见[数据字典](DATA_DICTIONARY.md)和[接口约定](../contracts/openapi/DP-15-001.md)。

```sql
SELECT s.source_id, s.product_level, s.subgeo, s.forecast_period, s.load_mode,
       l.position, l.object_code, l.product_level AS row_level, l.cto_qty, l.mtm_qty
FROM planning.boxload_source s
JOIN dp.source_registry r ON r.id=s.source_id
JOIN dp.sale_version v ON v.model=r.model AND v.region='boxload:'||s.subgeo
  AND v.source_id=s.source_id
JOIN planning.boxload_line l ON l.version_id=v.id
WHERE s.source_id='BOXLOAD-DEMO-01'
ORDER BY v.created DESC, l.position;
```

## V030 Large-Bid 指定厂装载

本地迁移前自动备份。`planning.largebidload_source` 固定 DP-03-002 截面、单位、截止时间和批次。`planning.largebidload_factory` 按来源、标段、项目、转单行和工厂记录制造资格，失效日不含当天。`planning.largebidload_line` 按版本与行序保存装载原文。项目 P200 与 PLANT-A 为合成样例，详见[数据字典](DATA_DICTIONARY.md)和[接口约定](../contracts/openapi/DP-15-002.md)。
