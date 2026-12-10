"""
airscript_sandbox.py —— AirScript 运行时沙箱（准确层）

用法:
  python airscript_sandbox.py <script.js>      # 完整仿真执行

原理: Python 驱动 + Node 引擎执行。
  wrapper 在用户脚本之前定义好 AirScript 全局对象桩
  (Application/Context/HTTP/Console/Time/Crypto) 和沙箱陷阱
  (self/exports/define/module: typeof 认为存在但直接访问抛
  ReferenceError; setter 放行 var self = this || {} 兜底),
  并禁用代码生成 (Function/eval 抛 EvalError, 模拟官方
  "Code generation from strings disallowed")。
  用户脚本包在 try/catch 里同步执行, console 日志与 HTTP
  请求被收集, 异常带 message/kind/栈回传。

与 airscript_lint.py 的分工: lint 快(秒级扫已知模式),
sandbox 准(真跑一遍覆盖行为差异)。建议先 lint 再 sandbox。
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

from airscript_rules import CODEGEN_BLOCKED, TRAP_VARS

WRAPPER_HEAD = r"""
// ===== AirScript 沙箱 wrapper head (由 airscript_sandbox.py 生成) =====
// ESM 执行(.mjs): 消除 CJS 模块作用域泄漏(__dirname/__filename 在 CJS 里
// 是包装函数参数, defineProperty 屏蔽不了; ESM 天然不存在这两个标识符)。
// 2026-12-10 保真度修复: Node 全局泄漏(unescape/escape/crypto/setImmediate/
// clearImmediate)由 TRAP_VARS 数据驱动屏蔽, 否则沙箱通过线上挂
// (12-10 甬派农场 unescape 事故根因)。
import { createHash as __ncCreateHash, createHmac as __ncCreateHmac } from 'crypto';
import { Buffer as __NodeBuffer } from 'node:buffer';
var __logs = [];
var __http = [];

function __stringify(a) {
  try {
    if (a instanceof Error) return a.message;
    if (typeof a === 'string') return a;
    return JSON.stringify(a);
  } catch (e) { return String(a); }
}
function __resp(status, body) {
  var text = typeof body === 'string' ? body : JSON.stringify(body);
  return {
    status: status,
    text: function () { return text; },
    json: function () { return JSON.parse(text); }
  };
}

// ---- Console 桩 ----
// 探测证实: Console(大写) THROWS ReferenceError, console(小写) 可用
// 用户代码经 runInThisContext 执行(全局作用域), console 必须挂 globalThis
globalThis.console = {
  log:   function () { __logs.push(['log',   Array.prototype.map.call(arguments, __stringify).join(' ')]); },
  info:  function () { __logs.push(['info',  Array.prototype.map.call(arguments, __stringify).join(' ')]); },
  warn:  function () { __logs.push(['warn',  Array.prototype.map.call(arguments, __stringify).join(' ')]); },
  error: function () { __logs.push(['error', Array.prototype.map.call(arguments, __stringify).join(' ')]); }
};
// Console(大写) 是陷阱变量——typeof THROWS ReferenceError(探测证实)
['Console'].forEach(function (t) {
  Object.defineProperty(globalThis, t, {
    get: function () { throw new ReferenceError(t + ' is not defined'); },
    configurable: true
  });
});

// ---- Application 桩(表格) ----
function __makeSheet(name) {
  var cells = {};
  return {
    __name: name,
    Range: function (addr) {
      if (!cells[addr]) cells[addr] = __makeCell();
      return cells[addr];
    },
    Activate: function () {}
  };
}
// Range cell: Value2 可读写，Text/Value 只读（赋值抛 TypeError，模拟 AirScript 2.0 实测）
// 探测证实: Value 读回 = function () { [native code] }（怪癖），Text 读回 = Value2 值
function __makeCell() {
  var store = { Value2: '', _text: '', _value: '' };
  var cell = {
    get Value2() { return store.Value2; },
    set Value2(v) { store.Value2 = v; },
    get Text() { return store._text || store.Value2; },
    get Value() { var f = function () {}; f.toString = function () { return 'function () { [native code] }'; }; return f; },
    MergeCells: false,
    ClearContents: function () { store.Value2 = ''; store._text = ''; }
  };
  // Text/Value setter 抛 TypeError（AirScript 2.0 只读属性实测, configurable=false 不可重定义）
  Object.defineProperty(cell, 'Text', {
    set: function () { throw new TypeError('Cannot redefine property: Text'); },
    configurable: false
  });
  Object.defineProperty(cell, 'Value', {
    set: function () { throw new TypeError('Cannot redefine property: Value'); },
    configurable: false
  });
  return cell;
}
var __sheetNames = __SHEET_NAMES__;
var __sheets = {};
__sheetNames.forEach(function (n) { __sheets[n] = __makeSheet(n); });
globalThis.Application = ({
  Sheets: {
    Item: function (n) {
      if (!__sheets[n]) throw new Error('沙箱缺少工作表: ' + n);
      return __sheets[n];
    }
  },
  ActiveSheet: __sheets['总控']
});

// ---- Context 桩 ----
globalThis.Context = { argv: {}, x: null };

// ---- HTTP 桩(记录请求, 返回通用成功响应; 沙箱不发真实网络) ----
globalThis.HTTP = ({
  fetch:  function (url, opts) { __http.push({ m: 'fetch',  url: String(url) }); return __resp(200, { code: 0, data: {} }); },
  get:    function (url, opts) { __http.push({ m: 'get',    url: String(url) }); return __resp(200, { code: 0, data: {} }); },
  post:   function (url, b, o) { __http.push({ m: 'post',   url: String(url) }); return __resp(200, { code: 0, data: {} }); },
  put:    function (url, b, o) { __http.push({ m: 'put',    url: String(url) }); return __resp(200, { code: 0, data: {} }); },
  delete: function (url, o)    { __http.push({ m: 'delete', url: String(url) }); return __resp(200, { code: 0, data: {} }); }
});

// ---- Time 桩 ----
globalThis.Time = { sleep: function (ms) {} };

// ---- Crypto 桩 ----
// 2026-12-08 实测: Crypto 对象存在但 MD5/SHA1/SHA256/HMAC/Buffer/AES/RSA/Base64 全部 undefined
// (可能需在编辑器添加「Crypto」服务后才可用; 产物脚本均用顶层 MD5()/内联 md5, 不依赖 Crypto.*)
// 严格按探测结果: Crypto 是空对象, 所有方法 undefined
globalThis.Crypto = {};

// ---- KSDrive 桩(云文档服务未添加时应报错) ----
globalThis.KSDrive = ({
  openFile: function () { throw new Error('高级服务:云文档 未添加!请点击上方服务按钮添加对应服务。'); },
  listFiles: function (opts) { return { files: [], filesInfo: [] }; },
  createFile: function (type, opts) { return 'https://www.wps.com/l/mock'; },
  FileType: { AP: 'AP', KSheet: 'KSheet', ET: 'ET', DB: 'DB' }
});

// ---- 顶层全局别名(官方 2.0 文档示例直接使用, 不走 Application. 前缀) ----
globalThis.ActiveSheet = globalThis.Application.ActiveSheet;
globalThis.Selection = ({
  Cells: function (row, col) { return { Value2: '', Text: '' }; },
  Row: 1,
  Column: 1
});
// Crypto 顶层函数别名(官方文档: MD5/SHA/HMAC 直接调用)
// Crypto.* 全部 undefined(探测证实), 但顶层 MD5/SHA1/SHA256/HMAC 可用(产物依赖)
globalThis.MD5 = function (s) { return __ncCreateHash('md5').update(String(s), 'utf8').digest('hex'); };
globalThis.SHA1 = function (s) { return __ncCreateHash('sha1').update(String(s), 'utf8').digest('hex'); };
globalThis.SHA256 = function (s) { return __ncCreateHash('sha256').update(String(s), 'utf8').digest('hex'); };
globalThis.HMAC = function (key, s, alg) {
  return __ncCreateHmac(alg || 'sha256', String(key)).update(String(s), 'utf8').digest('hex');
};
globalThis.Buffer = function (s) { return __NodeBuffer.from(String(s), 'utf8'); };

// ---- 保存 process 引用(在 TRAP_NAMES 注入前, 避免 process 被定义为陷阱后无法访问) ----
var __processRef = process;

// ---- 沙箱陷阱变量: typeof 认为存在, 直接访问抛 ReferenceError ----
// setter 放行: 允许 var self = this || {}; 兜底赋值(实测有效)
__TRAP_NAMES__.forEach(function (t) {
  var store;
  Object.defineProperty(globalThis, t, {
    get: function () {
      if (store !== undefined) return store;
      throw new ReferenceError(t + ' is not defined');
    },
    set: function (v) { store = v; },
    configurable: true
  });
});
// require: ESM 迁移后 wrapper 自身已不使用, 但仍定义为陷阱(AirScript 无 require)
Object.defineProperty(globalThis, 'require', {
  get: function () { throw new ReferenceError('require is not defined'); },
  configurable: true
});

// ---- Function/eval：AirScript 2.0 实测为 ReferenceError（全局不存在，2026-12-08 探测证实）----
// 探测证实 typeof Function / typeof eval 均 THROWS ReferenceError，非 EvalError
['Function', 'eval'].forEach(function (name) {
  Object.defineProperty(globalThis, name, {
    get: function () { throw new ReferenceError(name + ' is not defined'); },
    configurable: true
  });
});

// ---- 探测证实 THROWS 的其他全局(document/navigator/location/XMLHttpRequest/fetch/EvalError) ----
['document', 'navigator', 'location', 'XMLHttpRequest', 'fetch', 'EvalError'].forEach(function (name) {
  Object.defineProperty(globalThis, name, {
    get: function () { throw new ReferenceError(name + ' is not defined'); },
    configurable: true
  });
});

// window/global/process 已由 __TRAP_NAMES__ 注入定义为陷阱(探测证实 THROWS ReferenceError)
// __processRef 已在 TRAP_NAMES 注入前保存

// ---- 定时器：AirScript 2.0 实测 setTimeout/clearTimeout 存在(function)，setInterval 不存在(ReferenceError) ----
globalThis.setTimeout = function (fn, ms) { return 0; };
globalThis.clearTimeout = function (id) {};
// setInterval 不打桩——实测 ReferenceError: setInterval is not defined

// ---- Array.from：实测第二参数有效（返回 [0,1,2]），无需打桩 ----

// ---- console.log(Error) 桩(社区实测: 不崩但输出 {}) ----
var __origConsoleLog = console.log;
console.log = function () {
  for (var i = 0; i < arguments.length; i++) {
    if (arguments[i] instanceof Error) {
      __origConsoleLog.call(console, '[Error: ' + (arguments[i].message || '') + ']');
      return;
    }
  }
  __origConsoleLog.apply(console, arguments);
};
"""

WRAPPER_TAIL = r"""
// ===== 用户脚本结束, 收集结果 =====
} catch (e) {
  __logs.push(['error', '未捕获异常: ' + __stringify(e)]);
  globalThis.__sandboxResult = {
    ok: false,
    error: {
      message: String(e && e.message || e),
      kind: __KIND__(e),
      stack: String(e && e.stack || '').split('\n').slice(0, 6).join('\n')
    },
    logs: __logs,
    http: __http
  };
}
if (!globalThis.__sandboxResult) {
  globalThis.__sandboxResult = { ok: true, logs: __logs, http: __http, error: null };
}
// 注意: console 已被桩遮蔽, 结果协议必须走 process.stdout
__processRef.stdout.write('__SANDBOX_RESULT__' + JSON.stringify(globalThis.__sandboxResult) + '\n');
"""


def build_full_script(user_src, version='2.0'):
    """拼接 wrapper + 用户脚本 + 结果收集。

    version: '1.0' / '2.0'
      - 2.0: 注入沙箱陷阱变量(实测确认 self/exports/define/module typeof 陷阱)
      - 1.0: 不注入陷阱(官方未确认 1.0 是否存在; 若脚本依赖 self 等全局
        变量, 注入会造成误报) —— 解析级语法限制由 lint 负责, 沙箱只管运行时

    用户代码经 IIFE + "use strict" 包装执行——实测确认金山文档编辑器
    把用户代码包进 "use strict";(function(){...})()。这带来两个真实语义:
    ① 顶层 this = undefined(IIFE 里 this 未绑定); ② 用户 var 声明
    不泄漏到全局(函数作用域)。仿真必须复刻, 否则沙箱与真环境行为分叉。
    之前用 vm.runInThisContext 直接执行会漏掉这两点。
    """
    head = (WRAPPER_HEAD
            .replace('__SHEET_NAMES__', json.dumps(
                ['总控', 'WB签到', 'ima签到', 'wps', 'CONFIG', 'PUSH', 'EMAIL',
                 '网易云签到', '酷狗概念版', '小米步数', 'SMZDM', '起点读书',
                 '爱奇艺', 'Bilibili', '天翼AI', '甬派', '腾讯视频', '书生端砚'],
                ensure_ascii=False))
            .replace('__TRAP_NAMES__', json.dumps(TRAP_VARS if version == '2.0' else []))
            .replace('__CODEGEN_BLOCKED__', json.dumps(CODEGEN_BLOCKED)))
    # kind 判定: 陷阱变量引用 vs 普通运行时错误
    # 词边界匹配(indexOf+前后字符判断, 避免 RegExp \b 的多层转义地狱):
    # 'Cannot redefine property' 不能因含 'define' 被误判为 trap
    kind_expr = (
        "(function(e){var msg=String(e&&e.message||'');"
        "function isW(c){return /[A-Za-z0-9_$]/.test(c);}"
        "for(var k=0;k<__TRAP_NAMES__.length;k++){var t=__TRAP_NAMES__[k];"
        "var i=msg.indexOf(t);"
        "while(i>=0){var b=i>0?msg[i-1]:'';var a=i+t.length<msg.length?msg[i+t.length]:'';"
        "if(!isW(b)&&!isW(a))return true;i=msg.indexOf(t,i+1);}}"
        "return false;})(e)?'trap':'runtime'"
    ).replace('__TRAP_NAMES__', json.dumps(TRAP_VARS))
    tail = WRAPPER_TAIL.replace('__KIND__(e)', '(' + kind_expr + ')')
    # 用户源码字面注入 IIFE(复刻编辑器: 源码文本直接包进
    # "use strict";(function(){...})(), 不走 eval——eval 已被沙箱禁用)
    return (head
            + 'try {\n'
            + '  (function() {\n'
            + '    "use strict";\n'
            + user_src + '\n'
            + '  })();\n'
            + tail)


def run_sandbox(script_path, version='2.0', timeout=120):
    """执行沙箱, 返回 (ok, result_dict)。"""
    with open(script_path, 'r', encoding='utf-8') as f:
        user_src = f.read()
    full = build_full_script(user_src, version)

    with tempfile.NamedTemporaryFile('w', suffix='.mjs', delete=False,
                                     encoding='utf-8',
                                     dir=tempfile.gettempdir()) as tf:
        tf.write(full)
        tmp_path = tf.name
    try:
        # returncode 不作为成功判据: 结果走 stdout 协议(__SANDBOX_RESULT__),
        # node 非零退出可能是脚本自身 console.error — 有意不检查 check
        proc = subprocess.run(  # noqa: PLW1510
            ['node', tmp_path],
            capture_output=True, text=True,
            encoding='utf-8', errors='replace',
            timeout=timeout, cwd=os.path.dirname(os.path.abspath(__file__)))
    except subprocess.TimeoutExpired:
        return False, {'ok': False,
                       'error': {'message': f'沙箱执行超时({timeout}s)',
                                 'kind': 'timeout'}}
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

    result = None
    for line in reversed(proc.stdout.split('\n')):
        if line.startswith('__SANDBOX_RESULT__'):
            try:
                result = json.loads(line[len('__SANDBOX_RESULT__'):])
            except ValueError:
                result = None
            break
    if result is None:
        return False, {
            'ok': False,
            'error': {'message': (proc.stderr or proc.stdout or '未知崩溃').strip()[:500],
                      'kind': 'crash', 'node_rc': proc.returncode}}
    return bool(result.get('ok')), result


def main():
    ap = argparse.ArgumentParser(description='AirScript 运行时沙箱')
    ap.add_argument('script', help='待仿真的 .js 文件')
    ap.add_argument('--ver', choices=['1.0', '2.0'], default='2.0',
                    help='目标 AirScript 版本(1.0 不注入陷阱变量)')
    ap.add_argument('--timeout', type=int, default=120, help='执行超时秒数')
    args = ap.parse_args()

    ok, result = run_sandbox(args.script, version=args.ver,
                             timeout=args.timeout)

    print(f'== AirScript 沙箱仿真: {args.script} (目标版本: {args.ver}) ==')
    if ok:
        print('  [PASS] 脚本在仿真环境中完整执行, 无环境错误')
        logs = result.get('logs') or []
        if logs:
            print('  -- console 输出前 10 行 --')
            for entry in logs[:10]:
                print(f'  | [{entry[0]}] {entry[1][:110]}')
            if len(logs) > 10:
                print(f'  | ... 共 {len(logs)} 行')
        http_log = result.get('http') or []
        if http_log:
            print(f'  HTTP 请求 {len(http_log)} 次(桩响应, 未真发)')
        sys.exit(0)

    err = result.get('error') or {}
    print('  [FAIL] [{}] {}'.format(err.get('kind', 'runtime'),
                                err.get('message', '未知错误')))
    if err.get('stack'):
        print('         栈: {}'.format(err['stack'].replace('\n', '\n         ')))
    if err.get('kind') == 'trap':
        print('         -> 陷阱变量引用, 用 airscript_lint.py 定位行号')
    sys.exit(1)


if __name__ == '__main__':
    main()
