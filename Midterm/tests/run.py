#!/usr/bin/env python3
"""Midterm 增强测试：完整输出、独立结构断言、诊断、词法边界及规模测试。"""
import argparse
from datetime import datetime
import difflib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
MIDTERM = HERE.parent


def execute(args, cwd=None, timeout=60):
    p = subprocess.run(list(map(str, args)), cwd=cwd, capture_output=True,
                       text=True, encoding='utf-8', timeout=timeout)
    if p.returncode:
        raise RuntimeError(p.stdout + p.stderr)
    return p.stdout


def read(path):
    return path.read_text(encoding='utf-8') if path.exists() else None


def compare(actual, expected, target, label, issues):
    if actual == expected:
        return
    issues.append(label + '不一致，详见 ' + target.name)
    target.write_text(''.join(difflib.unified_diff((expected or '').splitlines(True),
                        (actual or '').splitlines(True), fromfile='expected', tofile='actual')), encoding='utf-8')


def check(case, case_dir, result_dir, classes, analysis):
    name = case['name']; run = result_dir / name; run.mkdir()
    shutil.copy2(case_dir / (name + '.sy'), run / 'testfile.txt')
    if analysis.exists(): shutil.copytree(analysis, run / 'analysis')
    expected_errors = case.get('errors', '')
    (run / 'expected_error.txt').write_text(expected_errors, encoding='utf-8')
    issues = []; lexer_only = case.get('stage') == 'lexer'
    try:
        exception = read(analysis / 'exception.txt'); errors = read(analysis / 'error.txt')
        lexer = read(analysis / 'lexer.txt'); parser = read(analysis / 'parser.txt')
        if case.get('reject', False):
            if exception is None and not errors: issues.append('非法输入被接受')
        elif exception is not None:
            issues.append('分析异常：' + exception[:700])
        else:
            if errors != expected_errors:
                issues.append(f'诊断期望 {expected_errors!r}，实际 {errors!r}')
            if lexer is None: issues.append('缺少词法输出')
            if not lexer_only:
                if parser is None: issues.append('缺少语法输出')
                else:
                    terminals = ''.join(s + '\n' for s in parser.splitlines() if not s.startswith('<'))
                    if terminals != lexer: issues.append('终结符丢失、重复或次序变化')
                    if not parser.endswith('<CompUnit>\n'): issues.append('未完成 CompUnit')
                    for value in case.get('contains', []):
                        if value not in parser: issues.append('缺少输出 ' + repr(value))
                    for value in case.get('absent', []):
                        if value in parser: issues.append('多余输出 ' + repr(value))
                    shape = read(analysis / 'shape.txt') or ''
                    for value in case.get('shape', []):
                        if value not in shape: issues.append('运算树结构错误：' + value[:200])
                    for value in case.get('shape_absent', []):
                        if value in shape: issues.append('出现不应有的运算树结构：' + value[:200])
            facts_text = read(analysis / 'facts.json')
            if facts_text is None: issues.append('缺少结构事实')
            else:
                facts = json.loads(facts_text)
                for kind, count in case.get('counts', {}).items():
                    actual = facts['counts'].get(kind, 0)
                    if actual != count: issues.append(f'{kind} 节点数期望 {count}，实际 {actual}')
                for rule in case.get('node_checks', []):
                    nodes = [n for n in facts['nodes'] if n['kind'] == rule['kind']]
                    index = rule.get('index', 0)
                    if index >= len(nodes): issues.append(f'缺少 {rule["kind"]} 第 {index} 个节点'); continue
                    for field in ['tokens', 'children']:
                        if field in rule and nodes[index][field] != rule[field]:
                            issues.append(f'{rule["kind"]}[{index}] 的 {field} 期望 {rule[field]!r}，实际 {nodes[index][field]!r}')
                for expected in case.get('values', []):
                    if expected not in facts['values']: issues.append('常量值错误或缺失：' + repr(expected))
                for kind, count in case.get('token_counts', {}).items():
                    actual = sum(line.startswith(kind + ' ') for line in (lexer or '').splitlines())
                    if actual != count: issues.append(f'{kind} Token 数期望 {count}，实际 {actual}')

        expected_lexer = case.get('lexer')
        lexer_file = case_dir / (name + '.expected_lexer.txt')
        if expected_lexer is None and lexer_file.exists(): expected_lexer = read(lexer_file)
        if expected_lexer is not None:
            (run / 'expected_lexer.txt').write_text(expected_lexer, encoding='utf-8')
            compare(lexer, expected_lexer, run / 'lexer.diff', '词法输出', issues)
        expected_file = case_dir / (name + '.expected_parser.txt')
        if expected_file.exists() and case.get('exact_output', True):
            shutil.copy2(expected_file, run / 'expected_parser.txt')
            compare(parser, read(expected_file), run / 'parser.diff', '完整语法输出', issues)

        if lexer_only:
            if lexer is not None: (run / 'lexer.txt').write_text(lexer, encoding='utf-8')
            if errors: (run / 'error.txt').write_text(errors, encoding='utf-8')
        else:
            (run / 'parser.txt').write_text('STALE\n', encoding='utf-8')
            (run / 'error.txt').write_text('STALE\n', encoding='utf-8')
            p = subprocess.run(['java', '-Xmx256m', '-cp', str(classes), 'Compiler'], cwd=run,
                               capture_output=True, text=True, encoding='utf-8', timeout=20)
            (run / 'stdout.txt').write_text(p.stdout, encoding='utf-8')
            (run / 'stderr.txt').write_text(p.stderr, encoding='utf-8')
            if case.get('reject', False):
                if p.returncode == 0 and read(run / 'error.txt') in [None, '', 'STALE\n']:
                    issues.append('Compiler 入口接受了非法输入')
            elif p.returncode: issues.append('Compiler 入口异常，详见 stderr.txt')
            elif expected_errors:
                if read(run / 'error.txt') != expected_errors: issues.append('Compiler 入口诊断与预期不一致')
                if (run / 'parser.txt').exists(): issues.append('错误后残留 parser.txt')
            else:
                if (run / 'error.txt').exists(): issues.append('正确输入后残留 error.txt')
                if read(run / 'parser.txt') != parser: issues.append('Compiler 入口与探针输出不一致')
    except (RuntimeError, subprocess.TimeoutExpired, OSError, ValueError) as error:
        issues.append(str(error))
    result = {'case': name, 'passed': not issues, 'issues': issues, 'stage': case.get('stage', 'parser'), 'tier': case.get('tier', 'core')}
    (run / 'result.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(('PASS ' if not issues else 'FAIL ') + name, flush=True)
    for issue in issues: print('  ' + issue, flush=True)
    return result


def run_group(group, source, run, classes, case_name=None, tier='all'):
    case_dir = HERE / 'cases' / group
    cases = json.loads((case_dir / 'expectations.json').read_text(encoding='utf-8'))
    if case_name: cases = [c for c in cases if c['name'] == case_name]
    if tier != 'all': cases = [c for c in cases if c.get('tier', 'core') == tier]
    if not cases: raise ValueError('没有匹配的测试用例：' + group)
    target = run / group; target.mkdir()
    for stage in ['parser', 'lexer']:
        selected = [c for c in cases if c.get('stage', 'parser') == stage]
        if not selected: continue
        inputs = target / ('input-' + stage); inputs.mkdir()
        for case in selected: shutil.copy2(case_dir / (case['name'] + '.sy'), inputs / (case['name'] + '.sy'))
        execute(['java', '-Xmx256m', '-cp', classes, 'MidtermProbe', inputs, target / 'probe', stage])
    rows = [check(c, case_dir, target, classes, target / 'probe' / c['name']) for c in cases]
    print(f'\n{group}: {sum(r["passed"] for r in rows)}/{len(rows)}', flush=True)
    return [{'group': group, **row} for row in rows]


def main():
    groups = sorted(p.name for p in (HERE / 'cases').iterdir() if p.is_dir())
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('group', nargs='?', default='for', choices=groups)
    p.add_argument('--groups', nargs='+', choices=groups, help='一次运行指定的多个兼容组')
    p.add_argument('--all', action='store_true', help='运行所有组；互斥文法的组通常无法同时通过')
    p.add_argument('--source', type=Path, default=MIDTERM)
    p.add_argument('--case', help='只运行一个用例')
    p.add_argument('--tier', choices=['core', 'stress', 'all'], default='all')
    p.add_argument('--list', action='store_true')
    a = p.parse_args()
    if a.list:
        for group in groups:
            cases = json.loads((HERE / 'cases' / group / 'expectations.json').read_text())
            print(f'{group:18} {len(cases):3} 个用例')
        return 0
    selected = groups if a.all else (a.groups or [a.group]); source = a.source.resolve()
    if not (source / 'Compiler.java').is_file() or not (source / 'frontend').is_dir(): p.error('源码目录需要 Compiler.java 和 frontend')
    if a.case and len(selected) != 1: p.error('--case 只能用于单个测试组')
    results = HERE / 'results'; results.mkdir(exist_ok=True)
    run = Path(tempfile.mkdtemp(prefix=datetime.now().strftime('%Y%m%d-%H%M%S-') + '-'.join(selected[:2]) + '-', dir=results))
    (results / 'latest.txt').write_text(str(run) + '\n')
    print('源码：' + str(source)); print('结果：' + str(run), flush=True)
    classes = run / 'classes'
    try:
        execute(['javac', '--release', '17', '-encoding', 'UTF-8', '-d', classes,
                 source / 'Compiler.java', *sorted((source / 'frontend').glob('*.java')), HERE / 'MidtermProbe.java'])
    except (RuntimeError, subprocess.TimeoutExpired, OSError) as error:
        (run / 'compile-error.txt').write_text(str(error)); print('编译失败：' + str(run / 'compile-error.txt')); return 2
    rows = []
    try:
        for group in selected: rows += run_group(group, source, run, classes, a.case, a.tier)
    except (RuntimeError, subprocess.TimeoutExpired, OSError, ValueError) as error:
        (run / 'runner-error.txt').write_text(str(error)); print('测试运行失败：' + str(error)); return 2
    passed = sum(r['passed'] for r in rows)
    report = {'source': str(source), 'groups': selected, 'passed': passed, 'total': len(rows), 'results': rows}
    (run / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(f'TOTAL {passed}/{len(rows)}'); print('结果：' + str(run))
    return 0 if passed == len(rows) else 1


if __name__ == '__main__': sys.exit(main())
