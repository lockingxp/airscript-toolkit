"""
test_lint_rules.py —— lint 规则回归套件

每条规则: 正例(应报) + 反例(不应报)。规则表改动后跑一遍防回归:
  python tests/test_lint_rules.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from airscript_lint import check

PASS = 0
FAIL = 0


def assert_rule(rid, src, version, should_fire, note=''):
    """断言规则 rid 在 src/version 下是否按预期触发。"""
    global PASS, FAIL
    findings = check(src, version)
    fired = [f for f in findings if f['rule'] == rid]
    ok = (len(fired) > 0) if should_fire else (len(fired) == 0)
    if ok:
        PASS += 1
    else:
        FAIL += 1
        print(f'  [FAIL] {rid} {note}: 预期{"触发" if should_fire else "不触发"}, '
              f'实际 {len(fired)} 处 {"; ".join(str(f["line"]) for f in fired)}')


# ---------- R01 class ----------
assert_rule('R01', 'class Foo {}\n', '1.0', True)
assert_rule('R01', 'class Foo {}\n', '2.0', False)   # 2.0 已实测支持
assert_rule('R01', 'var o = {};\n', '1.0', False)

# ---------- R02 对象方法简写 ----------
assert_rule('R02', 'var o = { greet() { console.log(1); } };\n', '1.0', True)
assert_rule('R02', 'var o = { greet() { console.log(1); } };\n', '2.0', False)
assert_rule('R02', 'var x = { if (y) { return 1; } };\n', '1.0', False)  # 控制块不误报
assert_rule('R02', 'var o = {\n  sayHello() {\n    console.log(1);\n  }\n};\n', '1.0', True)  # 多行简写

# ---------- R03 import/export ----------
assert_rule('R03', 'import "x";\n', '1.0', True)
assert_rule('R03', 'import "x";\n', '2.0', True)   # 2.0 实测也不支持
assert_rule('R03', 'export default 1;\n', '2.0', True)

# ---------- R04 可选链 ----------
assert_rule('R04', 'var v = o?.x;\n', '1.0', True)
assert_rule('R04', 'var v = o?.x;\n', '2.0', False)  # 2.0 实测支持

# ---------- R05 await ----------
assert_rule('R05', 'await 1;\n', '1.0', True)
assert_rule('R05', 'await 1;\n', '2.0', False)   # 2.0 实测支持

# ---------- R06 yield ----------
assert_rule('R06', 'function* g() { yield 1; }\n', '1.0', True)
assert_rule('R06', 'function* g() { yield 1; }\n', '2.0', False)  # 2.0 实测支持

# ---------- R07 new Promise ----------
assert_rule('R07', 'var p = new Promise(function(r){ r(1); });\n', '1.0', True)
assert_rule('R07', 'var p = new Promise(function(r){ r(1); });\n', '2.0', False)

# ---------- R10-R19 陷阱变量(各自正例) ----------
assert_rule('R10', 'var x = typeof self;\n', '2.0', True)
assert_rule('R11', 'var x = typeof module;\n', '2.0', True)
assert_rule('R12', 'var x = typeof exports;\n', '2.0', True)
assert_rule('R13', 'var x = typeof define;\n', '2.0', True)
assert_rule('R14', 'module.exports = { a: 1 };\n', '2.0', True)
assert_rule('R15', 'exports = x;\n', '2.0', True)
assert_rule('R16', 'define(function() {});\n', '2.0', True)
assert_rule('R17', '!function(t, e) {\n}.call(this);\n', '2.0', True)
assert_rule('R18', '}(this, factory);\n', '2.0', True)  # UMD 尾部 (this,
assert_rule('R19', 'var c = require("crypto");\n', '2.0', True)
assert_rule('R14', 'try { module.exports = { a: 1 }; } catch (e) {}\n', '2.0', False)  # try 豁免

# ---------- R20 new Function/eval ----------
assert_rule('R20', 'var f = new Function("return 1");\n', '1.0', True)
assert_rule('R20', 'var f = new Function("return 1");\n', '2.0', True)
assert_rule('R20', 'eval("1+1");\n', '2.0', True)

# ---------- R30 URL 端口 ----------
assert_rule('R30', 'var r = HTTP.get("https://example.com:8080/x");\n', '2.0', True)
assert_rule('R30', 'var r = HTTP.get("https://example.com/x");\n', '2.0', False)
assert_rule('R30', '// see https://example.com:8080 docs\nvar r = HTTP.get("https://ok.com");\n', '2.0', False)  # 注释不误报

# ---------- R31 charset ----------
assert_rule('R31', 'var h = { "content-type": "application/json;charset=UTF-8" };\n', '2.0', True)
assert_rule('R31', '// charset=UTF-8 in old api\nvar h = { "content-type": "application/json" };\n', '2.0', False)  # 注释不误报

# ---------- R32 timeout 越界 ----------
assert_rule('R32', 'var r = HTTP.get("https://x.com", { timeout: 70000 });\n', '2.0', True)
assert_rule('R32', 'var r = HTTP.get("https://x.com", { timeout: 5000 });\n', '2.0', False)

# ---------- R40 Array.from 第二参数 ----------
assert_rule('R40', 'var a = Array.from({ length: 3 }, function (v, i) { return i; });\n', '1.0', True)  # 1.0 无效; 2.0 实测已支持
assert_rule('R40', 'var a = Array.from({ length: 3 });\n', '2.0', False)

# ---------- R41 console.log(Error) ----------
assert_rule('R41', 'try { null.x; } catch (e) { console.log(e); }\n', '2.0', True)
assert_rule('R41', 'try { null.x; } catch (e) { console.log(e.message); }\n', '2.0', False)
assert_rule('R41', 'try { null.x; } catch (err) { console.log("err:", err); }\n', '2.0', False)  # 带字符串前缀不匹配

# ---------- R42 async ----------
assert_rule('R42', 'async function f() {}\n', '1.0', True)
assert_rule('R42', 'async function f() {}\n', '2.0', False)  # 2.0 实测支持

# ---------- 字符串/注释消误报总检 ----------
assert_rule('R19', '// require("crypto") in docs\nvar x = 1;\n', '2.0', False)
assert_rule('R15', '// exports = something in comment\nvar x = 1;\n', '2.0', False)
assert_rule('R01', '// class Foo in docs\nvar x = 1;\n', '1.0', False)

# ---------- R43 escape/unescape（2026-12-10 甬派农场生产回填） ----------
assert_rule('R43', 'var x = unescape("%E4%B8%AD");\n', '2.0', True)
assert_rule('R43', 'var x = escape("中");\n', '2.0', True)
assert_rule('R43', 'var x = md5(unescape(encodeURIComponent(s)));\n', '2.0', True)
# polyfill 豁免: 文件内定义了 unescape/escape 则调用不报
assert_rule('R43', 'var unescape = decodeURIComponent;\nvar x = unescape(s);\n', '2.0', False)
assert_rule('R43', 'var escape = encodeURIComponent;\nvar x = escape(s);\n', '2.0', False)
# 方法调用 .escape( 不误报（lookbehind 排除）
assert_rule('R43', 'var x = obj.escape(y);\n', '2.0', False)
assert_rule('R43', 'var x = obj.unescape(y);\n', '2.0', False)
# 字符串/注释里的 unescape( 不误报
assert_rule('R43', 'console.log("unescape is not defined");\n', '2.0', False)
assert_rule('R43', '// unescape(x) in docs\nvar x = 1;\n', '2.0', False)

# ---------- R44 Accept-Encoding gzip（2026-12-09 甬派/SMZDM 乱码回填） ----------
assert_rule('R44', 'var h = { "accept-encoding": "gzip" };\n', '2.0', True)
assert_rule('R44', 'var h = { "Accept-Encoding": "gzip, deflate" };\n', '2.0', True)
assert_rule("R44", "var h = { 'accept-encoding': 'gzip' };\n", '2.0', True)
assert_rule('R44', 'var h = { "accept-encoding": "identity" };\n', '2.0', False)
assert_rule('R44', '// gzip 提示注释\nvar h = { "accept": "json" };\n', '2.0', False)  # 注释不误报

# ---------- R45 HTTP.fetch data 字段（12-04/12-10 矛盾证据, warn） ----------
assert_rule('R45', 'var r = HTTP.fetch(url, { method: "post", data: body });\n', '2.0', True)
assert_rule('R45', 'var r = HTTP.fetch(url, { body: body });\n', '2.0', False)
assert_rule('R45', 'var r = HTTP.fetch(url, { data: "" });\n', '2.0', False)  # 空串豁免
assert_rule("R45", "var r = HTTP.fetch(url, { data: '' });\n", '2.0', False)  # 空串豁免
assert_rule('R45', 'var r = HTTP.get(url);\n', '2.0', False)

# ---------- R46 Sheets.Add（2026-12-10 日志分表回填） ----------
assert_rule('R46', 'Application.Sheets.Add("新表");\n', '2.0', True)
assert_rule('R46', 'var sh = Application.Sheets.Item("总控");\n', '2.0', False)

# ---------- R47 __dirname/__filename（CJS 泄漏） ----------
assert_rule('R47', 'var p = __dirname + "/x.js";\n', '2.0', True)
assert_rule('R47', 'var p = __filename;\n', '2.0', True)
assert_rule('R47', 'var dirname = "x";\n', '2.0', False)  # 普通变量名不误报

print('== lint 规则回归 ==')
print(f'  PASS {PASS} / FAIL {FAIL}')
sys.exit(1 if FAIL else 0)
