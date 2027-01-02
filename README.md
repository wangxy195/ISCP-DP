# ISCP · Demand Planning

联想供应链计划平台的需求计划子项目。当前已有可运行的前后端、本地 PostgreSQL 迁移及自动化测试。演练使用合成数据和模拟身份，正式验收状态见[开发台账](docs/DP_开发任务台账_V1.0.xlsx)。

**[整体功能架构](docs/architecture/README.md)** · **[120 项 PRD 索引](docs/prd/README.md)** · [PRD 模板](docs/templates/PRD.md) · [V1.7 评审工作簿](docs/ISCP_DP_功能架构清单_V1.7_自研评审稿_20261231.xlsx)

## 从哪里看代码

| 内容 | 入口 | DP-10-005 示例 |
|---|---|---|
| Vue 3、TypeScript、Vite | [应用及导航](frontend/src/app/main.ts) · [共享流程页面](frontend/src/features/workflow/PlanningWorkspace.ts) | [计划主数据校验页面](frontend/src/features/DP-10/DP-10-005/masterquality/Dp10005MasterQuality.ts) |
| Java 25、Spring Boot | [后端主工程](backend/src/main/java/com/iscp/dp/) | [主数据校验接口](backend/src/main/java/com/iscp/dp/DP-10/DP-10-005/masterquality/Dp10005MasterQualityController.java) |
| Java 领域规则与后台核验 | [公共流程](backend/src/main/java/com/iscp/dp/workflow/) | [覆盖率和工单规则](backend/src/main/java/com/iscp/dp/DP-10/DP-10-005/masterquality/Dp10005MasterQualityRules.java) |
| PostgreSQL、Psycopg、Alembic | [迁移脚本](database/migrations/versions/) | [工单表和观察记录表](database/migrations/versions/s02_014_quality.py) · [演示数据](scripts/quality-seed.sql) |
| 测试和契约 | [OpenAPI](contracts/demo.openapi.json) · [后端测试](backend/tests/) | [接口测试](backend/tests/quality_check.py) · [浏览器演练](scripts/quality-browser.mjs) |

业务源码从 [前端功能目录](frontend/src/features/) 或 [后端功能目录](backend/src/main/java/com/iscp/dp/) 进入，按 `DP-01/DP-01-001/product` 逐级定位。文件名前缀为 `Dp01001`。Java 包名用 `dp01.dp01001.product`，避免连字符。运行 `python3 scripts/check_layout.py` 核对已实现的 25 个功能。

## S03 Box Forecast 整机装载

[Box Forecast 工作台](http://127.0.0.1:15173/#/boxload) · [Vue 页面](frontend/src/features/DP-15/DP-15-001/boxload/) · [Java 规则](backend/src/main/java/com/iscp/dp/DP-15/DP-15-001/boxload/) · [接口约定](contracts/openapi/DP-15-001.md) · [合成样例](tests/fixtures/DP-15-001/)

启动时应用 V029。预览按来源声明的 CTO 或 MTM 层级计量，CTO 总量计入时 MTM 构成仅作证据。全量替换限定于来源声明的 SUBGEO 和期间，增量按 SUBGEO、对象和期间合并。运行 `DP_BOXLOAD_EVIDENCE="$PWD/docs/runbooks/DP-15-001" bash scripts/platform_smoke.sh boxload` 进行隔离库和浏览器验收。正式装载契约及业务签收仍待确认。

## S03 大单转预测及转单追踪

[大单工作台](http://127.0.0.1:15173/#/largebid) · [Vue 页面](frontend/src/features/DP-03/DP-03-002/largebid/) · [Java 规则](backend/src/main/java/com/iscp/dp/DP-03/DP-03-002/largebid/) · [接口约定](contracts/openapi/DP-03-002.md) · [合成 CSV](tests/fixtures/DP-03-002/)

启动时应用 V028。在「商机转预测」预览大单未转候选，从「商机贡献」查看分批转单和重叠原因。构建后运行 `bash scripts/platform_smoke.sh largebid`，设置 `DP_LARGEBID_SECONDS=900` 附加 15 分钟并发和万行核验。

## S03 CRM商机加权与交付分期

[商机工作台](http://127.0.0.1:15173/#/opportunity) · [Vue 页面](frontend/src/features/DP-03/DP-03-001/opportunity/) · [Java 规则](backend/src/main/java/com/iscp/dp/DP-03/DP-03-001/opportunity/) · [接口约定](contracts/openapi/DP-03-001.md) · [合成 CSV](tests/fixtures/DP-03-001/)

启动时应用 V027。在「商机转预测」预览每周候选，在「商机贡献」查看原项目、已转量、各周分期和未分期余额。构建后运行 `bash scripts/platform_smoke.sh opportunity`，设置 `DP_OPPORTUNITY_SECONDS=900` 附加 15 分钟并发和万行核验。

## S03 客户预测与兑现率

[客户预测工作台](http://127.0.0.1:15173/#/attainment) · [Vue 页面](frontend/src/features/DP-02/DP-02-010/attainment/) · [Java 规则](backend/src/main/java/com/iscp/dp/DP-02/DP-02-010/attainment/) · [接口约定](contracts/openapi/DP-02-010.md) · [合成 CSV](tests/fixtures/DP-02-010/)

启动时应用 V026。输入参数预览单行校准建议，核验后在「信号差异」核对有效样本、原报与兑现率。构建后运行 `bash scripts/platform_smoke.sh attainment`。设置 `DP_ATTAINMENT_SECONDS=900` 附加 15 分钟并发测试和万行核验。

## S03 多信号账本

[账本工作台](http://127.0.0.1:15173/#/ledger) · [Vue 页面](frontend/src/features/DP-02/DP-02-009/ledger/) · [Java 规则](backend/src/main/java/com/iscp/dp/DP-02/DP-02-009/ledger/) · [接口约定](contracts/openapi/DP-02-009.md) · [合成 CSV](tests/fixtures/DP-02-009/)

启动时应用 V025。预览发运口径，在「信号差异」筛选期间并核对分项流量、期末库存和缺报原因。构建后运行 `bash scripts/platform_smoke.sh ledger`。设置 `DP_LEDGER_SECONDS=900` 附加 15 分钟并发测试和万行核验。

## S03 历史清洗与缺货标识

[清洗工作台](http://127.0.0.1:15173/#/cleaning) · [Vue 页面](frontend/src/features/DP-02/DP-02-008/cleaning/) · [Java 规则](backend/src/main/java/com/iscp/dp/DP-02/DP-02-008/cleaning/) · [接口约定](contracts/openapi/DP-02-008.md) · [合成 CSV](tests/fixtures/DP-02-008/)

启动时应用 V024。在「输入参数」预览训练值，在「信号差异」追溯缺货修补和样本。原始关账量用于精度评估。构建后运行 `bash scripts/platform_smoke.sh cleaning`，设置 `DP_CLEANING_SECONDS=900` 附加 15 分钟并发测试及万行核验。

## S03 订单、出货与 POS 关联

[交易关联工作台](http://127.0.0.1:15173/#/linkage) · [Vue 页面](frontend/src/features/DP-02/DP-02-007/linkage/) · [Java 规则](backend/src/main/java/com/iscp/dp/DP-02/DP-02-007/linkage/) · [接口约定](contracts/openapi/DP-02-007.md) · [合成 CSV](tests/fixtures/DP-02-007/)

启动脚本应用 V023。在「输入参数」预览在途链差额，在「信号差异」下钻未关联流水。构建后运行 `bash scripts/platform_smoke.sh linkage` 做隔离验证，设置 `DP_LINKAGE_SECONDS=900` 附加 15 分钟并发测试及万行核验。

## S03 生命周期接入

[生命周期工作台](http://127.0.0.1:15173/#/lifecycle) · [Vue 页面](frontend/src/features/DP-02/DP-02-006/lifecycle/) · [Java 规则](backend/src/main/java/com/iscp/dp/DP-02/DP-02-006/lifecycle/) · [接口约定](contracts/openapi/DP-02-006.md) · [合成 CSV](tests/fixtures/DP-02-006/)

启动脚本应用 V022。在「输入参数」预览区域波次，在「信号差异」查看阶段及倒置原因。构建后运行 `bash scripts/platform_smoke.sh lifecycle` 做隔离验证，设置 `DP_LIFECYCLE_SECONDS=900` 附加 15 分钟并发测试及万行核验。

## S03 外部供源信号接入

[供源工作台](http://127.0.0.1:15173/#/sourcing) · [Vue 页面](frontend/src/features/DP-02/DP-02-005/sourcing/) · [Java 规则](backend/src/main/java/com/iscp/dp/DP-02/DP-02-005/sourcing/) · [接口约定](contracts/openapi/DP-02-005.md) · [合成 CSV](tests/fixtures/DP-02-005/)

启动脚本自动应用 V021。在「输入参数」预览或导入建议，在「信号差异」按来源、产品、候选厂和期间复核路径失效率。有效建议进入待核对视图，新增需求为 0。资格、批准比例及实际分配由 DP-16 负责。构建后运行 `bash scripts/platform_smoke.sh sourcing` 做隔离验证，设置 `DP_SOURCING_SECONDS=900` 附加并发长测和万行核验。

## S03 独立需求导入

[独立需求工作台](http://127.0.0.1:15173/#/independent) · [Vue 页面](frontend/src/features/DP-02/DP-02-004/independent/) · [Java 规则](backend/src/main/java/com/iscp/dp/DP-02/DP-02-004/independent/) · [接口约定](contracts/openapi/DP-02-004.md) · [合成 CSV](tests/fixtures/DP-02-004/)

启动脚本自动应用 V020。在「输入参数」预览或导入 CSV，在「信号差异」核对生效修订和派生行拒收。增量模式保留其他业务键。外部文件及下游签收使用合成样例。构建后运行 `bash scripts/platform_smoke.sh independent` 验证隔离流程，设置 `DP_INDEPENDENT_SECONDS=900` 可附加 15 分钟并发和万行核验。

## S03 订单与出货接入

[订单工作台](http://127.0.0.1:15173/#/orders) · [Vue 页面](frontend/src/features/DP-02/DP-02-001/orders/) · [Java 规则](backend/src/main/java/com/iscp/dp/DP-02/DP-02-001/orders/) · [接口约定](contracts/openapi/DP-02-001.md) · [合成 CSV](tests/fixtures/DP-02-001/)

运行下方启动脚本即可应用 V019。使用数据专员身份预览模拟订单或导入文件，在批次预检中核对结果，再切换到独立复核人确认。已确认版可派生新候选。真实 ERP 和下游接收尚未接通。

## 启动本地工作台

项目依赖 Java 25、Maven、PostgreSQL 17、Node.js 24 和 Python 3.12。首次在工程根目录安装依赖，之后使用最后一条命令启动。

```bash
python3.12 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.lock
(cd frontend && npm ci)
bash scripts/workbench.sh
```

打开[需求计划工作台](http://127.0.0.1:15173/#/products)。Vue 前端使用 15173，Java 主应用使用 18080。Python 用于数据库迁移和测试，业务运行期间只需要 Vue、Java 与 PostgreSQL。停止应用时按 Ctrl+C，数据库独立保留。详见[后端迁移范围](backend/README.md)、[前端目录](frontend/README.md)、[PostgreSQL 与 DBeaver](database/README.md)及[数据字典](database/DATA_DICTIONARY.md)。

- `bash scripts/check.sh` 核对功能目录与客户端，运行 Java 构建和测试、Python 历史对照、前端构建及基线数据库验收。
- `bash scripts/platform_smoke.sh` 在 Java 构建后运行独立的 Chrome 端到端测试，覆盖独立 PostgreSQL、Spring 业务服务与 Vue 页面。需要本机 Chrome。
- `python3 scripts/platform_check.py` 对已运行的本机工作台进行集成测试，会新增一笔演示审批及对应审计记录。

GitHub 版本仅包含工程代码、合成样例及工程文档。以下 PRD、评审及台账链接需要本地企业文档目录。

## 目录约定

| 位置 | 用途 |
|---|---|
| [docs/architecture](docs/architecture/) | 功能全景、架构边界，重要技术决策放在 decisions |
| [docs/prd](docs/prd/) | 按一级模块、二级功能、三级编号与名称组织需求 |
| [frontend](frontend/) | 前端应用、模块、共享组件和前端测试 |
| [backend](backend/) | 后端业务模块、公共服务、单元及集成测试 |
| [contracts](contracts/) | API、事件、跨平台数据结构 |
| [database](database/) | 数据库迁移和可重复加载的示例数据 |
| [tests](tests/) | 跨应用端到端测试、契约测试与模拟数据 |
| [infra](infra/) | 本地环境及部署配置 |
| [scripts](scripts/) | 目录校验与工程工具 |
| [docs/runbooks](docs/runbooks/) | 部署、运维和故障处理说明 |

## 编制与交付

1. 在索引中点击三级功能编号，直接编辑对应目录的 PRD.md。例如 [DP-01-001 产品层级与配置映射](docs/prd/DP-01_计划模型与配置/计划维度配置/DP-01-001_产品层级与配置映射/PRD.md)。
2. 同目录可按需增加 assets 存原型与算例，配套导出件放 exports。PRD.md 作为唯一正文，沿用功能编号，版本变化记入修订记录。
3. 编制状态建议依次为待编制、编制中、待评审、已确认。待确认的业务口径保留在待决策事项中。
4. 实现时用功能编号关联接口、测试与变更记录。前后端按业务模块组织，多个三级功能可共享实现。

## 校验

在仓库根目录运行 `python3 scripts/catalog.py`。仅使用 Python 标准库，默认只读，核对 Excel、功能目录、PRD 标题编号及索引。

`python3 scripts/catalog.py --init` 可补建缺失的模板并刷新生成的索引。已有 PRD 正文始终保留。若误删已编制的 PRD，请优先从版本历史恢复。工作簿升级时，先核对功能编号和旧目录迁移，再更新脚本中的版本与数量。已存在文档中的架构摘录需按版本人工核对。

## S03 Large-Bid 指定厂装载

[DP-15-002 工作台](http://127.0.0.1:15173/#/largebidload) · [Vue 页面](frontend/src/features/DP-15/DP-15-002/largebidload/) · [Java 规则](backend/src/main/java/com/iscp/dp/DP-15/DP-15-002/largebidload/) · [合成 CSV](tests/fixtures/DP-15-002/)

V030 将指定厂资格和 DP-03-002 项目快照接入规划来源。模拟规则按项目、指定厂、交付批次核验资格。已含共识从普通分厂基数扣除，独立增量单列保留。PRD 当前为待评审稿，这些数量口径仍是模拟建议。运行 bash scripts/platform_smoke.sh largebidload 进行专项 API 与浏览器检查。
