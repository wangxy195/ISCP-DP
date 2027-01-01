# DP 后端

Java 25、Spring Boot 4.2.1、Spring MVC、Spring JDBC 和 PostgreSQL 17。前端请求统一发往本机 18080。Spring 负责 S01、S02 与 S03 已开发功能的接口、业务规则和后台作业。开发环境使用合成数据与模拟身份。

## 按功能找代码

以 [src/main/java/com/iscp/dp](src/main/java/com/iscp/dp/) 为根目录。前后端共用二级路径和模块名，例如 `DP-01/DP-01-012/calendar`。文件名前缀为去掉连字符的功能编号，采用 PascalCase。Java 包名使用合法的小写标识符，例如 `com.iscp.dp.dp01.dp01012.calendar`。IDE 若按文件夹推导包名可能提示不匹配，使用 Maven 导入工程并执行清洁构建。

|目录|职责|
|---|---|
|DP-01/DP-01-001|product 查询、mapping 编辑、imports 导入、approval 复核发布、report 追溯报表、resolution 批量解析与模拟交付|
|DP-01 下其他已实现编号|区域、渠道、客户、需求类型、周期、冻结、岗位交接、提报层级、日历、模板|
|DP-02/DP-02-001/orders|按变更序号合并订单快照和发运行，校验取消量、冲销与未交量|
|DP-09/DP-09-001/comparison、DP-09/DP-09-005/businessaudit|版本复制与比较、业务审计与追溯|
|DP-10/DP-10-005/masterquality|计划主数据覆盖校验、工单和复测|
|access、review|授权与证据查询、模拟审批及交付|
|workflow|跨功能的来源、版本、预览、后台核验、审批、发布、报表和导出|

S02 每个编号目录包含 Controller 和 Rules。单行预览及后台批量核验复用同一组规则。PlanningCheckWorker 从 PostgreSQL 领取待核验版本，事务内保存核验结果、版本状态与相关工单或通知。

## 运行与验证

在项目根目录执行 `bash scripts/workbench.sh`。开发库迁移使用 Alembic、Psycopg 和 SQL，数据库就绪后 Java 业务进程独立运行。迁移前的 Python 实现封存在 [tests/legacy](tests/legacy/)，只用于对照测试。

- 在 backend 执行 `mvn clean package` 运行 Java 测试并打包。
- 在项目根目录执行 `bash scripts/check.sh` 校验目录、客户端、Java 构建、历史对照、Vue 构建和基线数据库。
- 构建后在项目根目录运行 `bash scripts/platform_smoke.sh`。使用独立 PostgreSQL 15433、Java 18084、Vue 15174 和 Chrome，退出时关闭隔离服务。附加参数 `t11` 可只跑接口检查。
