"""
airscript_rules.py —— AirScript 环境规则数据（数据层，与引擎分离）

来源分档（2026-12-04 两轮调研沉淀）:
  [官方]   airscript.wps.cn 官方文档（1.0 rules.html + 2.0 overview + HTTP API 文档）
  [社区]   GitHub asign(y999x/wuhao1477) 的 wps 语法转换链、poboll/wps_script 能力边界清单
  [实测]   本项目 2026-12-04 在金山文档 AirScript 2.0(Beta) 编辑器实测确认

版本模型:
  1.0 = 存量运行时, 官方明确不支持语法清单(rules.html)
  2.0 = beta 运行时, 官方声称支持现代语法但未给"不支持"清单 —— 存疑规则标 '2.0-unsure'
        已由远程实测确认的规则更新为实测结论

规则字段: (id, 名称, 正则, 修复建议, 来源, severity_map)
  severity_map: {'1.0': 'error'|'warn'|'ok', '2.0': 'error'|'warn'|'ok'|'unsure'}
  'ok' = 该版本明确支持, 不报; 'unsure' = 未实测, 按 warn 处理

维护: 官方文档更新或新实测结论只改本文件, 不动引擎。
"""

# ---------- 语法规则 ----------
RULES = [
    # ===== 官方文档明确不支持（1.0 rules.html） =====
    ('R01', 'class 定义',
     r'\bclass\s+[A-Za-z_$]',
     ('AirScript 1.0 不支持 class；2.0 官方声称支持但社区实测存疑，'
     '检查器按 unsure 处理（待远程实测确认）'),
     '官方', {
         '1.0': 'error',
         '2.0': 'ok',   # class 已实测支持(2026-12-04 t_class.js)
     }),
    ('R02', '对象方法简写',
     r'\{\s*[,]?\s*([A-Za-z_$][\w$]*)\s*\([^)]*\)\s*\{[\s\S]{0,80}?\}',
     ('AirScript 1.0 不支持对象字面量方法简写（sayHello(){...}），'
     '改用 sayHello: function(){...}；asign 用 transform-shorthand-properties 转换'),
     '官方+社区', {
         '1.0': 'error',
         '2.0': 'ok',   # 方法简写已实测支持(2026-12-04 t_shorthand.js)
     }),
    ('R03', 'import/export',
     r'\b(import|export)\s+',
     'AirScript 不支持 ES module（1.0/2.0 均未开放），无法本地拆模块',
     '官方', {
         '1.0': 'error',
         '2.0': 'error',
     }),
    ('R04', '可选链 ?.',
     r'\?\.',
     ('AirScript 1.0 不支持可选链；asign 用 transform-optional-chaining 转换；'
     '2.0 官方声称支持但社区实测存疑'),
     '官方+社区', {
         '1.0': 'error',
         '2.0': 'ok',   # 可选链已实测支持(2026-12-04 t_optchain.js)
     }),
    ('R05', 'await 表达式',
     r'\bawait\b',
     ('AirScript 1.0 不支持 await；asign 转换链直接剥离 await/async；'
     'API 调用同步无需 await；2.0 官方声称支持但社区实测矛盾'),
     '官方+社区', {
         '1.0': 'error',
         '2.0': 'ok',   # await 已实测支持(2026-12-04 t_await.js)
     }),
    ('R06', 'yield 生成器',
     r'\byield\b',
     'AirScript 不支持生成器 yield（官方 1.0 明确，2.0 未声称支持）',
     '官方', {
         '1.0': 'error',
         '2.0': 'ok',   # yield 已实测支持(2026-12-04 t_yield.js)
     }),
    ('R07', 'new Promise',
     r'\bnew\s+Promise\b',
     ('AirScript 1.0 不支持 new Promise（SyntaxError: Unexpected token，asign 实测）；'
     '2.0 待实测'),
     '社区', {
         '1.0': 'error',
         '2.0': 'ok',   # new Promise 已实测支持(2026-12-04 t_runtime.js)
     }),

    # ===== 沙箱环境陷阱（2.0 实测确认） =====
    ('R10', 'typeof 陷阱变量 self',
     r'typeof\s+self\b',
     ('AirScript 沙箱中 self 的 typeof 不可靠（返回非 undefined 但访问抛 '
     'ReferenceError）；用 var self = this || {}; 兜底并剥离库内 typeof self 检测'),
     '实测', {
         '1.0': 'warn',     # 1.0 是否同样存在未确认, 保守 warn
         '2.0': 'error',
     }),
    ('R11', 'typeof 陷阱变量 module',
     r'typeof\s+module\b',
     'AirScript 沙箱中 module 的 typeof 不可靠；模块导出守卫改 try/catch',
     '实测', {
         '1.0': 'warn',
         '2.0': 'error',
     }),
    ('R12', 'typeof 陷阱变量 exports',
     r'typeof\s+exports\b',
     'AirScript 沙箱中 exports 的 typeof 不可靠；UMD 头去掉 exports 分支',
     '实测', {
         '1.0': 'warn',
         '2.0': 'error',
     }),
    ('R13', 'typeof 陷阱变量 define',
     r'typeof\s+define\b',
     'AirScript 沙箱中 define 的 typeof 不可靠；UMD 头去掉 define.amd 分支',
     '实测', {
         '1.0': 'warn',
         '2.0': 'error',
     }),
    ('R14', 'module.exports 引用',
     r'module\.exports',
     ('AirScript 中 module 未定义；导出逻辑放 try/catch（Node 导出 / '
     'AirScript catch 自动运行）'),
     '实测', {
         '1.0': 'warn',
         '2.0': 'error',
     }),
    ('R15', 'exports 赋值',
     r'\bexports\s*=',
     'AirScript 中 exports 是陷阱变量；不要在产物脚本里赋值 exports',
     '实测', {
         '1.0': 'warn',
         '2.0': 'error',
     }),
    ('R16', 'define( 调用',
     r'\bdefine\s*\(',
     'AirScript 中 define 未定义；去掉 AMD 分支',
     '实测', {
         '1.0': 'warn',
         '2.0': 'error',
     }),
    ('R17', 'UMD 外壳',
     r'!function\s*\(\s*t\s*,\s*e\s*\)\s*\{',
     ('AirScript 顶层 this=undefined，UMD !function(t,e){...}(this,...) '
     '挂载失败；库改 var X = function(){...}() 直接赋值'),
     '实测', {
         '1.0': 'warn',    # 1.0 顶层 this 行为未实测, 保守
         '2.0': 'error',
     }),
    ('R18', 'UMD this 挂载',
     r'\}\s*\(\s*this\s*,',
     '同上：this 在 AirScript 顶层为 undefined',
     '实测', {
         '1.0': 'warn',
         '2.0': 'error',
     }),
    ('R19', 'require( 调用',
     r'\brequire\s*\(',
     'AirScript 无 Node require；库内 require("crypto") 检测必须剥离',
     '实测', {
         '1.0': 'warn',
         '2.0': 'error',
     }),
    ('R20', 'new Function / eval（代码生成）',
     r'\bnew\s+Function\b|\beval\s*\(',
     ('AirScript 2.0 实测 Function/eval 全局不存在（typeof 抛 '
     'ReferenceError: Function is not defined），代码生成不可用'),
     '实测', {
         '1.0': 'error',
         '2.0': 'error',
     }),

    # ===== HTTP API 官方限制 =====
    ('R30', 'URL 带端口号',
     r'HTTP\.(fetch|get|post|put|delete)\s*\(\s*[\'"][^\'"]*:\d+',
     'AirScript 网络 API 只允许无端口号的域名（官方 HTTP 文档明确）',
     '官方', {
         '1.0': 'error',
         '2.0': 'error',
     }),
    ('R31', 'content-type 带 charset',
     r'charset\s*=\s*UTF-?8',
     ('AirScript 请求头 content-type 不能带 charset=UTF-8'
     '（社区实测会被拒，asign 转换链剥离）'),
     '社区', {
         '1.0': 'error',
         '2.0': 'error',
     }),
    ('R32', 'timeout 越界',
     r'timeout\s*:\s*(\d+)',
     ('AirScript HTTP timeout 实测 999999 无异常（越界被静默忽略，'
     '不报错不回退；0~60000 为推荐范围）'),
     '实测', {
         '1.0': 'warn',
         '2.0': 'warn',
     }),

    # ===== 数组/响应行为（社区实测） =====
    ('R40', 'Array.from 第二参数',
     r'Array\.from\s*\([^)]*,\s*[^)]+\)',
     ('AirScript 的 Array.from 忽略第二参数（填充值恒为 {}），'
     '与 ECMAScript 不一致，避免使用'),
     '社区', {
         '1.0': 'warn',
         '2.0': 'ok',   # Array.from 第二参数已实测有效(2026-12-04 t_runtime.js)
     }),
    ('R41', 'console.log 传 Error 对象',
     r'console\.log\s*\(\s*(e|err|error|exception|errObj|e2)\s*[,\)]',
     ('AirScript 的 console.log 不支持输出 Error 对象，'
     '需 JSON.stringify / error.message 转字符串（asign 转换链加 .message）'),
     '社区', {
         '1.0': 'warn',
         '2.0': 'warn',   # 实测: 不炸但输出 {} 无信息, 调试需 error.message
     }),
    ('R42', 'async/await 残留',
     r'\basync\s+function|\basync\s*\(|\bawait\b',
     ('AirScript API 全部同步调用（官方开发规范）；'
     'asign 转换链直接剥离 async/await 关键字；2.0 官方声称支持'),
     '官方+社区', {
         '1.0': 'error',
         '2.0': 'ok',   # async/await 均已实测支持(2026-12-04 t_async/t_await.js)
     }),
    ('R33', 'Range.Text 赋值',
     r'\.Text\s*=\s*[^=]',
     ('AirScript 2.0 的 Range.Text 是只读属性，赋值抛 '
     'TypeError: Cannot redefine property: Text；'
     '只用 .Value2 = 写入，.Text 仅读取'),
     '实测', {
         '1.0': 'warn',    # 1.0 是否只读未确认
         '2.0': 'error',
     }),
    ('R34', 'Range.Value 赋值',
     r'\.Value\s*=\s*[^=]',
     ('AirScript 2.0 的 Range.Value 是只读属性，赋值抛 '
     'TypeError: Cannot redefine property: Value；'
     '只用 .Value2 = 写入，.Value 仅读取'),
     '实测', {
         '1.0': 'warn',
         '2.0': 'error',
     }),
    ('R35', 'window 全局引用',
     r'\bwindow\b',
     ('AirScript 沙箱无 window 全局对象，引用抛 '
     'ReferenceError: window is not defined；'
     '库内 typeof window 检测必须剥离'),
     '实测', {
         '1.0': 'warn',
         '2.0': 'error',
     }),
    ('R36', 'global 全局引用',
     r'\bglobal\b',
     ('AirScript 沙箱无 global 全局对象（Node.js 专属），'
     '引用抛 ReferenceError: global is not defined；'
     '库内 typeof global 检测必须剥离'),
     '实测', {
         '1.0': 'warn',
         '2.0': 'error',
     }),

    # ===== 2026-12-09/12-10 生产回填（聚合签到八渠道每日运行踩坑） =====
    ('R43', 'escape/unescape 遗留函数',
     r'(?<!\.)\b(unescape|escape)\s*\(',
     ('AirScript 沙箱没有 escape/unescape 遗留全局函数（浏览器同代遗留，'
     'Node 有 → 本地验证通过、线上 ReferenceError）；'
     '经典 MD5 的 UTF-8 编码技巧 unescape(encodeURIComponent(x)) '
     '改纯标准实现：encodeURIComponent 后手工还原 %XX 字节'),
     '实测', {
         '1.0': 'warn',   # 1.0 未实测, 保守
         '2.0': 'error',  # 2026-12-10 甬派农场生产实测: ReferenceError: unescape is not defined
     }),
    ('R44', 'Accept-Encoding gzip',
     r'(?i)accept-encoding[\'"]?\s*:\s*[\'"]?\s*gzip',
     ('AirScript 网络 API 不解压 gzip 响应，请求头带 accept-encoding: gzip '
     '会收到乱码（二进制压缩体直接当文本返回）；改 identity 或不传该头'),
     '实测', {
         '1.0': 'warn',
         '2.0': 'error',  # 2026-12-09 生产实测: 甬派 8 处 + SMZDM 响应乱码根因
     }),
    ('R45', 'HTTP.fetch data 字段',
     r'HTTP\.fetch\s*\([^()]*(?:\([^()]*\)[^()]*)*?\bdata\s*:',
     ('HTTP.fetch 的 form POST data 字段实测记录矛盾：2026-12-04 某请求 '
     'data 不生效（服务端收不到参数），但 2026-12-10 生产中 WB 签到用 '
     'data 正常工作——行为可能依赖 content-type/版本。用 data 传 form '
     '参数必须真机验证到达，优先 body + '
     'Content-Type: application/x-www-form-urlencoded；'
     '注意 opts 经变量中转或对象嵌套超一层时本规则检测不到'),
     '实测', {
         '1.0': 'warn',
         '2.0': 'warn',
     }),
    ('R46', 'Sheets.Add 建表',
     r'Sheets\.Add\s*\(',
     ('Sheets.Add 在 AirScript 2.0 实测建表不生效（签名未经验证，静默失败；'
     '2026-12-10 生产：建表脚本跑两次未创建分表）。'
     '改手动建固定名称表 + Application.Sheets.Item("表名") 引用'),
     '实测', {
         '1.0': 'warn',
         '2.0': 'warn',
     }),
    ('R47', '__dirname/__filename',
     r'\b(__dirname|__filename)\b',
     ('AirScript 无 CommonJS 模块变量 __dirname/__filename，'
     '引用抛 ReferenceError（Node 本地测试有 → 本地过线上挂）；'
     '路径相关逻辑改相对路径或配置项'),
     '实测', {
         '1.0': 'warn',
         '2.0': 'error',
     }),
]

# 沙箱陷阱变量：typeof 返回非 undefined 但直接访问抛 ReferenceError（2.0 实测）
# 2026-12-08 探测证实: 全部 THROWS ReferenceError
# 2026-12-10 扩充: 生产回填(unescape/escape) + Node 泄漏屏蔽(crypto/setImmediate/
# clearImmediate) —— 沙箱跑在 Node 里, 这些全局 Node 自带而 AirScript 没有,
# 不屏蔽会导致"沙箱通过线上挂"(12-10 甬派农场 unescape 事故根因)
# 注: __dirname/__filename 是 CJS 模块作用域变量, 无法用 defineProperty 屏蔽,
#     由沙箱 ESM 化(.mjs)消除; lint 侧由 R47 检测
TRAP_VARS = ['self', 'exports', 'define', 'module', 'window', 'global', 'process',
             'require', 'Function', 'eval', 'document', 'navigator', 'location',
             'XMLHttpRequest', 'fetch', 'Console', 'EvalError', 'setInterval',
             'unescape', 'escape', 'crypto', 'setImmediate', 'clearImmediate']

# 沙箱禁用的代码生成入口（覆写后抛 EvalError，模拟官方行为）
CODEGEN_BLOCKED = ['Function', 'eval']

# 官方全局对象（沙箱需提供桩）
GLOBALS = {
    'Application': '文档 OpenAPI 对象（Sheets/ActiveSheet/Range 等）',
    'Context': '脚本运行上下文（argv/x，自动化/Webhook 入参）',
    'HTTP': '网络 API（fetch/get/post/put/delete，同步）',
    'Console': '日志（log/info/warn/error）',
    'Time': '时间（sleep）',
    'Crypto': '加密（MD5/SHA/HMAC/Buffer）',
    'KSDrive': '云文档 API（需添加服务）',
}
