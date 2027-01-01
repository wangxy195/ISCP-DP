# 需求计划工作台

Vue 3、TypeScript、Vite、Pinia 和 Vue Router。项目根目录运行 bash scripts/workbench.sh。新页面使用单文件组件和 Composition API。保留原有渲染函数的业务组件，统一由 Workbench.vue 装载。

|目录|职责|
|---|---|
|src/app|应用入口、路由清单、导航状态、工作台框架及全局样式|
|src/features/DP-01/DP-01-001/product|产品查询，其他模块按同级目录定位|
|src/features/DP-01、DP-09、DP-10|按三级功能编号和模块名定位页面、输入和证据展示|
|src/features/workflow|共享配置流程和演示审批|

组件文件名使用 PascalCase。业务 API 使用 contracts 下的契约。npm ci 安装锁定依赖，npm run build 执行 vue-tsc 和生产构建。旧的 #products 等书签由入口转换成 #/products 格式。Vite 按开发脚本提供的地址访问 Java 主应用，独立回归时使用隔离测试服务。
