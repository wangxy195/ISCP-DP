# ISCP-DP 工程约定

- 工程根目录即本仓库。优先阅读 README.md、docs/architecture/README.md 和 docs/prd/README.md。
- 用户指定三级功能时，按 DP-XX-XXX 查找对应目录，默认在原位置编制或修订 PRD.md。保留用户已有内容、确认记录及待决策事项。仅在用户要求时另做导出件。
- docs/prd/README.md 为生成文件。新建或迁移目录时核对架构编号，完成后运行 python3 scripts/catalog.py。该检查不评估 PRD 内容是否完整。
- 前端代码放 frontend，后端放 backend，接口契约放 contracts，数据库变更放 database/migrations。涉及业务规则时在验收场景与测试中使用功能编号。
- 架构评审稿、待确认政策和示例值须明确区分。共享平台与 S&OP 对接采用显式契约。禁止将真实凭据或生产数据作为测试样例提交。

- 续接 DP 开发任务时，参见 [开发续接记录](docs/runbooks/DP-HANDOFF.md)，并以本工程 docs/DP_开发任务台账_V1.0.xlsx 中的最新任务状态为准。

## 版本管理
- 每完成一项开发任务，运行相关测试，核对变更范围，独立提交 Git，提交说明包含功能编号或工程主题。推送至 origin/main 并用 git ls-remote 核验提交。远端有分歧时先检查并保留双方工作，禁止强推。
- 仅提交源码、合成测试样例、迁移、构建与必要工程文档。企业 PRD、台账、验收证据及本机数据留在本地，按路径暂存。

## 功能目录
- 前端 frontend/src/features 和 Java 主源码 com/iscp/dp 下统一用 DP-XX/DP-XX-XXX/模块名，模块名为小写英文，文件以 DpXXXXX 开头。跨功能流程及基础设施保留公共目录。
- 例如 DP-01/DP-01-001/product/Dp01001ProductController.java 的包名为 com.iscp.dp.dp01.dp01001.product。Java 包名不支持连字符，IDE 若按路径推断包名会提示不匹配。以 Maven 清洁构建和 python3 scripts/check_layout.py 核对。
- S01、S02 的业务接口、领域规则和后台调度统一在 Java 主工程开发。backend/tests/legacy 只用于历史对照。修改业务规则后运行 Java 测试和相关平台回归，使用 scripts/platform_smoke.sh 验证独立运行。
