# DP 后端

主应用位于 src/main/java/com/iscp/dp，使用 Java 25、Spring Boot 4.2.1、Spring MVC、Spring JDBC、PostgreSQL。开发启动脚本为项目根目录的 scripts/workbench.sh。

|包|职责|
|---|---|
|DP-01/DP-01-001/product|DP-01-001 产品范围、版本和有效期查询、路径冲突检查|
|DP-01、DP-09、DP-10 下的功能控制器与 access 基类|S02 各功能的区域授权和部分客户范围|
|review|演示审批、职责分离、并发修订、事务审计、模拟交付|
|integration|未迁移接口的本机规则服务适配|

前端统一连接 Java 18080。Spring MVC 直接处理已迁移的接口，其他接口由 PlanningRulesAdapter 调用 127.0.0.1 的规则服务。现有映射编辑、导入、正式业务复核流程、追溯报表和 S02 核验仍依赖 app/modules 中的 Python 规则和 app/worker.py 后台任务。Java 接口和 Python 规则访问同一持久开发库。此阶段保留兼容服务，不可单独停止它。所有演示身份及模拟签收仅用于本机开发。

构建用 mvn package。业务接口契约位于 contracts。新增后端模块优先按业务职责划分 Java 包，接口和测试记录功能编号。迁移前后用 scripts/platform_smoke.sh 对照现有业务场景。

DP-01-001 的固定版路径解析与模拟批次交付位于 DP-01/DP-01-001/resolution。运行 bash scripts/platform_smoke.sh t11，在隔离库上仅启动 Java 执行批量解析与交付测试。
