# 后端

app/modules 按领域组织业务规则、服务与接口。app/core 放运行配置与基础设施适配，app/shared 放模块复用的通用能力。单元测试放 tests/unit，集成测试放 tests/integration。

数据库变更统一放在 [database/migrations](../database/migrations/)，接口说明放在 [contracts](../contracts/)。
