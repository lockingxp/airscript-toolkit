"""
airscript_lint.py —— AirScript 静态检查器（快速层）

用法:
  python airscript_lint.py <script.js>              # 检查 1.0+2.0 规则
  python airscript_lint.py <script.js> --ver 2.0   # 只报 2.0 适用规则
  python airscript_lint.py <script.js> --json      # JSON 输出(供 CI/构建门禁)

设计: 兼顾正确率与速度
  - 纯 Python 正则, 万行脚本秒级完成
  - 先剥离注释/字符串再扫代码, 消除"字符串里的 require(" 类误报
  - try 块上下文豁免: try { module.exports = ... } 是刻意的跨环境写法, 不报
  - 2.0 存疑规则(R04/R05)默认 warn 不 error, 避免与官方"2.0 支持"宣传冲突
"""
import argparse
import json
import re
import sys

from airscript_rules import RULES


def strip_comments_and_strings(src):
    """返回 (剥离后的代码, 保留换行的掩码文本)。

    注释和字符串内容替换为等长的掩码字符（保行号对齐），
    只扫掩码文本 = 只扫真实代码, 消除字符串/注释里的误报。
    """
    out = []
    i = 0
    n = len(src)
    while i < n:
        c = src[i]
        # 行注释 //
        if c == '/' and i + 1 < n and src[i + 1] == '/':
            j = src.find('\n', i)
            if j < 0:
                j = n
            out.append(' ' * (j - i))
            i = j
        # 块注释 /* */
        elif c == '/' and i + 1 < n and src[i + 1] == '*':
            j = src.find('*/', i + 2)
            j = n if j < 0 else j + 2
            seg = src[i:j]
            out.append(seg.replace('\n', '\n') if False else
                       ''.join(ch if ch == '\n' else ' ' for ch in seg))
            i = j
        # 双引号/单引号字符串
        elif c in ('"', "'"):
            q = c
            j = i + 1
            while j < n:
                if src[j] == '\\':
                    j += 2
                    continue
                if src[j] == q:
                    j += 1
                    break
                if src[j] == '\n':
                    break  # 未闭合字符串, 到行尾为止
                j += 1
            seg = src[i:j]
            out.append(''.join(ch if ch == '\n' else ' ' for ch in seg))
            i = j
        # 模板字符串(简化: 扫到反引号闭合, 忽略 ${} 嵌套)
        elif c == '`':
            j = src.find('`', i + 1)
            j = n if j < 0 else j + 1
            seg = src[i:j]
            out.append(''.join(ch if ch == '\n' else ' ' for ch in seg))
            i = j
        else:
            out.append(c)
            i += 1
    return ''.join(out)


def strip_comments_only(src):
    """只剥离注释, 保留字符串内容——R30/R31 扫字符串内容但不能被注释里的
    示例 URL/charset 误报。"""
    out = []
    i = 0
    n = len(src)
    while i < n:
        c = src[i]
        if c == '/' and i + 1 < n and src[i + 1] == '/':
            j = src.find('\n', i)
            if j < 0:
                j = n
            out.append(' ' * (j - i))
            i = j
        elif c == '/' and i + 1 < n and src[i + 1] == '*':
            j = src.find('*/', i + 2)
            j = n if j < 0 else j + 2
            seg = src[i:j]
            out.append(''.join(ch if ch == '\n' else ' ' for ch in seg))
            i = j
        elif c in ('"', "'", '`'):
            q = c
            j = i + 1
            while j < n:
                if src[j] == '\\':
                    j += 2
                    continue
                if src[j] == q or src[j] == '\n':
                    break
                j += 1
            out.append(src[i:j])
            i = j
        else:
            out.append(c)
            i += 1
    return ''.join(out)


def find_try_blocks(masked):
    """返回 try 块覆盖的行号集合(括号配对, 粗略但够用)。"""
    covered = set()
    lines = masked.split('\n')
    for i, line in enumerate(lines):
        if not re.search(r'\btry\s*\{', line):
            continue
        depth = 0
        started = False
        for j in range(i, len(lines)):
            for ch in lines[j]:
                if ch == '{':
                    depth += 1
                    started = True
                elif ch == '}':
                    depth -= 1
            if started:
                covered.update(range(i + 1, j + 2))  # 行号 1-based
            if started and depth <= 0:
                break
    return covered


# 控制块开头关键字: { if (x) { 不是对象方法简写
CONTROL_KEYWORDS = {'if', 'for', 'while', 'switch', 'catch', 'with',
                    'return', 'function', 'else', 'do', 'try', 'finally'}


def check(src, version='both'):
    """主检查: 返回 findings 列表。

    version: '1.0' / '2.0' / 'both'
    每条规则带 severity_map {'1.0': x, '2.0': x}; 'ok' 表示该版本支持不报,
    'unsure' 按 warn 处理。
    """
    masked = strip_comments_and_strings(src)
    try_lines = find_try_blocks(masked)
    findings = []

    # R43 polyfill 豁免: 文件内定义了 unescape/escape（跨环境 polyfill，与 try{}
    # module.exports 同理是刻意写法）则不报对应调用。注意: polyfill 的 var 声明
    # 在 IIFE 内不泄漏, 跨模块使用仍会 ReferenceError —— 沙箱层兜底。
    has_unescape_polyfill = bool(re.search(
        r'\b(?:var|let|const)\s+unescape\s*=|function\s+unescape\s*\(', masked))
    has_escape_polyfill = bool(re.search(
        r'\b(?:var|let|const)\s+escape\s*=|function\s+escape\s*\(', masked))

    for rid, name, pattern, fix, source, sev_map in RULES:
        # 决定要检查哪些目标版本
        targets = ['1.0', '2.0'] if version == 'both' else [version]
        for ver in targets:
            sev = sev_map.get(ver, 'warn')
            if sev == 'ok':
                continue  # 该版本明确支持, 不报
            # 字符串内容类规则(R30 URL端口/R31 charset/R44 gzip头/R45 data字段——
            # 空串豁免需要看到引号)扫"注释剥离+字符串保留"版:
            # 纯原文会被注释里的示例 URL/charset 误报, 纯掩码版会吃掉字符串
            scan_src = strip_comments_only(src) if rid in ('R30', 'R31', 'R44', 'R45') else masked
            for m in re.finditer(pattern, scan_src):
                line = scan_src[:m.start()].count('\n') + 1
                # R02 精确化: 提取标识符, 排除控制块开头({ if (x) { 不是方法简写)
                if rid == 'R02':
                    name_m = re.match(r'\{\s*,?\s*([A-Za-z_$][\w$]*)', m.group(0))
                    if name_m and name_m.group(1) in CONTROL_KEYWORDS:
                        continue
                # R32 值判断: timeout <= 60000 合法, 只报越界
                if rid == 'R32':
                    try:
                        if int(m.group(1)) <= 60000:
                            continue
                    except (ValueError, IndexError):
                        pass
                # R43 polyfill 豁免: 对应 polyfill 已定义则不报
                if rid == 'R43':
                    fname = m.group(1)
                    if fname == 'unescape' and has_unescape_polyfill:
                        continue
                    if fname == 'escape' and has_escape_polyfill:
                        continue
                # R45 data: "" 空串豁免（无 form 参数可传，不构成风险）。
                # pattern 到 data: 为止, group(0) 不含值——在匹配终点向后看源文本
                if rid == 'R45':
                    tail = scan_src[m.end():m.end() + 20]
                    if re.match(r"\s*([\'\"])\s*\1\s*[,}]", tail):
                        continue
                # try 块豁免: R14(module.exports)/R15(exports=) 在 try 内是跨环境安全模式
                if rid in ('R14', 'R15') and line in try_lines:
                    continue
                findings.append({
                    'rule': rid, 'name': name, 'line': line,
                    'severity': sev, 'source': source,
                    'version': ver, 'fix': fix,
                    'match': m.group(0)[:60],
                })

    findings.sort(key=lambda f: (f['line'], f['rule']))
    return findings


def main():
    ap = argparse.ArgumentParser(description='AirScript 静态检查器')
    ap.add_argument('script', help='待检查的 .js 文件')
    ap.add_argument('--ver', choices=['1.0', '2.0', 'both'], default='both')
    ap.add_argument('--json', action='store_true', help='JSON 输出')
    args = ap.parse_args()

    try:
        with open(args.script, 'r', encoding='utf-8') as f:
            src = f.read()
    except OSError as e:
        print(f'无法读取文件: {e}', file=sys.stderr)
        sys.exit(2)

    findings = check(src, args.ver)
    errors = [f for f in findings if f['severity'] == 'error']
    unsures = [f for f in findings if f['severity'] == 'unsure']
    warns = [f for f in findings if f['severity'] == 'warn']

    if args.json:
        print(json.dumps({'script': args.script, 'version': args.ver,
                          'errors': len(errors), 'unsures': len(unsures),
                          'warns': len(warns),
                          'findings': findings}, ensure_ascii=False, indent=1))
        sys.exit(1 if errors else 0)

    print(f'== AirScript 静态检查: {args.script} (目标版本: {args.ver}) ==')
    if not findings:
        print('  [PASS] 未发现问题')
        sys.exit(0)
    for f in findings:
        if f['severity'] == 'error':
            tag = '[FAIL]'
        elif f['severity'] == 'unsure':
            tag = '[UNSURE]'
        else:
            tag = '[WARN]'
        print(f'  {tag} 第 {f["line"]} 行 [{f["rule"]}] {f["name"]} ({f["source"]}, {f["version"]} 适用)')
        print('         匹配: {}'.format(f['match']))
        print('         修复: {}'.format(f['fix']))
    print(f'  -- 共 {len(errors)} FAIL / {len(unsures)} UNSURE / {len(warns)} WARN --')
    sys.exit(1 if errors else 0)


if __name__ == '__main__':
    main()
