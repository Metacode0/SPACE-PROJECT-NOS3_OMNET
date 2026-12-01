#!/usr/bin/env python3
"""Render ATTACK_SCENARIOS.md as one offline, document-style HTML file.
Dependencies: Markdown==3.7, fonttools[woff].
"""
import base64,html,json,mimetypes,re
from pathlib import Path
import markdown
from render_research_wiki import font_css
ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'docs/research/ATTACK_SCENARIOS.md'
OUTPUT=SOURCE.with_suffix('.html')
CSS='''
*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:24px}body{margin:0;color:#1f2328;background:#fff;font:16px/1.75 DocFont,WikiSans,"Malgun Gothic",sans-serif}main{max-width:1120px;margin:32px auto;padding:36px 48px;border:1px solid #d1d9e0;border-radius:6px}h1,h2,h3,h4{font-weight:700;line-height:1.5;margin:28px 0 16px}h1{font-size:30px;margin-top:0;border-bottom:1px solid #d1d9e0;padding-bottom:12px}h2{font-size:24px;border-bottom:1px solid #d1d9e0;padding-bottom:8px;margin-top:42px}h3{font-size:20px}h4{font-size:17px}p,li{word-break:keep-all;overflow-wrap:anywhere}p{margin:14px 0}a{color:#0969da;text-decoration:none}a:hover{text-decoration:underline}a:focus-visible{outline:2px solid #0969da;outline-offset:3px}code{font-family:Consolas,"Liberation Mono",monospace;font-size:.85em}p code,li code,td code{background:#eff1f3;border-radius:4px;padding:2px 5px;word-break:break-word}pre{padding:18px;background:#f6f8fa;border-radius:6px;overflow:auto;line-height:1.65}pre code{font-size:13px;background:transparent}blockquote{margin:16px 0;padding:0 16px;border-left:4px solid #d1d9e0;color:#59636e}.table-wrap{overflow-x:auto;margin:20px 0}table{border-collapse:collapse;width:100%;font-size:14px}th,td{border:1px solid #d1d9e0;padding:10px 13px;text-align:left;vertical-align:top;min-width:110px}th{font-weight:700;background:#f6f8fa}tr:nth-child(even){background:#f6f8fa}img{max-width:100%;height:auto}hr{border:0;border-top:3px solid #e8ecf0;margin:32px 0}ul,ol{padding-left:25px}li{margin:6px 0}.license{font-size:12px;color:#59636e;margin-top:50px}.license pre{white-space:pre-wrap}@media(max-width:700px){main{margin:0;padding:24px 16px;border:0}body{font-size:15px}h1{font-size:26px}h2{font-size:22px}table{font-size:12px}}@media print{main{border:0;margin:0;padding:0;max-width:none}body{font-size:11px}.table-wrap{overflow:visible}table{font-size:9px}pre{white-space:pre-wrap;overflow-wrap:anywhere}h2,h3,h4{break-after:avoid}img{max-height:70vh;object-fit:contain}}
'''
def main():
 text=SOURCE.read_text();body=markdown.markdown(text,extensions=['tables','fenced_code','sane_lists']);assets={}
 def link(m):
  u=html.unescape(m[1])
  if u.startswith('#') or re.match(r'^[a-z]+:',u):return m[0]
  p=(SOURCE.parent/u.split('#')[0]).resolve()
  if not p.is_file():raise ValueError('Missing reference: '+u)
  key=p.relative_to(SOURCE.parent).as_posix();assets[key]={'type':mimetypes.guess_type(str(p))[0] or 'application/octet-stream','data':base64.b64encode(p.read_bytes()).decode()}
  return 'href="#" data-asset="'+html.escape(key,quote=True)+'" download="'+html.escape(p.name,quote=True)+'"'
 body=re.sub(r'href="([^"]+)"',link,body)
 def image(m):
  p=(SOURCE.parent/html.unescape(m[1])).resolve()
  return 'src="data:'+mimetypes.guess_type(str(p))[0]+';base64,'+base64.b64encode(p.read_bytes()).decode()+'"'
 body=re.sub(r'src="([^"]+)"',image,body).replace('<table>','<div class="table-wrap"><table>').replace('</table>','</table></div>')
 # Validate all in-document destinations before delivery.
 ids=re.findall(r'id="([^"]+)"',body);assert len(ids)==len(set(ids)),'Duplicate anchors'
 for target in re.findall(r'href="#([^"]+)"',body):assert target in ids,target
 license=Path('/usr/share/doc/fonts-noto-cjk/copyright').read_text()
 fonts=font_css(text+''.join(chr(i) for i in range(32,127)))
 script='''const assets=JSON.parse(document.getElementById('assets').textContent);const urls={};document.querySelectorAll('[data-asset]').forEach(a=>{const key=a.dataset.asset;if(!urls[key]){const x=assets[key],raw=atob(x.data),bytes=new Uint8Array(raw.length);for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i);urls[key]=URL.createObjectURL(new Blob([bytes],{type:x.type}));}a.href=urls[key];});'''
 doc='<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Satellite Security Testbed — Attack Scenarios</title><style>'+fonts+CSS+'</style></head><body><main>'+body+'<details class="license"><summary>Font License — Noto Sans CJK</summary><pre>'+html.escape(license)+'</pre></details></main><script type="application/json" id="assets">'+json.dumps(assets,ensure_ascii=False).replace('<','\\u003c')+'</script><script>'+script+'</script></body></html>'
 OUTPUT.write_text(doc);print(OUTPUT);print('Embedded references:',len(assets),'Bytes:',OUTPUT.stat().st_size)
if __name__=='__main__':main()
