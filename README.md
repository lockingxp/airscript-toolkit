# AirScript Toolkit —— 金山文档 AirScript 检查器 + 沙箱 + 转换器（通用版）

针对金山文档 AirScript（1.0 / 2.0）的**通用**工具集。与任何具体项目解耦：只吃一个 `.js` 文件。
四个组件：静态检查器（快）、运行时沙箱（准）、2.0→1.0 转换器（降级）、lint 自测套件（回归）。

## 用法

```bash
# 静态检查（秒级扫万行; 规则已 100% 实测收口）
python airscript_lint.py script.js                # 双版本
python airscript_lint.py script.js --ver 2.0      # 只按 2.0 规则
python airscript_lint.py script.js --ver 1.0 --json  # CI/门禁用

# 运行时沙箱（真跑一遍; 复刻编辑器 IIFE+strict 包装 + 陷阱变量 + 全局桩）
python airscript_sandbox.py script.js              # 默认 2.0
python airscript_sandbox.py script.js --ver 1.0    # 1.0 不注入陷阱变量

# 2.0 → 1.0 降级转换（asign 风格文本转换; 转换后必须双检）
python airscript_convert.py script.js             # 输出 script.10.js

# lint 规则回归测试
python tests/test_lint_rules.py
```

退出码：0 = 通过，1 = 有 error 级发现 / 沙箱环境错误，2 = 用法错误。

## 架构（兼顾正确率与速度）

| 组件 | 文件 | 速度 | 职责 |
|---|---|---|---|
| 规则数据 | `airscript_rules.py` | — | 每条规则带 `severity_map {'1.0': x, '2.0': x}`；来源分档：官方/社区/实测；实测结论已回写 |
| 静态检查 | `airscript_lint.py` | 秒级 | 剥离注释/字符串后扫代码（消误报）；R30/R31 用"注释剥离+字符串保留"版（查字符串内容但注释不误报）；try 块豁免；控制关键字过滤；R02 多行匹配 |
| 运行时沙箱 | `airscript_sandbox.py` | 一次执行 | Python 驱动 + Node 引擎；用户代码字面包进 `"use strict";(function(){...})()`（复刻编辑器实测行为：顶层 this=undefined、var 不泄漏）；全局桩 globalThis 挂载（Application/ActiveSheet/Selection/HTTP/Console/Time/Crypto 真实 MD5/SHA/HMAC + 顶层函数别名）；陷阱变量 getter/setter；禁代码生成 |
| 转换器 | `airscript_convert.py` | 秒级 | 剥 await/async、error→.message、charset 剥离、`?.`→显式判空、方法简写→function |
| 自测套件 | `tests/test_lint_rules.py` | 秒级 | 每条规则正例（应报）/反例（不应报），规则表回归保护 |

沙箱收集：console 日志、HTTP 请求记录、异常 message/kind/栈。`kind=trap` = 踩陷阱变量（用 lint 定位行号）。

## 实测矩阵（2026-12-04 金山文档 2.0 编辑器逐项实测）

完整矩阵见 `syntax_tests/SYNTAX_MATRIX.md`。核心结论：

| 语法 | 1.0 | 2.0 实测 |
|------|-----|---------|
| class / 方法简写 / ?. / async / await / yield / new Promise / Array.from 第二参数 | FAIL | **全部 PASS** |
| 15 个运行时特性（spread/解构/模板字符串/箭头函数/let-const/Symbol/Map-Set…） | — | **全 PASS** |
| import/export | FAIL | **FAIL（唯一 SyntaxError）** |
| console.log(Error) | warn | warn（不炸但输出 `{}` 无信息） |

**2.0 = 现代 JS 运行时**：官方 1.0 的"不支持语法"清单在 2.0 全部过时（社区 asign/poboll 的踩坑清单对 2.0 已过时）。2.0 硬限制只剩：import/export、沙箱陷阱变量（self/exports/define/module）、HTTP API（无端口域名、timeout 0~60000ms、禁 charset）。

另实测确认：编辑器把用户代码包进 IIFE + `"use strict"`——沙箱已复刻；2.0 行号报告准确（"偏移数十行"是 1.0 老毛病）。

## 官方文档现状（调研结论）

官方文档站 airscript.wps.cn 存在，但 **2.0 的"不支持语法"清单缺失**（rules.html 是 1.0 的；2.0 overview 声称支持现代语法但无明确清单）——这决定了检查器必须靠实测沉淀规则。官方 HTTP API 文档明确：只允许无端口域名、timeout 0~60000ms。官方另有 API Token 远程执行通道（POST 脚本 → task_id → GET logs），需要 access_token，本工具默认纯本地。

## 生产回填规则（v1.1，2026-12-09/12-10）

规则表不只来自编辑器实测，还持续回填**每日生产运行**踩到的坑（八渠道聚合签到 8500+ 行脚本）：

| 规则 | 触发场景 | 实测证据 |
|------|---------|---------|
| R43 `escape/unescape` | 沙箱无此遗留全局（Node 有 → 本地过线上挂） | 2026-12-10 甬派农场 `ReferenceError: unescape is not defined`；同日发现 CryptoJS `Utf8.stringify` 内部裸调 `escape(`（构建器补 polyfill） |
| R44 `Accept-Encoding: gzip` | AirScript 不解压 gzip，响应乱码 | 2026-12-09 甬派 8 处 + SMZDM 响应乱码根因 |
| R45 `HTTP.fetch data:` | form POST 行为矛盾（见下） | 2026-12-04 某请求 data 不生效 vs 2026-12-10 WB 签到 data 正常——warn 级提醒真机验证 |
| R46 `Sheets.Add` | 建表静默不生效 | 2026-12-10 建表脚本跑两次未创建日志分表；改手动建表 + `Sheets.Item` |
| R47 `__dirname/__filename` | CJS 模块变量，AirScript 无 | 沙箱 ESM 化后天然缺失，与线上一致 |

**R45 的教训**：同一个 API 字段在不同请求上行为不同（可能依赖 content-type/版本），规则只能标 warn 提醒验证，不能武断 error——工具链的规则表记录的是**证据**，不是断言。

**沙箱保真度修复（v1.1 核心）**：沙箱跑在 Node 里，Node 自带而 AirScript 没有的全局（`unescape`/`escape`/`crypto`/`setImmediate`/`clearImmediate`）会泄漏进沙箱，造成「沙箱通过、线上挂」——正是 12-10 甬派农场事故的根因链。修复：
- 临时文件从 CJS（.js）改 **ESM（.mjs）**——天然消除 `__dirname`/`__filename` 模块作用域泄漏
- Node 泄漏全局由 `TRAP_VARS` 数据驱动屏蔽（引用抛 ReferenceError，polyfill 赋值放行）
- 回归套件 `tests/test_sandbox_fidelity.py`：8 个泄漏用例 + polyfill 放行 + 原生 API 桩行为

## 金山文档生态实测坑（kdocs 开放 API）

与 AirScript 脚本配合使用 kdocs 连接器（MCP）管理表格时踩到的坑，**API 返回成功 ≠ 生效**：

| 坑 | 实测结论（2026-12-09/10） |
|----|--------------------------|
| **写表格内容不落盘** | `sheet.update_range_data` / `range_data_batch_update` 返回 `code:0` 成功，但 `get_range_data` 读回为空——**必须读回验证**，不要相信写入成功 |
| 纯文本无写入通道 | `update_range_data` 实测只支持 `opType=formula`；纯文本值写入无生效通道 |
| 公式长度限制 | formula ≤ 约 235 字符，更长报 Internal error（login_token 256 字符写不进） |
| 跨格引用公式不物化 | `="a"&Z1&"b"` 写入后 cellText 是**写入时刻快照**，引用格求值为空（D 列拼接 Z1/Z2 得空串） |
| **API 写入的值 AirScript 读不到** | kdocs API 写入的公式格，AirScript 引擎读到的仍是写入前的旧显示值——平台缓存隔离；只有**界面上手动输入的格** AirScript 才能可靠读到（凭证投递口必须选手动粘贴） |
| 坐标系不一致 | `get_range_data` 的 rowFrom/colFrom 是 **0-based**；`get_typed_value` 的 range 是 **1-based** A1 串（"D6:D6"）；两工具读数可能短暂不一致（缓存抖动），以全量重读为准 |
| sheet 定位失效 | `get_range_data` 的 sheet_id 参数实测被忽略（总落到第一个表）；用 `get_typed_value` + `worksheet_id` 替代 |

这条与 AirScript 侧的 R33/R34（Range.Text/Value 只读）互补：**AirScript 里 `Range.Value2 = x` 写表格是有效的**（生产验证），无效的是 kdocs 开放 API 层——两层 API 的行为边界要分清。

## 已知边界

- 静态检查是模式匹配，复杂语义可能漏报——沙箱兜底
- 沙箱是行为仿真，API 桩返回通用成功响应；业务正确性需真实环境验证
- 转换器是保守文本级转换，复杂嵌套可选链等可能不完美——转换后必须 lint + 沙箱双检
- 1.0 规则表部分条目（陷阱变量是否存在于 1.0）未实测，按保守 warn 处理
- Node 19+ 的 `atob`/`btoa`/`TextEncoder` 等标准全局未屏蔽（无 AirScript 侧实测证据，避免过度屏蔽造成误报）

## 版本历史

- **v1.1（2026-12-10）**：新增 R43-R47 五条生产回填规则；沙箱 ESM 化 + Node 泄漏全局屏蔽（保真度修复）；R43 polyfill 豁免、R45 空串豁免、kind 判定词边界化；新增 `tests/test_sandbox_fidelity.py`（15 断言）；lint 回归套件扩至 73 断言；新增 kdocs 生态实测坑章节
- **v1.0（2026-12-04/08）**：初版。编辑器逐项实测矩阵 + 42 条规则 + lint/sandbox/convert 三件套
