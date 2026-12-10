"""
airscript_convert.py —— 2.0 → 1.0 降级转换器

用法:
  python airscript_convert.py <script.js> [--out out.js]

转换链移植自 GitHub asign 项目 build/index.ts(实测有效的 1.0 适配方案):
  1. logger.error(x, e) → e.message 替换(console.log 不支持 Error 对象)
  2. 剥离 await 关键字(API 同步调用, await 无意义)
  3. 剥离 async 关键字(1.0 不支持 async function)
  4. content-type 剥离 charset=UTF-8(1.0 拒带 charset 请求头)
  5. 可选链 o?.x → o == null ? undefined : o.x(1.0 不支持 ?.)
  6. 对象方法简写 greet(){} → greet: function(){}(1.0 不支持)

注意: 这是保守的文本级转换, 复杂语义(深层嵌套可选链、
解构默认值等)可能转换不完美 —— 转换后必须过 lint --ver 1.0
+ 沙箱 --ver 1.0 双检, 仍有 FAIL 的手动修。
"""
import argparse
import re


def convert(src):
    """2.0 → 1.0 降级转换, 返回 (转换后源码, 变更记录列表)。"""
    changes = []
    out = src

    # 1. console.log(x, e) / console.error(x, e) → e.message
    def _err_msg(m):
        changes.append(f'error 对象 → .message: 行 {out[:m.start()].count(chr(10)) + 1}')
        return m.group(1) + m.group(2) + '.message' + m.group(3)
    out = re.sub(r'(console\.(?:log|error|info|warn)\([^,]*,\s*)(e|err|error|exception)(\s*\)?)',
                 _err_msg, out)

    # 2. 剥离 await(保留行结构)
    n_await = len(re.findall(r'\bawait\b', out))
    if n_await:
        out = re.sub(r'\bawait\s+', '', out)
        changes.append(f'剥离 await x {n_await} 处')

    # 3. 剥离 async(async function → function)
    n_async = len(re.findall(r'\basync\s+function\b', out))
    if n_async:
        out = re.sub(r'\basync\s+function\b', 'function', out)
        changes.append(f'剥离 async function x {n_async} 处')

    # 4. content-type 剥离 charset
    n_charset = len(re.findall(r'charset\s*=\s*UTF-?8', out, re.IGNORECASE))
    if n_charset:
        out = re.sub(r'(application/[a-z+.-]+);\s?charset\s*=\s*UTF-?8', r'\1', out, flags=re.IGNORECASE)
        changes.append(f'剥离 charset x {n_charset} 处')

    # 5. 可选链 a?.b → (a == null ? undefined : a.b)(只匹配带 ? 的——
    #    普通 a.b 在 1.0 就合法, 不转换; 字符串里的域名误报由 lint 兜底提示)
    def _optchain(m):
        changes.append(f'可选链 → 显式判空: 行 {out[:m.start()].count(chr(10)) + 1}')
        return '(' + m.group(1) + ' == null ? undefined : ' + m.group(1) + '.' + m.group(2) + ')'
    out = re.sub(r'([A-Za-z_$][\w$]*)\?\.([A-Za-z_$][\w$]*)', _optchain, out)

    # 6. 对象方法简写 name() { → name: function() {
    def _shorthand(m):
        changes.append(f'方法简写 → function: 行 {out[:m.start()].count(chr(10)) + 1}')
        return m.group(1) + ': function' + m.group(2)
    out = re.sub(r'([,{]\s*)([A-Za-z_$][\w$]*)\s*(\([^)]*\))\s*\{', _shorthand, out)

    return out, changes


def main():
    ap = argparse.ArgumentParser(description='AirScript 2.0 → 1.0 降级转换器')
    ap.add_argument('script', help='待转换的 .js 文件')
    ap.add_argument('--out', help='输出文件(默认 <原名>.10.js)')
    args = ap.parse_args()

    with open(args.script, 'r', encoding='utf-8') as f:
        src = f.read()

    out, changes = convert(src)

    out_path = args.out or (args.script[:-3] + '.10.js' if args.script.endswith('.js')
                            else args.script + '.10.js')
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(out)

    print(f'== 2.0 → 1.0 转换: {args.script} ==')
    if not changes:
        print('  [INFO] 未发现需要转换的 2.0 语法(可能已是 1.0 兼容)')
    for c in changes:
        print(f'  [CONVERT] {c}')
    print(f'  输出: {out_path}')
    print(f'  -- 下一步: python airscript_lint.py {out_path} --ver 1.0 --')
    print(f'         python airscript_sandbox.py {out_path} --ver 1.0')


if __name__ == '__main__':
    main()
