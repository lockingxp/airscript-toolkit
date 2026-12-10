"""
test_sandbox_fidelity.py —— 沙箱保真度回归套件

核心命题: 沙箱跑在 Node 里, Node 自带而 AirScript 没有的全局必须屏蔽,
否则「沙箱通过、线上挂」(2026-12-10 甬派农场 unescape 事故根因)。

运行: python tests/test_sandbox_fidelity.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from airscript_sandbox import run_sandbox

PASS = 0
FAIL = 0
TMP = os.path.join(os.path.dirname(os.path.abspath(__file__)), '_fidelity_case.js')


def run_case(name, src, expect_ok, expect_kind=None, expect_msg_contains=None):
    """执行一段源码, 断言 ok/kind/message。"""
    global PASS, FAIL
    with open(TMP, 'w', encoding='utf-8', newline='\n') as f:
        f.write(src)
    ok, result = run_sandbox(TMP, version='2.0')
    err = result.get('error') or {}
    ok_match = (ok == expect_ok)
    kind_match = (expect_kind is None) or (err.get('kind') == expect_kind)
    msg_match = True
    if expect_msg_contains:
        msg_match = expect_msg_contains in str(err.get('message', ''))
    if ok_match and kind_match and msg_match:
        PASS += 1
        print(f'  [PASS] {name}')
    else:
        FAIL += 1
        print(f'  [FAIL] {name}: ok={ok}(期望{expect_ok}) kind={err.get("kind")}'
              f'(期望{expect_kind}) msg={str(err.get("message"))[:80]!r}')


# ---------- Node 泄漏全局屏蔽（沙箱必须报 ReferenceError） ----------
LEAK_CASES = [
    ('unescape 调用', "var x = unescape('%41');", 'unescape'),
    ('escape 调用', "var x = escape('中');", 'escape'),
    ('crypto 全局', "crypto.getRandomValues(new Uint8Array(1));", 'crypto'),
    ('setImmediate', "setImmediate(function(){});", 'setImmediate'),
    ('clearImmediate', "clearImmediate(1);", 'clearImmediate'),
    # __dirname/__filename: ESM 天然不存在, 抛原生 ReferenceError(与线上一致), kind=runtime
    ('__dirname', "var d = __dirname;", '__dirname'),
    ('__filename', "var f = __filename;", '__filename'),
    ('require 调用', "require('fs');", 'require'),
]
for name, stmt, marker in LEAK_CASES:
    run_case(name, stmt + '\n', False, None, marker)

# ---------- AirScript 原生陷阱变量（既有行为不回归） ----------
run_case('self 访问抛 trap', "var x = self;", False, 'trap', 'self')
run_case('module 访问抛 trap', "var x = module;", False, 'trap', 'module')

# ---------- polyfill 放行（var 声明在 IIFE 内, 正常工作） ----------
run_case('unescape polyfill 可用',
         'var unescape = decodeURIComponent;\n'
         "console.log(unescape('%E4%B8%AD'));\n",
         True)
run_case('escape polyfill 可用',
         'var escape = encodeURIComponent;\n'
         "console.log(escape('中'));\n",
         True)

# ---------- 顶层 API 桩（既有行为不回归） ----------
run_case('MD5 顶层可用', "console.log(MD5('abc'));", True)
run_case('Application.Sheets.Item 可用',
         'var sh = Application.Sheets.Item("总控");\nsh.Range("A1").Value2 = "x";\n',
         True)
run_case('Range.Text 赋值抛 TypeError（只读实测）',
         'var sh = Application.Sheets.Item("总控");\nsh.Range("A1").Text = "x";\n',
         False, 'runtime', 'Text')

os.unlink(TMP)
print('== 沙箱保真度回归 ==')
print(f'  PASS {PASS} / FAIL {FAIL}')
sys.exit(1 if FAIL else 0)
