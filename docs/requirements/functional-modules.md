# 功能模块设计

> 状态：Draft
> Owner：{{OWNER}}
> Last Updated：{{CURRENT_DATE}}
> Scope：{{SCOPE}}
> Related：{{RELATED_DOCS}}
>
> 定位与边界：用于立项或评审期的粗粒度模块拆解与边界对齐。进入开发后，单模块的详细业务规则、输入输出与验收口径统一以 `../features/<name>.md` 为权威源，避免两处重复维护。

## 1. 模块总览

| 模块 | 目标 | 主要能力 | 优先级 |
| ------ | ------ | ---------- | -------- |
| {{MODULE_NAME}} | {{GOAL}} | {{CAPABILITY}} | P0 |

## 2. {{MODULE_NAME_A}}

### 2.1 模块目标

### 2.2 核心功能

1. {{MODULE_A_FUNCTION_1}}
2. {{MODULE_A_FUNCTION_2}}
3. {{MODULE_A_FUNCTION_3}}

### 2.3 输入

- {{MODULE_A_INPUT}}

### 2.4 输出

- {{MODULE_A_OUTPUT}}

### 2.5 边界说明

- {{MODULE_A_BOUNDARY}}

## 3. {{MODULE_NAME_B}}

### 3.1 模块目标

### 3.2 核心功能

1. {{MODULE_B_FUNCTION_1}}
2. {{MODULE_B_FUNCTION_2}}
3. {{MODULE_B_FUNCTION_3}}

### 3.3 输入

- {{MODULE_B_INPUT}}

### 3.4 输出

- {{MODULE_B_OUTPUT}}

### 3.5 边界说明

-

## 附录：填写示例

```markdown
# 功能模块设计

## 1. 模块总览

| 模块 | 目标 | 主要能力 | 优先级 |
| ------ | ------ | ---------- | -------- |
| 订单管理 | 支撑运营处理订单 | 查询、状态更新、备注 | P0 |
| 导出中心 | 提供批量导出能力 | 导出任务创建、状态查询、下载 | P1 |

## 2. 订单管理

### 2.1 模块目标
让运营同学可以快速定位订单并完成处理。

### 2.2 核心功能
1. 按条件查询订单
2. 更新订单状态
3. 添加处理备注

### 2.5 边界说明
- 不负责支付能力
- 不负责营销触达
```
