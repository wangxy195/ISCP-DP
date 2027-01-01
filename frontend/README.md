# 需求计划工作台

Vue 3、TypeScript、Vite、Pinia 和 Vue Router。项目根目录运行 bash scripts/workbench.sh。新页面使用单文件组件和 Composition API。保留原有渲染函数的业务组件，统一由 Workbench.vue 装载。

|目录|职责|
|---|---|
|src/app|应用入口、路由清单、导航状态、工作台框架及全局样式|
|src/features/DP-01/DP-01-001/product|产品查询，其他模块按同级目录定位|
|src/features/DP-01、DP-02、DP-09、DP-10|按三级功能编号和模块名定位页面、输入和证据展示|
|src/features/workflow|共享配置流程和演示审批|

组件文件名使用 PascalCase。业务 API 使用 contracts 下的契约。npm ci 安装锁定依赖，npm run build 执行 vue-tsc 和生产构建。旧的 #products 等书签由入口转换成 #/products 格式。Vite 按开发脚本提供的地址访问 Java 主应用，独立回归时使用隔离测试服务。

## 编号与模块名

业务源码按 `src/features/DP-XX/DP-XX-XXX/模块名/DpXXXXX名称.ts` 组织。模块名使用小写英文，Vue、TypeScript、CSS 用同一编号前缀。例 [DP-01-001 产品查询](src/features/DP-01/DP-01-001/product/Dp01001Products.ts) 对应 [Java 产品控制器](../backend/src/main/java/com/iscp/dp/DP-01/DP-01-001/product/Dp01001ProductController.java)。公共工作台和跨功能流程保留在 app 与 features/workflow。在根目录运行 `python3 scripts/check_layout.py` 核对前后端编号与 Java 包声明。
