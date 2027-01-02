# DP-15-001 Box Forecast整机装载

2027-01-02，S03 第 11 项，本地模拟通过。S03 完成 11/15，执行率 73.33%，剩余 4 项。项目累计 25/120，执行率 20.83%。下一项按台账为 DP-15-002。

[PRD](../../prd/DP-15_预测装载与滚动/来源装载/DP-15-001_Box_Forecast整机装载/PRD.md) · [接口约定](../../../contracts/openapi/DP-15-001.md) · [数据字典](../../../database/DATA_DICTIONARY.md) · [验收索引](AC-index.csv) · [测试摘要](results.txt)

## 实现与验证

页面位于 Vue DP-15-001 功能目录，服务端基于共享 Java 版本核验流程，数据存入 PostgreSQL V029 关系表。来源快照声明 CTO、MTM 或未声明层级。CTO 来源按 CTO 总量计入，MTM 构成仅留证据。MTM 来源按其 MTM 数量计入。产品族和层级通过 DP-01-001 产品主数据截面核验。

来源配置固定 SUBGEO、预测期间及 FULL 或 INCREMENTAL 模式。FULL 只替换本来源声明范围，范围外行保留。增量模式按 SUBGEO、对象编码和期间合并同键行。来源配置变更会使已建草稿的来源哈希失效，需新建草稿后重检。

执行 `DP_BOXLOAD_EVIDENCE="$PWD/docs/runbooks/DP-15-001" bash scripts/platform_smoke.sh boxload` 完成隔离 PostgreSQL、Java、Python API 和 Chrome 工作流验证。全量项目回归使用 `bash scripts/check.sh`。演练数据与身份均为合成数据。DP-01-001 和 DP-15-003 上游为本机模拟，正式数据契约、业务签收和 G2 仍待确认。
