# S01 与 S02 历史对照

此目录保存迁移前的 Python 规则，供 pytest、scripts/verify-db.sh 和 scripts/version_check.py 对照历史行为。新业务只在 src/main/java 开发。工作台和平台回归均使用 Spring，禁止在开发库并行启动历史 worker。客户端类型以 contracts/demo.openapi.json 为准。
