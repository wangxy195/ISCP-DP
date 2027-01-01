# 需求计划工作台

Vue 3、TypeScript、Vite、Pinia 和 Vue Router。项目根目录运行 bash scripts/workbench.sh。新页面使用单文件组件和 Composition API。保留原有渲染函数的业务组件，统一由 Workbench.vue 装载。

|目录|职责|
|---|---|
|src/app|应用入口、路由清单、导航状态、工作台框架及全局样式|
|src/features/catalog|DP-01-001 产品、路径、导入、审批和追溯|
|src/features/planning|客户、计量、岗位、日历、周期、冻结、模板、提报|
|src/features/governance|DP-09-001、DP-09-005、DP-10-005|
|src/features/workflow|共用配置流程、可售和渠道页面、演示审批|

组件文件名使用 PascalCase。业务 API 使用 contracts 下的契约。npm ci 安装锁定依赖，npm run build 执行 vue-tsc 和生产构建。旧的 #products 等书签由入口转换成 #/products 格式。Vite 按开发脚本提供的地址分别访问 Java 和兼容服务，独立回归时使用隔离测试服务。
