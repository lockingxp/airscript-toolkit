# AirScript 2.0 语法实测矩阵

> 2026-12-04 调研 + 沙箱预验证。标注 [已确认] 的来自官方文档/社区实测/[待浏览器实测] 的需在金山文档编辑器里跑 t_*.js 脚本验证。

## 1.0 明确不支持（官方 rules.html）

| 语法 | 1.0 | 2.0 | 来源 | 状态 |
|------|-----|-----|------|------|
| class | FAIL | **PASS（2026-12-04 实测）** | 官方+实测 | t_class.js 通过 |
| 对象方法简写 `greet(){}` | FAIL | **PASS（2026-12-04 实测）** | 官方+实测 | t_shorthand.js 通过 |
| import/export | FAIL | FAIL | 官方+沙箱 | 沙箱确认 Node 也拒 |
| 可选链 `?.` | FAIL | **PASS（2026-12-04 实测）** | 官方+社区+实测 | t_optchain.js 通过 |
| await | FAIL | **PASS（2026-12-04 实测）** | 官方+社区+实测 | t_await.js 通过 |
| yield | FAIL | **PASS（2026-12-04 实测）** | 官方+实测 | t_yield.js 通过 |
| new Promise | FAIL | [待实测] | 社区 | asign 实测 SyntaxError |

## 沙箱陷阱变量（2.0 实测确认）

| 变量 | typeof 行为 | 直接访问 | 来源 |
|------|------------|---------|------|
| self | 非 undefined | ReferenceError | 实测 |
| exports | 非 undefined | ReferenceError | 实测 |
| define | 非 undefined | ReferenceError | 实测 |
| module | 非 undefined | ReferenceError | 实测 |

## 运行时特性（沙箱 PASS = 合法 JS, 金山文档 2.0 是否支持待浏览器实测）

| 特性 | 沙箱 | 1.0 | 2.0 | 测试脚本 |
|------|------|-----|-----|---------|
| 展开数组 | ? | **PASS（实测）** | 实测 | t_runtime.js |
| 展开调用 | ? | **PASS（实测）** | 实测 | t_runtime.js |
| 对象解构 | ? | **PASS（实测）** | 实测 | t_runtime.js |
| 数组解构 | ? | **PASS（实测）** | 实测 | t_runtime.js |
| 模板字符串 `` `n=${n}` `` | PASS | [待确认] | [待实测] | t_runtime.js |
| 默认参数 `b = b \|\| 9` | PASS | [待确认] | [待实测] | t_runtime.js |
| 计算属性 | ? | **PASS（实测）** | 实测 | t_runtime.js |
| for...of | ? | **PASS（实测）** | 实测 | t_runtime.js |
| 箭头函数 | ? | **PASS（实测）** | 实测 | t_runtime.js |
| let/const | ? | **PASS（实测）** | 实测 | t_runtime.js |
| Symbol | ? | **PASS（实测）** | 实测 | t_runtime.js |
| Map/Set | ? | **PASS（实测）** | 实测 | t_runtime.js |
| new Promise | FAIL | **PASS（实测）** | 实测 | t_runtime.js |
| Array.from 第二参数 | 1.0 无效 | **PASS（实测有效）** | 实测 | t_runtime.js |
| console.log(Error) | warn | warn（实测: 输出{}无信息） | 实测 | t_runtime.js |

## 解析级语法（需在编辑器里跑 t_*.js 逐个验证）

| 脚本 | 测试内容 | 1.0 预期 | 2.0 预期 |
|------|---------|---------|---------|
| t_class.js | class Foo {} | SyntaxError | **PASS（2026-12-04 实测）** |
| t_shorthand.js | greet(){} 方法简写 | SyntaxError | **PASS（2026-12-04 实测）** |
| t_optchain.js | o?.x 可选链 | SyntaxError | **PASS（2026-12-04 实测）** |
| t_await.js | await 1 | SyntaxError | **PASS（2026-12-04 实测）** |
| t_async.js | async function | SyntaxError | **PASS（2026-12-04 实测）** |
| t_yield.js | yield 1 | SyntaxError | **PASS（2026-12-04 实测）** |
| t_import.js | import "x" | SyntaxError | SyntaxError |

## HTTP API 官方限制（已确认）

| 限制 | 来源 |
|------|------|
| URL 只允许无端口域名 | 官方 HTTP 文档 |
| timeout 0~60000ms, 越界回退 10s | 官方 HTTP 文档 |
| content-type 不能带 charset=UTF-8 | 社区 asign 实测 |
| 响应体不超过 2MB | 社区 poboll 实测 |
| 高频调用需节流 | 社区 poboll 实测 |

## 沙箱禁用（已确认）

| 限制 | 来源 |
|------|------|
| new Function → EvalError: Code generation disallowed | 社区 asign |
| eval → 同上 | 社区 asign |
| text/plain 响应 → unsupported body type | 社区 asign |
