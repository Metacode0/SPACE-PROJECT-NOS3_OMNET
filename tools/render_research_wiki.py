#!/usr/bin/env python3
"""Render the research Markdown collection as an offline HTML wiki.
Requires Python-Markdown 3.7: pip install Markdown==3.7.
"""
import argparse
import html
import os
from pathlib import Path
import re
import shutil
import markdown

ROOT = Path(__file__).resolve().parents[1]
PAGES = [
 ('README.md', '개요'), ('01-environment.md', '01 환경·권한'),
 ('02-adcs.md', '02 ADCS 공격 절차'), ('03-telemetry.md', '03 텔레메트리 공격 절차'),
 ('04-response.md', '04 탐지·대응'), ('05-evidence.md', '05 결과·증거'),
 ('06-changes.md', '06 코드 변경·병합'), ('07-threat-mapping.md', '07 위협 매핑'),
 ('08-assurance.md', '08 검증 구조'), ('IVV-reference-mapping.md', 'IV&V 조항별 근거'),
 ('results/00_결과표.md', '최종 결과표·그래프'),
]
CSS = '''
:root{color-scheme:light;--ink:#172d3b;--muted:#526772;--line:#d9e3e8;--accent:#086c78}
*{box-sizing:border-box}body{margin:0;background:#f5f8fa;color:var(--ink);font:16px/1.8 system-ui,-apple-system,"Noto Sans KR",sans-serif}
a{color:var(--accent);text-underline-offset:3px}aside{position:fixed;inset:0 auto 0 0;width:270px;background:#112d3a;color:#e0edf2;padding:32px 20px;overflow:auto}
.brand{font-size:22px;font-weight:750;line-height:1.35;margin-bottom:8px}.sub{color:#a7c5d1;font-size:13px;margin-bottom:24px}
nav a{display:block;color:#cfdee5;text-decoration:none;padding:10px 12px;margin:3px 0;border-radius:7px;font-size:14px}nav a:hover,nav a[aria-current]{background:#245064;color:white}main{margin-left:270px;padding:38px 46px 70px;max-width:1600px}
article{background:white;border:1px solid var(--line);border-radius:12px;padding:32px 38px;min-width:0}h1{font-size:30px;line-height:1.45;margin-top:0;letter-spacing:-.7px}h2{font-size:23px;margin-top:40px;padding-top:12px;border-top:1px solid var(--line)}h3{font-size:19px;margin-top:28px}p,li{overflow-wrap:anywhere}.table-scroll{overflow-x:auto;margin:22px 0;border:1px solid var(--line);border-radius:6px}table{border-collapse:collapse;width:100%;font-size:14px}th,td{padding:12px 14px;text-align:left;border-bottom:1px solid var(--line);vertical-align:top;min-width:100px}th{background:#edf4f6;font-weight:650}tr:last-child td{border-bottom:0}tbody tr:nth-child(even){background:#fafcfd}
pre{overflow:auto;padding:20px;background:#132c38;color:#e3f1f5;border-radius:8px;font-size:13px;line-height:1.7}code{font-family:ui-monospace,Consolas,monospace}p code,li code,td code{background:#edf3f5;padding:2px 5px;border-radius:4px;font-size:.87em}img{max-width:100%;height:auto;border:1px solid var(--line);border-radius:6px}blockquote{margin:18px 0;border-left:4px solid var(--accent);padding:8px 18px;background:#f1f7f8}.pager{display:flex;justify-content:space-between;gap:20px;margin-top:26px;font-size:14px}.topline{font-size:13px;color:var(--muted);margin-bottom:18px}.toc{background:#f2f7f8;padding:12px 22px;border-radius:7px;margin:18px 0 28px;font-size:14px}.toc ul{margin:4px 0}.skip{position:absolute;left:-10000px}.skip:focus{left:280px;top:0;background:white;padding:10px;z-index:2}
@media(max-width:850px){aside{position:static;width:auto;padding:22px}nav{display:flex;flex-wrap:wrap}nav a{font-size:13px;padding:6px 9px}.sub{margin-bottom:10px}main{margin:0;padding:18px}article{padding:22px 18px}h1{font-size:25px}}
@media print{aside,.pager,.topline,.skip,.toc{display:none}main{margin:0;padding:0;max-width:none}article{border:0;padding:0}pre{white-space:pre-wrap;background:#f5f5f5;color:black}table{font-size:10px}.table-scroll{overflow:visible}a{color:inherit}h2,h3{break-after:avoid}img{max-height:75vh;object-fit:contain}}
'''

def render(source, output):
    output.mkdir(parents=True, exist_ok=True)
    destinations = {name: ('index.html' if name == 'README.md' else str(Path(name).with_suffix('.html'))) for name, _ in PAGES}
    (output / 'wiki.css').write_text(CSS, encoding='utf-8')
    for folder in ('references', 'results/reports'):
        shutil.copytree(source / folder, output / folder, dirs_exist_ok=True)
    for name in ('evidence-index.json', 'validation.json'):
        shutil.copy2(source / name, output / name)
    for i, (name, label) in enumerate(PAGES):
        dest = output / destinations[name]
        dest.parent.mkdir(parents=True, exist_ok=True)
        def relative(path):
            return Path(os.path.relpath(output / path, dest.parent)).as_posix()
        md = markdown.Markdown(extensions=['tables', 'fenced_code', 'toc', 'sane_lists'], extension_configs={'toc': {'permalink': False}})
        body = md.convert((source / name).read_text(encoding='utf-8'))
        def rewrite(match):
            link = html.unescape(match.group(1))
            if '://' in link or link.startswith('#'):
                return match.group(0)
            target, sep, fragment = link.partition('#')
            resolved = (source / name).parent.joinpath(target).resolve()
            try:
                key = resolved.relative_to(source.resolve()).as_posix()
            except ValueError:
                return match.group(0)
            if key in destinations:
                link = relative(destinations[key]) + (sep + fragment if sep else '')
            return 'href="' + html.escape(link, quote=True) + '"'
        body = re.sub(r'href="([^"]+)"', rewrite, body)
        body = body.replace('<table>', '<div class="table-scroll"><table>').replace('</table>', '</table></div>')
        nav = ''.join('<a href="{}"{}>{}</a>'.format(html.escape(relative(destinations[n])), ' aria-current="page"' if n == name else '', html.escape(l)) for n, l in PAGES)
        pager = []
        for j, prefix in ((i-1, '← '), (i+1, '다음: ')):
            if 0 <= j < len(PAGES):
                n, title = PAGES[j]
                pager.append('<a href="{}">{}{}</a>'.format(html.escape(relative(destinations[n])), prefix, html.escape(title)))
        doc = '''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} · NOS3 보안 시험</title><link rel="stylesheet" href="{css}"></head><body><a class="skip" href="#content">본문으로 이동</a><aside><div class="brand">NOS3 · OMNeT++<br>보안 시험 위키</div><div class="sub">비행 소프트웨어 · 공격 절차 · 검증 자료</div><nav aria-label="문서 목록">{nav}</nav></aside><main id="content"><div class="topline">연구 자료 / {title}</div><article>{toc}{body}</article><div class="pager">{pager}</div></main></body></html>'''.format(title=html.escape(label), css=relative('wiki.css'), nav=nav, toc=md.toc, body=body, pager=''.join(pager))
        dest.write_text(doc, encoding='utf-8')
    return len(PAGES)

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--source', type=Path, default=ROOT/'docs/research')
    p.add_argument('--output', type=Path, default=ROOT/'docs/research/html')
    a = p.parse_args()
    print('Rendered {} pages: {}'.format(render(a.source, a.output), a.output/'index.html'))
