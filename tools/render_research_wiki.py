#!/usr/bin/env python3
"""Build one offline HTML wiki. Dependencies: Markdown==3.7, fonttools[woff]."""
import argparse, base64, html, io, json, mimetypes, re
from pathlib import Path
import markdown
from fontTools.ttLib import TTFont
from fontTools import subset
ROOT = Path(__file__).resolve().parents[1]
PAGES = [
 ('README.md', 'Attack Scenarios'),
 ('tactic-recon.md', 'Reconnaissance'),
 ('tactic-resources.md', 'Resource Development'),
 ('tactic-access.md', 'Initial Access'),
 ('02-adcs.md', 'Attitude Spoofing'),
 ('03-telemetry.md', 'Telemetry Flooding'),
 ('tactic-impact.md', 'Impact · 정량 영향'),
 ('04-response.md', '탐지·대응'),
 ('results/00_결과표.md', '최종 결과표·그래프'),
 ('05-evidence.md', '증거·측정 정의'),
 ('01-environment.md', '환경·권한'),
 ('06-changes.md', '코드 변경·병합'),
 ('07-threat-mapping.md', '위협 매핑'),
 ('08-assurance.md', '검증 구조'),
 ('IVV-reference-mapping.md', 'IV&V 조항별 근거'),
]
CSS = r'''
:root{--bg:#f6f7f9;--paper:#fff;--ink:#233042;--muted:#6c7788;--line:#e2e7ed;--accent:#235fbd;--nav:258px}*{box-sizing:border-box}html{scroll-behavior:smooth;scroll-padding-top:85px}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.9 WikiSans,"Noto Sans KR","Malgun Gothic",sans-serif;letter-spacing:-.2px}a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}button,input{font:inherit}button,a,input{touch-action:manipulation}button{cursor:pointer}button:focus-visible,a:focus-visible,input:focus-visible{outline:3px solid #93b7ed;outline-offset:3px}[hidden]{display:none!important}.sidebar{position:fixed;inset:0 auto 0 0;width:var(--nav);padding:30px 20px 20px;background:#fff;border-right:1px solid var(--line);overflow:auto;z-index:3}.brand{font-weight:700;font-size:18px;line-height:1.5;color:#173b69}.brand span{display:block;font-size:12px;letter-spacing:1.8px;color:#8a94a3;margin-top:7px}.search{position:relative;margin:26px 0 24px}.search input{width:100%;padding:11px 12px;font-size:13px;background:#f5f7fa;border:1px solid var(--line);border-radius:8px}.group{font-size:11px;color:#8994a3;letter-spacing:1.4px;margin:22px 12px 9px;font-weight:700}.navlink{display:flex;align-items:center;gap:11px;padding:10px 12px;margin:3px 0;border-radius:7px;color:#58677b;font-size:13px;line-height:1.6}.navlink b{font-size:11px;min-width:20px;color:#96a2b3;font-weight:500}.navlink:hover{background:#f5f7fa;text-decoration:none}.navlink[aria-current]{background:#eaf1fc;color:#1f5aaf;font-weight:700}.navlink[aria-current] b{color:#3973c8}.sidefoot{margin-top:30px;padding:18px 12px;border-top:1px solid var(--line);font-size:11px;color:#8290a2}.topbar{position:sticky;top:0;margin-left:var(--nav);padding:17px 38px;background:#ffffffed;border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;gap:15px;z-index:2;backdrop-filter:blur(8px)}.crumb{font-size:12px;color:#7c8797}.crumb strong{color:#364c69;font-weight:500}.actions{display:flex;gap:8px}.actions button,.mobile-menu{border:1px solid var(--line);border-radius:6px;background:#fff;padding:5px 11px;color:#607187;font-size:12px}.mobile-menu{display:none}.layout{margin-left:var(--nav);display:grid;grid-template-columns:minmax(0,900px) 190px;gap:34px;max-width:1280px;padding:40px 38px 80px}.content{min-width:0}.eyebrow{font-size:11px;color:#2d69b8;letter-spacing:2px;font-weight:700;margin-bottom:14px}.article{background:var(--paper);border:1px solid var(--line);border-radius:12px;padding:40px 42px;box-shadow:0 4px 20px #23304203}h1{font-size:29px;line-height:1.55;letter-spacing:-1px;color:#172c46;margin:0 0 28px;font-weight:700}h2{font-size:21px;line-height:1.6;margin:42px 0 18px;padding-top:28px;border-top:1px solid var(--line);color:#1c3554}h3{font-size:17px;line-height:1.7;margin-top:28px;color:#24456d}p{margin:16px 0;word-break:keep-all;overflow-wrap:anywhere}li{margin:7px 0;word-break:keep-all;overflow-wrap:anywhere}ul,ol{padding-left:24px}strong{font-weight:700}code{font-family:"SFMono-Regular",Consolas,"Liberation Mono",monospace;letter-spacing:0}p code,li code,td code{background:#f0f4f8;color:#345579;font-size:.83em;padding:3px 5px;border-radius:4px;word-break:break-word}pre{background:#182536;color:#dce7f4;padding:24px 20px 20px;overflow:auto;border-radius:0 0 8px 8px;font-size:12px;line-height:1.9;margin:0;tab-size:4}.codeblock{margin:23px 0;border-radius:8px;overflow:hidden}.codebar{background:#23344b;color:#9db2ce;padding:7px 13px;display:flex;justify-content:space-between;align-items:center;font-size:10px;letter-spacing:1px}.copy{background:transparent;color:#c5d5ea;border:1px solid #4b5f7c;border-radius:4px;padding:2px 9px;font-size:11px}.table-scroll{overflow-x:auto;border:1px solid var(--line);border-radius:8px;margin:23px 0}table{border-collapse:collapse;width:100%;font-size:12.5px;line-height:1.8}th,td{text-align:left;padding:13px 15px;border-bottom:1px solid var(--line);vertical-align:top;min-width:115px}th{background:#f1f5fa;font-weight:700;color:#365172;white-space:nowrap}tr:last-child td{border-bottom:0}tr:nth-child(even){background:#fafbfd}td{overflow-wrap:anywhere}blockquote{border-left:3px solid #5590d9;background:#eff5fc;margin:22px 0;padding:10px 20px;color:#375c85;font-size:14px}img{max-width:100%;height:auto;border:1px solid var(--line);border-radius:8px;cursor:zoom-in;background:#fff}figure{margin:22px 0}figcaption{font-size:11px;color:var(--muted);margin-top:6px}.rail{position:sticky;top:100px;align-self:start;max-height:75vh;overflow:auto;font-size:12px}.rail-title{font-size:10px;letter-spacing:1.7px;color:#8c99aa;margin:5px 0 16px}.rail a{display:block;border-left:2px solid #e0e6ee;padding:7px 0 7px 14px;color:#7c899a;line-height:1.6}.rail a:hover{color:var(--accent);border-color:var(--accent);text-decoration:none}.rail .h3{padding-left:24px;font-size:11px}.pager{display:flex;justify-content:space-between;gap:14px;margin:24px 0}.pager a{padding:14px 17px;border:1px solid var(--line);border-radius:8px;background:white;font-size:12px;color:#45638a}.searchresults{margin-bottom:24px}.searchresults h2{border:0;margin:0 0 20px;padding:0}.result{display:block;padding:16px 0;border-bottom:1px solid var(--line)}.result small{display:block;color:var(--muted);font-size:12px;margin-top:6px}.empty{color:var(--muted);font-size:14px}.assetlist{display:grid;gap:8px}.assetlist a{display:flex;justify-content:space-between;padding:12px 14px;border:1px solid var(--line);border-radius:6px;font-size:13px}.assetlist small{color:var(--muted)}dialog{border:0;border-radius:10px;padding:16px;max-width:96vw;max-height:96vh}dialog::backdrop{background:#102036c9}dialog img{max-width:90vw;max-height:84vh;object-fit:contain;cursor:default}dialog button{display:block;margin:0 0 10px auto;border:1px solid var(--line);background:white;padding:4px 12px;border-radius:4px}.skip{position:absolute;left:-9999px}.skip:focus{left:275px;top:4px;background:white;z-index:5}.fontlarge{font-size:18px}.fontlarge table{font-size:14px}.fontlarge pre{font-size:14px}
@media(min-width:1600px){.layout{margin-right:auto;margin-left:calc(var(--nav) + 30px)}}@media(max-width:1180px){.layout{grid-template-columns:minmax(0,1fr);padding:30px}.rail{display:none}.article{padding:30px}.topbar{padding:15px 30px}}@media(max-width:760px){.sidebar{transform:translateX(-100%);transition:transform .2s;width:260px}.sidebar.open{transform:translateX(0);box-shadow:20px 0 100px #13243b33}.topbar{margin:0;padding:12px 16px}.mobile-menu{display:inline-block}.layout{margin:0;padding:20px 12px;display:block}.article{padding:24px 18px}h1{font-size:24px}h2{font-size:19px}.crumb{display:none}.actions{margin-left:auto}body{font-size:15px}.pager a{font-size:11px;padding:12px}.table-scroll{margin-left:-4px;margin-right:-4px}}@media print{.sidebar,.topbar,.rail,.pager,.eyebrow,.copy,.searchresults{display:none!important}.layout{display:block;margin:0;padding:0;max-width:none}.article{display:block!important;border:0;box-shadow:none;padding:20px 0;break-before:page}.article:first-of-type{break-before:auto}body{font-size:11px;background:white}.table-scroll{overflow:visible}table{font-size:9px}pre{white-space:pre-wrap;color:#182536;background:#f2f4f6}.codebar{background:#e5eaf0;color:#233042}h2,h3{break-after:avoid}img{max-height:70vh;object-fit:contain}}
'''
JS = r'''
const pages=[...document.querySelectorAll('.article')], nav=[...document.querySelectorAll('.navlink')];
const search=document.querySelector('#search'), results=document.querySelector('#searchresults'), rail=document.querySelector('#rail-links');
const assets=JSON.parse(document.querySelector('#asset-data').textContent), urls={};
function assetURL(key){if(!urls[key]){const a=assets[key],b=atob(a.data),buf=new Uint8Array(b.length);for(let i=0;i<b.length;i++)buf[i]=b.charCodeAt(i);urls[key]=URL.createObjectURL(new Blob([buf],{type:a.mime}));}return urls[key];}
document.querySelectorAll('[data-asset]').forEach(a=>{a.href=assetURL(a.dataset.asset);});
function route(){let id;try{id=decodeURIComponent(location.hash.slice(1));}catch(e){id='p0';}let target=document.getElementById(id||'p0');let page=target&&(target.classList.contains('article')?target:target.closest('.article'));if(!page)page=pages[0];pages.forEach(p=>p.hidden=p!==page);nav.forEach(a=>{if(a.hash==='#'+page.id)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');});document.querySelector('#current-title').textContent=page.dataset.label;document.title=page.dataset.label+' · NOS3 연구 위키';rail.replaceChildren();page.querySelectorAll('h2,h3').forEach(h=>{let a=document.createElement('a');a.href='#'+h.id;a.textContent=h.textContent;a.className=h.tagName.toLowerCase();rail.append(a);});let n=pages.indexOf(page);document.querySelector('#pager').innerHTML=(n?'<a href="#'+pages[n-1].id+'">← '+pages[n-1].dataset.label+'</a>':'<span></span>')+(n<pages.length-1?'<a href="#'+pages[n+1].id+'">'+pages[n+1].dataset.label+' →</a>':'');results.hidden=true;search.value='';document.querySelector('.sidebar').classList.remove('open');if(target&&target!==page)requestAnimationFrame(()=>target.scrollIntoView());else window.scrollTo(0,0);}
window.addEventListener('hashchange',route);route();
search.addEventListener('input',()=>{let q=search.value.trim().toLocaleLowerCase();if(!q){route();search.focus();return;}results.hidden=false;results.replaceChildren();let title=document.createElement('h2');title.textContent='문서 검색';results.append(title);let count=0;pages.forEach(p=>{let text=p.textContent.replace(/\s+/g,' '),at=text.toLocaleLowerCase().indexOf(q);if(at<0)return;count++;let a=document.createElement('a');a.className='result';a.href='#'+p.id;a.onclick=()=>{if(location.hash===a.hash)route();};let strong=document.createElement('strong');strong.textContent=p.dataset.label;let small=document.createElement('small');small.textContent=(at>50?'…':'')+text.slice(Math.max(0,at-50),at+150)+'…';a.append(strong,small);results.append(a);});if(!count){let p=document.createElement('p');p.className='empty';p.textContent='일치하는 문서가 없습니다.';results.append(p);}window.scrollTo(0,0);});
document.querySelectorAll('pre').forEach(pre=>{const wrap=document.createElement('div');wrap.className='codeblock';const bar=document.createElement('div');bar.className='codebar';const tag=document.createElement('span');tag.textContent=(pre.querySelector('code')?.className.replace('language-','')||'TEXT').toUpperCase();const b=document.createElement('button');b.className='copy';b.textContent='복사';b.onclick=async()=>{const text=pre.textContent;try{await navigator.clipboard.writeText(text);b.textContent='복사됨';}catch(e){const t=document.createElement('textarea');t.value=text;document.body.append(t);t.select();const ok=document.execCommand('copy');t.remove();b.textContent=ok?'복사됨':'복사 실패';}setTimeout(()=>b.textContent='복사',1500);};bar.append(tag,b);pre.before(wrap);wrap.append(bar,pre);});
const dialog=document.querySelector('dialog');document.querySelectorAll('.article img').forEach(img=>{img.tabIndex=0;img.setAttribute('role','button');img.setAttribute('aria-label',img.alt+' 확대');function zoom(){dialog.querySelector('img').src=img.src;dialog.querySelector('img').alt=img.alt;dialog.showModal();}img.onclick=zoom;img.onkeydown=e=>{if(e.key==='Enter')zoom();};});dialog.querySelector('button').onclick=()=>dialog.close();dialog.onclick=e=>{if(e.target===dialog)dialog.close();};
document.querySelector('#font-size').onclick=()=>document.body.classList.toggle('fontlarge');document.querySelector('#print').onclick=()=>window.print();document.querySelector('#menu').onclick=()=>document.querySelector('.sidebar').classList.toggle('open');document.addEventListener('keydown',e=>{if(e.key==='Escape')document.querySelector('.sidebar').classList.remove('open');if((e.ctrlKey||e.metaKey)&&e.key==='k'){e.preventDefault();search.focus();}});
'''

def font_css(text):
    rules=[]
    for weight, name in [(400,'Regular'),(700,'Bold')]:
        f=TTFont('/usr/share/fonts/opentype/noto/NotoSansCJK-'+name+'.ttc',fontNumber=1)
        options=subset.Options();options.flavor='woff2';options.name_IDs=['*']
        sub=subset.Subsetter(options=options);sub.populate(text=text);sub.subset(f)
        f.flavor='woff2';buf=io.BytesIO();f.save(buf)
        rules.append("@font-face{font-family:WikiSans;font-weight:%d;font-display:swap;src:url(data:font/woff2;base64,%s) format('woff2');}"%(weight,base64.b64encode(buf.getvalue()).decode()))
    return ''.join(rules)

def render(source, output):
    source=source.resolve();ids={name:'p'+str(i) for i,(name,_) in enumerate(PAGES)};assets={};sections=[]
    def asset(path):
        key=path.relative_to(source).as_posix()
        if key not in assets:assets[key]={'mime':mimetypes.guess_type(str(path))[0] or 'application/octet-stream','data':base64.b64encode(path.read_bytes()).decode()}
        return key
    for name,label in PAGES:
        pid=ids[name];md=markdown.Markdown(extensions=['tables','fenced_code','toc','sane_lists'])
        body=md.convert((source/name).read_text())
        body=re.sub(r'id="([^"]+)"',lambda m:'id="'+pid+'--'+m[1]+'"',body)
        def link(m):
            url=html.unescape(m[1]);target,_,frag=url.partition('#')
            if not target:return 'href="#'+pid+'--'+html.escape(frag,quote=True)+'"'
            if re.match(r'^[a-z]+:',target):return m[0]
            path=(source/name).parent.joinpath(target).resolve();key=path.relative_to(source).as_posix()
            if key in ids:return 'href="#'+ids[key]+('--'+frag if frag else '')+'"'
            if not path.is_file():raise ValueError('Missing asset '+str(path))
            return 'href="#" data-asset="'+html.escape(asset(path),quote=True)+'" download="'+html.escape(path.name,quote=True)+'"'
        body=re.sub(r'href="([^"]+)"',link,body)
        def image(m):
            path=(source/name).parent.joinpath(html.unescape(m[1])).resolve();mime=mimetypes.guess_type(str(path))[0]
            return 'src="data:'+mime+';base64,'+base64.b64encode(path.read_bytes()).decode()+'"'
        body=re.sub(r'src="([^"]+)"',image,body)
        body=body.replace('<table>','<div class="table-scroll"><table>').replace('</table>','</table></div>')
        sections.append('<article class="article" id="'+pid+'" data-label="'+html.escape(label,quote=True)+'"'+(' hidden' if pid!='p0' else '')+'>'+body+'</article>')
    downloads=[]
    for path in sorted((source/'results/reports').glob('*')):
        if path.suffix in ('.csv','.json','.pdf'):
            key=asset(path);downloads.append('<a href="#" data-asset="'+key+'" download="'+path.name+'">'+path.name+'<small>'+str(round(path.stat().st_size/1024,1))+' KB</small></a>')
    for name in ['evidence-index.json','validation.json','references/NASA-STD-8739.8B.pdf']:
        path=source/name;key=asset(path);downloads.append('<a href="#" data-asset="'+key+'" download="'+path.name+'">'+path.name+'</a>')
    license_text=Path('/usr/share/doc/fonts-noto-cjk/copyright').read_text()
    sections.append('<article class="article" id="resources" data-label="자료 다운로드" hidden><h1>자료 다운로드</h1><p>결과 수치, 원시 증거 색인, 그림 PDF와 참고 원문.</p><div class="assetlist">'+''.join(downloads)+'</div><h2 id="font-license">서체 라이선스</h2><details><summary>Noto Sans CJK · SIL Open Font License</summary><pre>'+html.escape(license_text)+'</pre></details></article>')
    nav=''
    for i,(name,label) in enumerate(PAGES):
        if i in (0,1,4,6,10):nav+='<div class="group">'+{0:'ATTACK SCENARIOS',1:'TACTICS · 준비와 접근',4:'EXECUTION · ST0004',6:'IMPACT & RESPONSE',10:'IMPLEMENTATION & ASSURANCE'}[i]+'</div>'
        nav+='<a class="navlink" href="#'+ids[name]+'"><b>'+('%02d'%i if i else '◈')+'</b><span>'+html.escape(re.sub(r'^\d+ ','',label))+'</span></a>'
    nav+='<a class="navlink" href="#resources"><b>↓</b><span>자료 다운로드</span></a>'
    text=''.join((source/n).read_text() for n,_ in PAGES)+'문서 검색 일치하는 문서가 없습니다 복사 복사됨 실패 현재 페이지 자료 다운로드 글자크기 인쇄 이전 다음 비행 소프트웨어 공격 절차 검증 자료 확대 닫기' + ''.join(chr(i) for i in range(32,127))
    fonts=font_css(text)
    doc='''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>NOS3 보안 시험 · 연구 위키</title><style>'''+fonts+CSS+'''</style></head><body><a class="skip" href="#main">본문으로 이동</a><aside class="sidebar"><a class="brand" href="#p0">NOS3 · OMNeT++<span>SECURITY RESEARCH WIKI</span></a><div class="search"><input id="search" type="search" aria-label="전체 문서 검색" placeholder="문서 검색 · Ctrl K"></div><nav aria-label="문서 목록">'''+nav+'''</nav><div class="sidefoot">cFS 비행 소프트웨어<br>공격 절차 · 구현 · 검증 자료</div></aside><header class="topbar"><button id="menu" class="mobile-menu" aria-label="목차 열기">☰ 목차</button><div class="crumb">연구 위키 &nbsp; / &nbsp; <strong id="current-title">개요</strong></div><div class="actions"><button id="font-size">가 +</button><button id="print">전체 인쇄 / PDF</button></div></header><div class="layout"><main class="content" id="main"><div class="eyebrow">SPACE SYSTEMS / SOFTWARE SECURITY</div><div class="searchresults article" id="searchresults" hidden></div>'''+''.join(sections)+'''<div class="pager" id="pager"></div></main><aside class="rail"><div class="rail-title">ON THIS PAGE</div><nav id="rail-links" aria-label="페이지 내 목차"></nav></aside></div><dialog aria-label="그림 확대"><button>닫기 ×</button><img alt=""></dialog><script id="asset-data" type="application/json">'''+json.dumps(assets,ensure_ascii=False).replace('<','\\u003c')+'''</script><script>'''+JS+'''</script></body></html>'''
    output.parent.mkdir(parents=True,exist_ok=True);output.write_text(doc)
    print('Single HTML:',output,'bytes:',output.stat().st_size)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,default=ROOT/'docs/research');p.add_argument('--output',type=Path,default=ROOT/'docs/research/RESEARCH_WIKI.html');a=p.parse_args();render(a.source,a.output)
