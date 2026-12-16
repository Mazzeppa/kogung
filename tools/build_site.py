"""Build the public site from data/: index.html, one page per book (b/<no>/), link-preview images (og/), sitemap and robots."""
import json, os, re, sys, hashlib, html
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://kogung.com'
P = lambda *a: os.path.join(ROOT, *a)
esc = lambda s: html.escape(str(s or ''), quote=True)
js = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')


# 예스24 애드온: 수수료를 받는다는 안내는 페이지 맨 아래에 작게 적어요
AD = '예스24 링크로 구매하시면 홈페이지 운영자가 구매 금액의 3%를 예스24로부터 수수료로 받아요.'
AD_FOOT = '책마다 있는 예스24 링크는 예스24 애드온 링크라서, 이 링크로 구매하시면 홈페이지 운영자가 구매 금액의 3%를 예스24로부터 수수료로 받아요.'


def y24(b):
    """(주소, 애드온 링크인지) — 예스24 링크가 없는 책은 ('', False)"""
    return (b[14], bool(b[15])) if len(b) > 15 and b[14] else ('', False)

# 구글 애널리틱스(GA4): kogung.com에서 열렸을 때만 불러와요 (아티팩트 미리보기·로컬 확인은 집계하지 않음)
GA_ID = 'G-FLCSK3PFGS'
GA = ("<script>if(/(^|\\.)kogung\\.com$/.test(location.hostname)){var g=document.createElement('script');g.async=1;"
      f"g.src='https://www.googletagmanager.com/gtag/js?id={GA_ID}';document.head.appendChild(g);"
      "window.dataLayer=window.dataLayer||[];window.gtag=function(){dataLayer.push(arguments)};"
      f"gtag('js',new Date());gtag('config','{GA_ID}')}}</script>")


# 따로 열리는 페이지(문장·읽는 법·15년)도 첫 페이지와 같은 메뉴
# 따로 뜨는 페이지(문장·질문·15년)를 메뉴와 본문 링크에 보일지. 지금은 숨김 — 페이지와 주소는 그대로 살아 있어요. 다시 보이려면 True로.
MENU_PAGES = False
PAGE_ITEMS = [('/lines/', '문장'), ('/ask/', '질문'), ('/15/', '15년')]
NAV_ITEMS = [('/#about', '소개'), ('/#members', '멤버'), ('/#now', '이번 바퀴'), ('/#talk', '이야기'), ('/#records', '기록')] + ([None] + PAGE_ITEMS if MENU_PAGES else [])
NAV_CSS = """.top .w{flex-wrap:wrap;column-gap:20px}.tnav{position:relative;display:flex;gap:2px;overflow-x:auto;scrollbar-width:none}.tnav::-webkit-scrollbar{display:none}
.tnav a{flex:none;padding:8px 11px;border-radius:8px;font-size:15px;font-weight:500;color:var(--soft);text-decoration:none;white-space:nowrap}.tnav a:hover{color:var(--ink);background:var(--panel)}
.tnav a.on{color:var(--ink);background:var(--panel);font-weight:600}.tnav .sep{flex:none;align-self:center;width:1px;height:16px;margin:0 8px;background:var(--line)}
@media(max-width:760px){.top .w{min-height:0;row-gap:0;padding-top:12px}.top .brand{min-height:40px}.tnav{order:3;flex:0 0 calc(100% + 20px);margin:4px -10px 0;padding:0 10px 8px;gap:4px;-webkit-mask-image:linear-gradient(90deg,#000 calc(100% - 28px),transparent);mask-image:linear-gradient(90deg,#000 calc(100% - 28px),transparent)}.tnav a{padding:8px 12px;font-size:16px;font-weight:600}.tnav .sep{margin:0 4px}}"""


def top_nav(cur=None):
    items = ''.join('<span class="sep" aria-hidden="true"></span>' if x is None else
                    f'<a href="{x[0]}"' + (' class="on" aria-current="page"' if x[0] == cur else '') + f'>{x[1]}</a>' for x in NAV_ITEMS)
    return f'<header class="top"><div class="w"><a class="brand" href="/"><i></i>고궁독서</a><nav class="tnav" aria-label="메뉴">{items}</nav></div></header>' + \
           '<script>(()=>{const n=document.querySelector(".tnav"),a=n&&n.querySelector(".on");if(a&&n.scrollWidth>n.clientWidth)n.scrollLeft=a.offsetLeft-(n.clientWidth-a.offsetWidth)/2})()</script>'


def long(d):
    y, m, dd = d.split('-'); return f'{y}년 {int(m)}월 {int(dd)}일'


ONES = ['', '한', '두', '세', '네', '다섯', '여섯', '일곱', '여덟', '아홉']
TENS = ['', '열', '스물', '서른', '마흔', '쉰', '예순', '일흔', '여든', '아흔']


def ordinal_ko(n):
    """21 -> '스물한', 20 -> '스무', 1 -> '첫' (뒤에 '번째'가 붙는 꼴)"""
    if n == 1: return '첫'
    if n == 20: return '스무'
    return TENS[n // 10] + ONES[n % 10]


def years_running(as_of):
    """2012년 4월 첫 모임부터 몇 년차인지 (4월이 되면 한 해가 늘어요)"""
    y, m = int(as_of[:4]), int(as_of[5:7])
    return y - 2012 + (1 if m >= 4 else 0)


def ways_by_book(c):
    """책 번호 -> [(방식 id, 이름)] — content.json의 WAYS에서"""
    m = {}
    for w in c.get('WAYS', []):
        for n in w['books']: m.setdefault(n, []).append((w['id'], w['name']))
    return m


def links_by_book(c):
    """책 번호 -> [(다른 책 번호, 이 책 페이지에 쓸 말)] — content.json의 LINKS(앞 책, 뒤 책, 앞 말, 뒤 말)에서"""
    m = {}
    for a, b, ta, tb in c.get('LINKS', []):
        m.setdefault(a, []).append((b, ta)); m.setdefault(b, []).append((a, tb))
    return m


def short_title(b):
    return re.sub(r'^.+? 읽기 · ', '', b[2])


def load():
    d = json.load(open(P('data', 'site.json'))); c = json.load(open(P('data', 'content.json')))
    ap = P('data', 'videos_auto.json')  # tools/youtube.py가 채널에서 찾아 붙인 영상 (손으로 넣은 VIDEO가 먼저)
    if os.path.exists(ap):
        V = c.setdefault('VIDEO', {})
        for no, vs in json.load(open(ap)).items():
            have = {x[1] for x in V.get(no, [])}
            V.setdefault(no, []).extend([k, i, []] for k, i in vs if i not in have)
            V[no].sort(key=lambda x: x[0] != '하이라이트')
    return d, c


def facts(d):
    B = d['B']; season = max(b[5] for b in B if b[2])
    nxt = min([b[0] for b in B if b[5] == season and b[2] and not b[1]] or [10 ** 9])
    done = lambda b: bool(b[2]) and (bool(b[1]) or b[0] < nxt)
    return season, done


def build_index(d, c, read, season, done):
    t = open(P('tools', 'template.html')).read()
    extra = open(P('tools', 'head_extra.html')).read() if os.path.exists(P('tools', 'head_extra.html')) else ''
    data = {k: d[k] for k in ('B', 'R', 'asOf', 'C', 'S', 'K')}
    out = (t.replace('__DATA__', js(data)).replace('__VIDEO__', js(c['VIDEO'])).replace('__STORY__', js(c['STORY'])).replace('__LINES__', js(c.get('LINES', {})))
           .replace('__TOPIC__', js(c['TOPIC'])).replace('__SEASONPICK__', js(c.get('SEASON', {}))).replace('__ASK__', js(c.get('ASK', {})))
            .replace('__XNAV__', '<span class="sep" aria-hidden="true"></span>' + ''.join(f'<a href="{h.strip("/")}/">{t}</a>' for h, t in PAGE_ITEMS) if MENU_PAGES else '')
            .replace('__DRAWCSS__', CARD_CSS).replace('__DRAWJS__', draw_script(d, c, done, ''))
            .replace('__SOCBP__', '1020' if MENU_PAGES else '760').replace('__PAGES__', 'true' if MENU_PAGES else 'false')
            .replace('__GO15__', f'      <p class="go15"><a href="15/">고궁독서 15년, 숫자로 보기 →</a><a href="15/#ways">책을 읽는 {KO_NUM[len(c.get("WAYS", []))]} 가지 방법 →</a></p>\n' if MENU_PAGES else '').replace('__FILM__', js(c.get('FILM', {}))).replace('__LINKS__', js({str(k): v for k, v in links_by_book(c).items()})).replace('__WAYN__', js({str(k): v for k, v in ways_by_book(c).items()})).replace('__READ__', str(read)).replace('__SEASON_KO__', ordinal_ko(season)).replace('__SEASON__', str(season))
           .replace('__YEARS__', str(years_running(d['asOf']))).replace('__WAYS_KO__', KO_NUM[len(c.get('WAYS', []))])
           .replace('__ASOF__', long(d['asOf'])).replace('__VERIFY__', extra + GA + '\n')
           .replace('__Y24NOTE__', f'<p class="adf">{AD_FOOT}</p>' if any(len(b) > 15 and b[14] and b[15] for b in d['B']) else ''))
    assert '__' + 'DATA__' not in out
    open(P('index.html'), 'w').write(out)


CSS = """:root{color-scheme:light dark;--bg:light-dark(#fff,#0e0e10);--ink:light-dark(#111,#f2f2f0);--soft:light-dark(#6b6b70,#a1a1a7);--line:light-dark(#ebebe9,#26262b);--panel:light-dark(#f5f5f3,#18181b);--acc:light-dark(#f2511b,#ff7b4f)}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.7 'Pretendard Variable',Pretendard,-apple-system,'Apple SD Gothic Neo','Noto Sans KR',sans-serif;word-break:keep-all;overflow-wrap:break-word}
a{color:inherit}.w{width:min(760px,100% - 40px);margin:0 auto}
.top{position:sticky;top:0;z-index:5;background:color-mix(in srgb,var(--bg) 92%,transparent);backdrop-filter:blur(12px);border-bottom:1px solid var(--line)}
.top .w{display:flex;align-items:center;justify-content:space-between;min-height:60px;gap:12px}
.brand{display:flex;align-items:center;gap:8px;font-size:19px;font-weight:800;letter-spacing:-.04em;text-decoration:none}.brand i{width:10px;height:10px;border-radius:50%;background:var(--acc)}
.top a.all{font-size:14px;font-weight:600;color:var(--soft);text-decoration:none}
.hero{display:grid;grid-template-columns:150px minmax(0,1fr);gap:28px;align-items:end;margin:40px 0 28px}
.hero img{width:100%;border-radius:4px;box-shadow:0 14px 30px -16px #0009}
.kick{margin:0 0 6px;color:var(--acc);font-size:14px;font-weight:700}
h1{margin:0;font-size:clamp(28px,5vw,40px);line-height:1.2;letter-spacing:-.04em}.au{margin:8px 0 0;color:var(--soft)}
dl{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:12px 20px;margin:0;padding:18px 0;border-block:1px solid var(--line)}
dt{font-size:13px;color:var(--soft)}dd{margin:2px 0 0;font-weight:600}
section{margin:30px 0}h2{margin:0 0 10px;font-size:20px;letter-spacing:-.03em}
ol.ask{margin:0;padding-left:1.35em;display:grid;gap:10px}ol.ask li::marker{color:var(--acc);font-weight:700}
button.cpy{display:inline-flex;align-items:center;min-height:40px;margin-top:14px;padding:0 16px;border:1px solid var(--line);border-radius:999px;background:none;color:inherit;font:inherit;font-size:14px;font-weight:600;cursor:pointer}
ul.q{list-style:none;margin:0;padding:0;display:grid;gap:10px}ul.q li{padding:14px 16px;border-radius:14px;background:var(--panel)}
ul.ln{list-style:none;margin:0;padding:0;display:grid;gap:14px}ul.ln li{padding:2px 0 2px 16px;border-left:3px solid var(--acc)}ul.ln small{display:block;margin-top:4px;font-size:13px;color:var(--soft)}
.ch{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:8px}.ch a{display:inline-flex;min-height:40px;align-items:center;padding:0 14px;border:1px solid var(--line);border-radius:999px;text-decoration:none;font-size:14px}
.muted{color:var(--soft)}.note{font-size:14px;color:var(--soft)}
.v{position:relative;aspect-ratio:16/9;border-radius:16px;overflow:hidden;background:#000}.v iframe{position:absolute;inset:0;width:100%;height:100%;border:0}
.acts{display:flex;flex-wrap:wrap;gap:8px;margin:34px 0 60px}.acts a{display:inline-flex;align-items:center;min-height:46px;padding:0 20px;border-radius:999px;font-weight:600;text-decoration:none;border:1px solid var(--line)}.acts a.p{background:var(--ink);color:var(--bg);border-color:var(--ink)}
.ch li>span{display:inline-flex;min-height:36px;align-items:center;padding:0 14px;border-radius:999px;background:var(--panel);font-size:14px}
ul.lk{list-style:none;margin:0;padding:0;display:grid;gap:12px}ul.lk li{display:grid;gap:2px}ul.lk a{font-weight:600;text-decoration:none}ul.lk a:hover{color:var(--acc)}ul.lk span{font-size:14px;color:var(--soft)}
dd a{color:var(--acc);text-decoration:none}dd a+a::before{content:' · ';color:var(--soft)}dd span+span::before{content:' · ';color:var(--soft)}
.acts a.y24b img{display:block;width:22px;height:22px;margin-right:8px;border-radius:6px}
.adf{margin:16px 0 0;font-size:11.5px;line-height:1.6;opacity:.85}
footer{padding:28px 0 40px;border-top:1px solid var(--line);font-size:14px;color:var(--soft)}footer a{margin-right:14px}
@media(max-width:560px){.hero{grid-template-columns:104px minmax(0,1fr);gap:18px;margin-top:28px}}"""


def ask_text(b, A):
    """질문 복사하기로 클립보드에 담기는 글"""
    t = b[2] if ' 읽기 · ' in b[2] else f'『{b[2]}』'
    return f'{t} 독서모임 질문\n' + '\n'.join(f'{i}. {q}' for i, q in enumerate(A, 1)) + f'\n고궁독서 kogung.com/b/{b[0]}/'


COPY_JS = ("<script>document.addEventListener('click',async e=>{const t=e.target.closest('[data-copy]');if(!t)return;const o=t.dataset.label||(t.dataset.label=t.textContent);"
           "try{await navigator.clipboard.writeText(t.dataset.copy);t.textContent='복사했어요'}catch(_){t.textContent='복사하지 못했어요'}"
           "if(window.gtag)gtag('event','ask_copy');setTimeout(()=>{t.textContent=o},2000)})</script>")


def book_page(b, d, c, season_of, done):
    no = b[0]; title = b[2]; short = re.sub(r'^.+? 읽기 · ', '', title); topic = short != title
    R = d['R'].get(str(no)) or []; story = c['STORY'].get(str(no)); video = c['VIDEO'].get(str(no)); T = c['TOPIC'].get(str(no))
    L = c.get('LINES', {}).get(str(no)) or []
    A = c.get('ASK', {}).get(str(no)) or []
    when = long(b[1]) if b[1] else ('날짜 기록 없음' if done(b) else '읽을 예정')
    seas = f'{b[5]}번째 바퀴' + (' 번외' if b[6] else '')
    if done(b):
        desc = f"{when}, 고궁독서 {seas} 모임에서 함께 읽은 " + (f"{b[3]}의 『{short}』." if b[3] and not topic else f"『{short}』." if not topic else f"주제 ‘{short}’.")
    else:
        desc = f"고궁독서 {seas}에서 읽을 " + (f"{b[3]}의 『{short}』." if b[3] else f"『{short}』.")
    if A: desc += f' 독서모임에서 나눌 질문 {len(A)}개도 실었어요.'
    if story: desc += ' ' + story
    elif R: desc += f" 멤버 한줄평: “{R[0]}”"
    desc = desc if len(desc) <= 150 else desc[:148] + '…'
    f = [('모임', when), ('바퀴', f'{b[5]}번째' + (' · 번외' if b[6] else '')), ('분야', b[4]), ('출판사', (b[11] + (f' · {b[12]}년 판' if b[12] else '')) if b[11] else '')]
    W = ways_by_book(c).get(no) or []; LK = links_by_book(c).get(no) or []; FM = c.get('FILM', {}).get(str(no)) or []
    by = {x[0]: x for x in d['B'] if x[2]}
    secs = []
    talk = f'id="talk-{no}"' in open(P('tools', 'template.html')).read()
    if story: secs.append(f'<section><h2>함께 나눈 이야기</h2><p>{esc(story)}</p>' + (f'<p><a href="/#talk-{no}">이날의 이야기 전체 보기</a></p>' if talk else '') + '</section>')
    if A: secs.append('<section id="ask"><h2>독서모임 질문</h2><ol class="ask">' + ''.join(f'<li>{esc(q)}</li>' for q in A) + '</ol>'
                      f'<button class="cpy" type="button" data-copy="{esc(ask_text(b, A))}">질문 복사하기</button>'
                      '<p class="note">고궁독서가 이 책으로 나눈 이야기에서 뽑은 질문이에요. 모임에서 자유롭게 가져다 쓰세요.' + (' <a href="/ask/">다른 책의 질문 보기</a>' if MENU_PAGES else '') + '</p></section>')
    if video:
        v = video[0][1]
        secs.append(f'<section><h2>독서모임 팟캐스트</h2><div class="v"><iframe src="https://www.youtube.com/embed/{v}?rel=0" title="고궁독서 독서모임 팟캐스트 {esc(short)}" loading="lazy" '
                    f'allow="accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe></div>'
                    + ''.join(f'<p class="note">{esc(x[0])} 이야기별로 듣기: ' + ' · '.join(f'<a href="https://www.youtube.com/watch?v={x[1]}&amp;t={t}s" target="_blank" rel="noopener">{t // 60}:{t % 60:02d} {esc(l)}</a>' for t, l in x[2]) + '</p>' for x in video if len(x) > 2 and x[2])
                    + '<p class="note">' + ' · '.join(f'<a href="https://www.youtube.com/watch?v={x[1]}" target="_blank" rel="noopener">{esc(x[0])} 유튜브에서 보기</a>' for x in video)
                    + ' · <a href="https://www.youtube.com/@kogung.reading?sub_confirmation=1" target="_blank" rel="noopener">채널 구독하기</a></p>'
                    + '</section>')
    if T:
        body = ''
        if T.get('books'): body += f'<p>{esc(T["q"])}</p><ul class="ch">' + ''.join(f'<li><span class="muted">『{esc(x)}』</span></li>' for x in T['books']) + '</ul>'
        secs.append(f'<section>{"<h2>이날 가져온 책</h2>" if T.get("books") else ""}{body}<p class="note">{esc(T.get("note", ""))}</p></section>')
    if b[8]: secs.append(f'<section><h2>모임 총평</h2><p>“{esc(b[8])}”</p></section>')
    if R: secs.append('<section><h2>멤버 한줄평</h2><ul class="q">' + ''.join(f'<li>“{esc(r)}”</li>' for r in R) + '</ul></section>')
    if L: secs.append('<section><h2>간직하고 싶은 문장</h2><ul class="ln">' + ''.join(f'<li>{esc(t)}' + (f'<small>{esc(s)}</small>' if s else '') + '</li>' for t, s in L) + '</ul></section>')
    if FM: secs.append('<section><h2>함께 떠올린 영화·드라마</h2><ul class="ch">' + ''.join(f'<li><span>〈{esc(x)}〉</span></li>' for x in FM) + '</ul></section>')
    if LK: secs.append('<section><h2>책에서 책으로</h2><ul class="lk">' + ''.join(f'<li><a href="/b/{m}/">{esc(by[m][2] if " 읽기 · " in by[m][2] else "『" + by[m][2] + "』")} · {by[m][1][:4]}</a><span>{esc(t)}</span></li>' for m, t in LK if m in by) + '</ul></section>')
    if not (story or video or b[8] or R or L or (T and T.get('books'))):
        secs.append(f'<p class="muted">{"이 모임의 이야기는 아직 기록되지 않았어요. 기록이 쌓이면 여기에 채워 둘게요." if done(b) else "아직 읽기 전이에요. 모임이 끝나면 이야기를 채워 둘게요."}</p>')
    ld = {'@context': 'https://schema.org', '@type': 'Book', 'name': short, 'url': f'{SITE}/b/{no}/'}
    if b[3] and not topic: ld['author'] = [{'@type': 'Person', 'name': a} for a in b[3].split(', ')]
    if b[11]: ld['publisher'] = {'@type': 'Organization', 'name': b[11]}
    img = f'/covers/{no}.jpg' if no in d['C'] else ''
    yu, ya = y24(b)
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(f'『{short}』' if not topic else title)}{' 독서모임 질문과 기록' if A else ''} · 고궁독서</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{SITE}/b/{no}/">
<meta property="og:type" content="article">
<meta property="og:site_name" content="고궁독서">
<meta property="og:title" content="{esc(f'『{short}』' if not topic else title)} · 고궁독서">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{SITE}/b/{no}/">
<meta property="og:image" content="{SITE}/og/{no}.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta name="theme-color" content="#f2511b">
{GA}
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<style>{CSS}</style>
<script type="application/ld+json">{js(ld)}</script>
</head>
<body>
<header class="top"><div class="w"><a class="brand" href="/"><i></i>고궁독서</a><a class="all" href="/#book-{no}">책장에서 보기 →</a></div></header>
<main class="w">
<div class="hero">{f'<img src="{img}" alt="『{esc(short)}』 표지" width="240">' if img else '<span></span>'}<div>{f'<p class="kick">{esc(b[7])}</p>' if b[7] else ''}<h1>{esc(title)}</h1>{f'<p class="au">{esc(b[3])}</p>' if b[3] else ''}</div></div>
<dl>{''.join(f'<div><dt>{k}</dt><dd>{esc(v)}</dd></div>' for k, v in f if v)}{('<div><dt>이날의 방식</dt><dd>' + ''.join(f'<a href="/15/#{i}">{esc(n)}</a>' if MENU_PAGES else f'<span>{esc(n)}</span>' for i, n in W) + '</dd></div>') if W else ''}</dl>
{''.join(secs)}
<div class="acts"><a class="p" href="/#book-{no}">고궁독서 책장에서 보기</a>{f'<a class="y24b" href="{esc(yu)}" target="_blank" rel="{"sponsored noopener" if ya else "noopener"}" ><img src="/yes24-icon.png" alt="" width="22" height="22">예스24에서 보기</a>' if yu else ''}</div>
</main>
<footer><div class="w"><p>고궁독서 · 2012년부터 같은 책을 읽고 이야기하는 독서모임</p><a href="https://www.youtube.com/@kogung.reading" target="_blank" rel="noopener">YouTube</a><a href="https://www.instagram.com/reading.in.gogung/" target="_blank" rel="noopener">Instagram</a>{f'<p class="adf">{AD}</p>' if ya else ''}</div></footer>
{COPY_JS if A else ''}
</body>
</html>
"""


WAY_NAME = {'주제별 읽기': '주제 읽기', '회차 도서 미리 정하기': '한 해 치 미리 정하기', '영화가 된 원작들': '영화가 된 원작'}


def season_way(B, sn):
    c = {}
    for b in B:
        if b[5] == sn and not b[6] and b[7]:
            t = re.sub(r' & .+$', '', re.sub(r' \(\d+권\)', '', b[7].split(' · ')[0]))
            c[t] = c.get(t, 0) + 1
    if not c: return ''
    t, n = max(c.items(), key=lambda kv: kv[1])
    return WAY_NAME.get(t, t) if n > 1 else ''


def anniversary_page(d, c, read, season, done):
    """/15/ — 15주년(2027년 4월 11일) 페이지. 숫자는 모두 시트 기록에서 계산해요."""
    import collections
    B = [b for b in d['B'] if b[2]]; R = [b for b in B if done(b)]; by = {b[0]: b for b in B}
    short = lambda b: re.sub(r'^.+? 읽기 · ', '', b[2])
    A = collections.defaultdict(list)
    for b in R:
        m = re.match(r'^작가 읽기 · (.+)$', b[2])
        for a in ([m.group(1)] if m else (b[3] or '').split(', ')):
            if a: A[a].append(b)
    def works(bs):
        out, seen = [], {}
        for b in sorted(bs, key=lambda x: x[0]):
            k = '작가 읽기' if b[2].startswith('작가 읽기 · ') else short(b)
            if k in seen: seen[k][1] += 1; continue
            seen[k] = [b, 1]; out.append(k)
        return [f'<a href="/b/{seen[k][0][0]}/">' + (k if k == '작가 읽기' else f'『{esc(k)}』') + '</a>' + (' 두 번' if seen[k][1] == 2 else f' {seen[k][1]}번' if seen[k][1] > 2 else '') for k in out]
    top = sorted([(a, bs) for a, bs in A.items() if len(bs) >= 3], key=lambda x: (-len(x[1]), x[1][0][0]))
    T = collections.defaultdict(list)
    for b in R:
        if ' 읽기 · ' not in b[2]: T[(re.sub(r'\s|\(.*?\)', '', b[2]), b[3])].append(b)
    again = [bs for bs in T.values() if len(bs) > 1]
    genre = collections.Counter(b[4] for b in R if b[4]).most_common(1)[0]
    outings = sum(1 for b in R if '나들이' in (b[7] or ''))
    extra = sum(1 for b in R if b[6])
    authors = len(A)
    seasons = []
    for sn in range(1, season + 1):
        ds = sorted(b[1] for b in R if b[5] == sn and b[1])
        w = season_way(B, sn)
        if ds and w: seasons.append((sn, ds[0][:4], ds[-1][:4], w))
    marks = [n for n in (1, 50, 100, 150, 200) if n in by and done(by[n])]
    cov = lambda b, w=96: (f'<img src="/covers/{b[0]}.jpg" alt="" width="{w}" loading="lazy">' if b[0] in d['C'] else '<span class="nc"></span>')
    first = [by[n] for n in range(1, 13) if n in by]
    years = years_running(d['asOf'])
    figs = [(str(read), '함께 읽은 책'), (str(season), '바퀴'), (str(authors), '만난 작가'), (f'{genre[1]}', f'권이 {genre[0]}'), (str(outings), '책 들고 떠난 나들이'), (str(extra), '번외 모임')]
    sec = []
    sec.append('<section><h2>숫자로 본 15년</h2><dl class="figs">' + ''.join(f'<div><dd>{v}</dd><dt>{k}</dt></div>' for v, k in figs) + '</dl></section>')
    sec.append('<section><h2>이정표가 된 책</h2><ul class="marks">' + ''.join(
        f'<li><a href="/b/{n}/">{cov(by[n])}<span class="o">{"첫" if n == 1 else str(n)} 번째 책</span><b>『{esc(short(by[n]))}』</b><span class="d">{by[n][1].replace("-", ".")}</span></a></li>' for n in marks) + '</ul></section>')
    sec.append('<section><h2>가장 많이 읽은 작가</h2><ul class="auth">' + ''.join(
        f'<li><b>{esc(a)}</b><span class="n">{len(bs)}번</span><span class="t">' + ', '.join(works(bs)) + '</span></li>' for a, bs in top) + '</ul></section>')
    if again:
        sec.append('<section><h2>몇 해 뒤 다시 읽은 책</h2><ul class="auth">' + ''.join(
            f'<li><b>『{esc(short(bs[0]))}』</b><span class="t">' + ' → '.join(f'<a href="/b/{b[0]}/">{b[1][:4]}년</a>' for b in sorted(bs, key=lambda x: x[0])) + '</span></li>' for bs in sorted(again, key=lambda bs: min(b[0] for b in bs))) + '</ul></section>')
    sec.append('<section><h2>바퀴마다 바꿔 온 책 고르는 방법</h2><ol class="ways">' + ''.join(
        f'<li><span class="s">{sn}번째 바퀴</span><b>{esc(w)}</b><span class="d">{y1}{"" if y1 == y2 else "–" + y2}</span></li>' for sn, y1, y2, w in seasons) + '</ol></section>')
    RC = c.get('RECORD')
    if RC:
        mx = max(RC['posts'].values())
        sec.append('<section><h2>기록해 온 방법</h2><p>처음엔 글을 써 와서 모였고, 지금은 녹음을 다듬어 팟캐스트로 남겨요. 기록하는 방법도 바퀴마다 조금씩 바뀌었어요.</p>'
                   '<ol class="rec">' + ''.join(f'<li><span class="y">{esc(y)}</span><b>{esc(t)}</b><span class="t">{esc(x)}</span></li>' for y, t, x in RC['steps']) + '</ol>'
                   '<h3 class="rh">카페에 남은 글, 해마다</h3><ul class="pb">' + ''.join(f'<li><span>{y}</span><i style="width:{max(2, round(v / mx * 100))}%"></i><b>{v}편</b></li>' for y, v in RC['posts'].items()) + '</ul>'
                   '<p class="note">2012년 4월부터 2020년 7월까지 카페 게시판에 남은 책 이야기 글을 셌어요. 같은 글은 한 번만 셌어요.</p>'
                   '<p class="go"><a href="#ways">고궁독서가 책을 읽는 ' + KO_NUM[len(c.get('WAYS', []))] + ' 가지 방법 ↓</a><a href="/lines/">간직하고 싶은 문장 →</a></p></section>')
    ws = ways_section(c, {b[0]: b for b in B})
    if ws: sec.append(ws)
    sec.append('<section><h2>고궁독서의 시작</h2><p>고궁독서는 상상마당 카페에서 옮겨 와 2012년 4월 11일 『나 건축가 안도 다다오』로 첫 모임을 열었어요. '
               '반장과 총무를 두고, 모임 전날 밤이나 당일 카페 게시판에 책 이야기를 써 올린 뒤 만났어요. 첫해 열두 권에 남은 글만 서른아홉 편이에요.</p>'
               '<ul class="shelf">' + ''.join(f'<li><a href="/b/{b[0]}/" title="『{esc(short(b))}』">{cov(b, 64)}</a></li>' for b in first) + '</ul></section>')
    desc = f'2012년 4월 11일 첫 모임부터 {read}권까지. 고궁독서가 15년 동안 함께 읽은 책을 숫자와 이야기로 모았어요.'
    css = CSS + """
.hero15{padding:56px 0 30px}.hero15 .k{margin:0 0 10px;color:var(--acc);font-weight:700}.hero15 h1{font-size:clamp(34px,7vw,60px)}
.hero15 p{margin:14px 0 0;font-size:17px;text-wrap:pretty}.dday{display:inline-flex;align-items:baseline;gap:8px;margin-top:20px;padding:10px 18px;border-radius:999px;background:var(--ink);color:var(--bg);font-weight:700}
.figs{grid-template-columns:repeat(3,minmax(0,1fr));border:0;padding:0}.figs div{padding:16px;border-radius:16px;background:var(--panel)}.figs dd{margin:0;font-size:34px;font-weight:800;letter-spacing:-.04em}.figs dt{font-size:14px}
.marks{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(120px,1fr));gap:16px}.marks a{display:grid;gap:4px;text-decoration:none}.marks img{width:96px;border-radius:3px;box-shadow:0 8px 20px -12px #0009}.marks .o{font-size:13px;font-weight:700;color:var(--acc)}.marks .d{font-size:13px;color:var(--soft)}
.auth{list-style:none;margin:0;padding:0;display:grid;gap:8px}.auth li{display:grid;grid-template-columns:auto auto minmax(0,1fr);gap:4px 12px;align-items:baseline;padding:12px 0;border-bottom:1px solid var(--line)}.auth .n{color:var(--acc);font-weight:700}.auth .t{font-size:14px;color:var(--soft)}.auth .t a{color:inherit}
.ways{list-style:none;margin:0;padding:0;display:grid;gap:6px}.ways li{display:grid;grid-template-columns:110px minmax(0,1fr) auto;gap:10px;align-items:baseline;padding:10px 0;border-bottom:1px solid var(--line)}.ways .s,.ways .d{font-size:14px;color:var(--soft)}
.rec{list-style:none;margin:16px 0 0;padding:0;display:grid;gap:0}.rec li{display:grid;grid-template-columns:64px minmax(0,1fr);gap:2px 14px;padding:12px 0;border-bottom:1px solid var(--line)}.rec .y{grid-row:span 2;color:var(--acc);font-weight:700}.rec .t{font-size:14px;color:var(--soft)}
.rh{margin:26px 0 10px;font-size:16px}.pb{list-style:none;margin:0;padding:0;display:grid;gap:6px}.pb li{display:grid;grid-template-columns:44px minmax(0,1fr) 44px;gap:10px;align-items:center;font-size:14px}.pb i{display:block;height:12px;border-radius:3px;background:var(--acc)}.pb span{color:var(--soft)}.pb b{font-weight:600}
.go{display:flex;flex-wrap:wrap;gap:6px 18px;margin-top:14px;font-weight:600}.go a{color:var(--acc);text-decoration:none}
.shelf{list-style:none;margin:16px 0 0;padding:0;display:flex;flex-wrap:wrap;gap:8px}.shelf img{width:64px;border-radius:2px;display:block}
@media(max-width:560px){.figs{grid-template-columns:repeat(2,minmax(0,1fr))}.auth li{grid-template-columns:auto minmax(0,1fr)}.auth .t{grid-column:1/-1}.ways li{grid-template-columns:92px minmax(0,1fr)}.ways .d{grid-column:2}}"""
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>고궁독서 15년 · 2012–2027</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{SITE}/15/">
<meta property="og:type" content="website">
<meta property="og:site_name" content="고궁독서">
<meta property="og:title" content="고궁독서 15년">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{SITE}/15/">
<meta property="og:image" content="{SITE}/og.jpg">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta name="theme-color" content="#f2511b">
{GA}
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<style>{css}{NAV_CSS}{WAYS_CSS}</style>
</head>
<body>
{top_nav('/15/')}
<main class="w">
<div class="hero15"><p class="k">2012.04.11 – 2027.04.11</p><h1>고궁독서 15년</h1>
<p>2012년 4월 11일 『나 건축가 안도 다다오』로 시작한 고궁독서가 2027년 4월 11일에 15주년을 맞아요. 그동안 함께 읽은 {read}권을 숫자와 이야기로 모았어요.</p>
<p class="dday" id="dday" hidden></p></div>
{''.join(sec)}
<div class="acts"><a class="p" href="/">책장 전체 보기</a><a href="https://www.instagram.com/reading.in.gogung/" target="_blank" rel="noopener">인스타그램</a><a href="https://www.youtube.com/@kogung.reading" target="_blank" rel="noopener">유튜브</a></div>
</main>
<footer><div class="w"><p>고궁독서 · 2012년부터 같은 책을 읽고 이야기하는 독서모임 · 기록 기준 {long(d['asOf'])}</p></div></footer>
<script>(()=>{{const e=document.getElementById('dday'),t=new Date('2027-04-11T00:00:00+09:00'),n=Math.ceil((t-new Date())/864e5);e.textContent=n>0?`15주년까지 D-${{n}}`:n===0?'오늘, 15주년이에요':'15주년을 지나 함께 읽고 있어요';e.hidden=false}})();</script>
</body>
</html>
"""


def shell(path, title, desc, css, body, script='', head=''):
    """새 페이지(/lines/, /ask/)의 공통 틀 — 책 페이지와 같은 머리·꼬리"""
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} · 고궁독서</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{SITE}{path}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="고궁독서">
<meta property="og:title" content="{esc(title)} · 고궁독서">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{SITE}{path}">
<meta property="og:image" content="{SITE}/og.jpg">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta name="theme-color" content="#f2511b">
{GA}
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
{head}
<style>{CSS}{NAV_CSS}{css}</style>
</head>
<body>
{top_nav(path)}
<main class="w">
{body}
<div class="acts"><a class="p" href="/">고궁독서 책장 보기</a><a href="/lines/">간직하고 싶은 문장</a><a href="/ask/">독서모임 질문</a><a href="/15/">고궁독서 15년</a></div>
</main>
<footer><div class="w"><p>고궁독서 · 2012년부터 같은 책을 읽고 이야기하는 독서모임</p><a href="https://www.youtube.com/@kogung.reading" target="_blank" rel="noopener">YouTube</a><a href="https://www.instagram.com/reading.in.gogung/" target="_blank" rel="noopener">Instagram</a></div></footer>
{script}
</body>
</html>
"""


PAGE_CSS = """
.ph{padding:48px 0 10px}.ph .k{margin:0 0 8px;color:var(--acc);font-weight:700}.ph p{margin:12px 0 0;font-size:17px;text-wrap:pretty}
.toc{display:flex;flex-wrap:wrap;gap:8px;margin:22px 0 0;padding:0;list-style:none}.toc a{display:inline-flex;min-height:38px;align-items:center;padding:0 14px;border:1px solid var(--line);border-radius:999px;font-size:14px;text-decoration:none}
.bk{display:grid;grid-template-columns:64px minmax(0,1fr);gap:4px 18px;padding:26px 0;border-top:1px solid var(--line)}.bk>a img{width:64px;border-radius:2px;box-shadow:0 8px 18px -12px #0009;display:block}
.bk h2{margin:0;font-size:18px}.bk h2 a{text-decoration:none}.bk h2 a:hover{color:var(--acc)}.bk h2 span{margin-left:6px;font-size:14px;font-weight:500;color:var(--soft)}.bk ul.ln{margin-top:12px}.bk>div{min-width:0}
ul.ln li.hit{background:color-mix(in srgb,var(--acc) 12%,transparent);border-radius:0 8px 8px 0;transition:background .3s}
button.pick{display:inline-flex;align-items:center;min-height:44px;margin-top:20px;padding:0 20px;border:0;border-radius:999px;background:var(--ink);color:var(--bg);font:inherit;font-weight:600;cursor:pointer}
.wy{padding:26px 0;border-top:1px solid var(--line);scroll-margin-top:80px}.wy h2{display:flex;gap:10px;align-items:baseline}.wy h2 .n{font-size:14px;color:var(--acc)}.wy p{margin:0}
.wy ul.ch{margin-top:12px}.wy ul.ch a span{margin-left:6px;color:var(--soft)}.wy .more{margin-top:10px;font-size:15px;font-weight:600}.wy .more a{color:var(--acc);text-decoration:none}
@media(max-width:560px){.bk{grid-template-columns:48px minmax(0,1fr);gap:4px 14px}.bk>a img{width:48px}}"""


CARD_CSS = """
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:16px}.chips button{min-height:42px;padding:0 16px;border:1px solid var(--line);border-radius:999px;background:var(--bg);color:inherit;font:inherit;font-size:15px;font-weight:600;cursor:pointer}
.chips button[aria-pressed="true"]{background:var(--ink);color:var(--bg);border-color:var(--ink)}
.dwrap{container-type:inline-size;max-width:420px;margin-top:20px;scroll-margin-top:130px}
.dcard{display:flex;flex-direction:column;min-height:125cqw;padding:8.9cqw 8.9cqw 8.1cqw;border-radius:14px;background:var(--cb);color:#f7f4ee;box-shadow:0 18px 40px -24px #0009}
.dcard .db{display:flex;align-items:center;gap:1.4cqw;font-size:max(13px,2.8cqw);font-weight:800;letter-spacing:-.04em}.dcard .db i{width:max(7px,1.5cqw);height:max(7px,1.5cqw);border-radius:50%;background:var(--ca)}
.dcard .dq{flex:1;display:flex;flex-direction:column;justify-content:center;padding:7cqw 0}
.dcard .m{font-family:'IBM Plex Sans KR',serif;font-weight:600;font-size:14cqw;line-height:.6;height:6.5cqw;color:var(--ca)}
.dcard p{margin:0;font-family:'IBM Plex Sans KR','Pretendard Variable',Pretendard,sans-serif;font-weight:500;letter-spacing:-.025em;line-height:1.62;text-wrap:pretty}.dcard p span{display:block;text-wrap:balance}
.dcard .ds{display:flex;align-items:flex-end;gap:2.8cqw}.dcard .ds img{width:14cqw;border-radius:2px;box-shadow:0 8px 18px -8px #0009}
.dcard .ds div{flex:1;min-width:0}.dcard .ds b{display:block;font-family:'IBM Plex Sans KR','Pretendard Variable',sans-serif;font-weight:600;font-size:max(14px,3.15cqw);line-height:1.3}.dcard .ds span{display:block;margin-top:2px;font-size:max(12px,2.4cqw);color:var(--cs)}
.dcard .ds small{font-size:max(11px,2.2cqw);font-weight:600;color:var(--cs);white-space:nowrap}
.dact{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}.dact button,.dact a{display:inline-flex;align-items:center;min-height:44px;padding:0 18px;border-radius:999px;border:1px solid var(--line);background:var(--bg);color:inherit;font:inherit;font-size:15px;font-weight:600;text-decoration:none;cursor:pointer}
.dact button.p{background:var(--ink);color:var(--bg);border-color:var(--ink)}.dact button:disabled{opacity:.6}"""
DRAW_CSS = """
.draw{margin:26px 0 10px;padding:22px;border-radius:22px;background:var(--panel);scroll-margin-top:120px}.draw h2{margin:0 0 6px}.draw>p{margin:0;font-size:15px;color:var(--soft)}
h2.lh{margin:34px 0 0}""" + CARD_CSS
PLEX = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
        '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+KR:wght@500;600&display=swap">')


def cover_tones(d, nos):
    """문장 카드 배경으로 쓸 책별 색 [바탕, 흐린 글자, 포인트] — 표지에서 뽑아 data/cover_colors.json에 적어 둬요 (표지가 바뀔 때만 다시 계산)"""
    cp = P('data', 'cover_colors.json'); cache = json.load(open(cp)) if os.path.exists(cp) else {}
    out, dirty = {}, False
    for no in nos:
        f = P('covers', f'{no}.jpg'); k = None
        if no in d['C'] and os.path.exists(f):
            k = hashlib.sha1(open(f, 'rb').read()).hexdigest()[:12]
            if cache.get(str(no), {}).get('k') != k:
                import quote_cards as qc
                h, s = qc.cover_color(f)
                cache[str(no)] = {'k': k, 'c': [qc.tone(h, s, .19), qc.tone(h, s, .72, .25), qc.tone(h, s, .66, .7)]}; dirty = True
        out[no] = cache[str(no)]['c'] if k else ['#2f2a26', '#b9b1a8', '#e0a184']
    if dirty: json.dump(cache, open(cp, 'w'), ensure_ascii=False, indent=0, sort_keys=True)
    return out


def lines_of(d, c, done):
    """기록이 끝난 모임의 문장 [(번호, [[문장, 쪽], …])], 최근 모임부터"""
    by = {b[0]: b for b in d['B'] if b[2]}
    L = [(int(k), v) for k, v in c.get('LINES', {}).items() if v and int(k) in by and done(by[int(k)])]
    L.sort(key=lambda x: -x[0])
    return by, L


def draw_script(d, c, done, base):
    """문장 뽑기 스크립트(tools/lines_draw.js)에 문장·책·표지 경로를 채워 넣은 <script>. base는 첫 화면 '' / 따로 뜨는 페이지 '/'"""
    by, L = lines_of(d, c, done)
    tag = c.get('LTAG', {}); key = lambda no, t: str(no) + '|' + re.sub(r'\s+', '', t)[:24]
    tones = cover_tones(d, [no for no, _ in L])
    draw = [{'t': t, 'p': sp, 'n': no, 'g': tag.get(key(no, t), [])} for no, v in L for t, sp in v]
    books = {no: {'t': by[no][2] if ' 읽기 · ' in by[no][2] else f'『{by[no][2]}』', 'a': by[no][3], 'c': tones[no], 'i': 1 if no in d['C'] else 0} for no, _ in L}
    return '<script>' + open(P('tools', 'lines_draw.js')).read().replace('__DRAW__', js(draw)).replace('__BOOKS__', js(books)).replace('__BASE__', base) + '</script>'


def lines_page(d, c, done):
    """/lines/ — 고민으로 문장 뽑기 + 간직하고 싶은 문장 모음 (책마다 모아, 최근 모임부터)"""
    by, L = lines_of(d, c, done)
    n = sum(len(v) for _, v in L)
    cov = lambda b: (f'<img src="/covers/{b[0]}.jpg" alt="" width="64" loading="lazy">' if b[0] in d['C'] else '<span></span>')
    body = (f'<div class="ph"><p class="k">간직하고 싶은 문장</p><h1>함께 읽은 책에서 옮겨 적은 문장 {n}개</h1>'
            f'<p>모임마다 멤버들이 마음에 남은 문장을 옮겨 적었어요. 책에 실린 문장만, 쪽수와 함께 {len(L)}권에서 모았어요.</p></div>'
            '<section class="draw" id="draw"><h2>고민으로 문장 뽑기</h2><p>요즘 마음에 가까운 말을 하나 골라 보세요. 함께 읽은 책에서 문장 한 줄을 뽑아 드려요.</p>'
            '<div class="chips" id="chips"></div>'
            '<div class="dwrap" id="dwrap" hidden><div class="dcard" id="dcard" aria-live="polite"></div>'
            '<div class="dact"><button class="p" id="again" type="button">다른 문장 뽑기</button><button id="save" type="button">이미지로 저장</button><button id="savest" type="button">스토리용 저장</button><a id="dbook" href="/">이 책의 기록 보기</a></div></div></section>'
            '<h2 class="lh">책마다 모아 보기</h2>')
    for no, v in L:
        b = by[no]; t = esc(b[2] if ' 읽기 · ' in b[2] else f'『{b[2]}』')
        body += (f'<section class="bk" id="b{no}"><a href="/b/{no}/" aria-hidden="true" tabindex="-1">{cov(b)}</a><div><h2><a href="/b/{no}/">{t}</a><span>{b[1][:4]}</span></h2>'
                 '<ul class="ln">' + ''.join(f'<li>{esc(x)}' + (f'<small>{esc(sp)}</small>' if sp else '') + '</li>' for x, sp in v) + '</ul></div></section>')
    script = draw_script(d, c, done, '/')
    desc = f'요즘 고민을 고르면 고궁독서가 함께 읽은 책에서 문장 한 줄을 뽑아 드려요. {len(L)}권에서 멤버들이 옮겨 적은 문장 {n}개를 쪽수와 함께 모았어요.'
    return shell('/lines/', '간직하고 싶은 문장', desc, PAGE_CSS + DRAW_CSS, body, script, PLEX)


ASK_CSS = """
.find{display:block;width:100%;min-height:48px;margin:22px 0 4px;padding:0 16px;border:1px solid var(--line);border-radius:14px;background:var(--bg);color:inherit;font:inherit}
details.ak{border-top:1px solid var(--line)}details.ak:last-of-type{border-bottom:1px solid var(--line)}
details.ak summary{display:grid;grid-template-columns:40px minmax(0,1fr) auto;gap:14px;align-items:center;padding:12px 0;cursor:pointer;list-style:none}details.ak summary::-webkit-details-marker{display:none}
details.ak summary img,details.ak summary>span:first-child{width:40px;border-radius:2px;display:block}
details.ak summary b{display:block;line-height:1.35}details.ak summary small{display:block;font-size:13px;color:var(--soft)}
details.ak summary em{font-style:normal;font-size:13px;font-weight:600;color:var(--acc);white-space:nowrap}details.ak[open] summary em{opacity:.5}
details.ak .in{padding:4px 0 22px 54px}details.ak .in a{font-size:14px;font-weight:600;color:var(--acc);text-decoration:none;margin-left:14px}
h2.gh{margin:36px 0 12px}.none{padding:30px 0;color:var(--soft)}
@media(max-width:560px){details.ak .in{padding-left:0}}"""


def ask_page(d, c, done):
    """/ask/ — 책마다 독서모임 질문 (나눈 이야기에서 뽑은 질문, 책 제목 가나다순 + 주제·작가 읽기)"""
    by = {b[0]: b for b in d['B'] if b[2]}
    A = [(by[int(k)], v) for k, v in c.get('ASK', {}).items() if v and int(k) in by and done(by[int(k)])]
    books = sorted([x for x in A if ' 읽기 · ' not in x[0][2]], key=lambda x: (x[0][2], x[0][0]))
    topics = sorted([x for x in A if ' 읽기 · ' in x[0][2]], key=lambda x: x[0][0])
    nq = sum(len(v) for _, v in A)
    def item(b, v):
        no = b[0]; t = b[2] if ' 읽기 · ' in b[2] else f'『{b[2]}』'
        img = f'<img src="/covers/{no}.jpg" alt="" width="40" loading="lazy">' if no in d['C'] else '<span></span>'
        sub = ' · '.join(x for x in (b[3], b[4], b[1][:4]) if x)
        return (f'<details class="ak" id="a{no}" data-k="{esc((b[2] + " " + b[3]).lower())}"><summary>{img}<span><b>{esc(t)}</b><small>{esc(sub)}</small></span><em>질문 {len(v)}개</em></summary>'
                '<div class="in"><ol class="ask">' + ''.join(f'<li>{esc(q)}</li>' for q in v) + '</ol>'
                f'<button class="cpy" type="button" data-copy="{esc(ask_text(b, v))}">질문 복사하기</button><a href="/b/{no}/">이 모임의 기록 보기 →</a></div></details>')
    body = (f'<div class="ph"><p class="k">독서모임 질문</p><h1>함께 읽은 책 {len(A)}권의 독서모임 질문 {nq}개</h1>'
            '<p>고궁독서가 책마다 실제로 나눈 이야기에서 질문을 뽑았어요. 독서모임 발제나 혼자 읽고 생각을 정리할 때 자유롭게 가져다 쓰세요. 책을 누르면 질문이 펼쳐져요.</p>'
            '<input class="find" id="find" type="search" placeholder="책 제목이나 작가로 찾기" aria-label="책 제목이나 작가로 찾기"></div>'
            '<div id="aks">' + ''.join(item(b, v) for b, v in books) + '</div>'
            + (f'<h2 class="gh" id="th">주제·작가 읽기 모임</h2><div id="aks2">' + ''.join(item(b, v) for b, v in topics) + '</div>' if topics else '')
            + '<p class="none" id="none" hidden>찾는 책이 아직 없어요. 질문은 이야기가 기록된 모임부터 채우고 있어요.</p>')
    script = COPY_JS + ("<script>(()=>{const f=document.getElementById('find'),it=[...document.querySelectorAll('details.ak')],th=document.getElementById('th'),no=document.getElementById('none');"
                        "f.addEventListener('input',()=>{const q=f.value.trim().toLowerCase();let n=0;it.forEach(d=>{const ok=!q||d.dataset.k.includes(q);d.hidden=!ok;if(ok)n++});"
                        "if(th)th.hidden=!!q&&!it.some(d=>!d.hidden&&d.parentNode.id==='aks2');no.hidden=n>0});"
                        "const h=location.hash.match(/^#a(\\d+)$/);if(h){const d=document.getElementById('a'+h[1]);if(d){d.open=true;d.scrollIntoView({block:'start'})}}})()</script>")
    desc = f'고궁독서가 함께 읽은 책 {len(A)}권의 독서모임 질문 {nq}개. 실제로 나눈 이야기에서 뽑은 발제 질문을 책마다 모았어요.'
    return shell('/ask/', '독서모임 질문', desc, PAGE_CSS + ASK_CSS, body, script)


KO_NUM = ['', '한', '두', '세', '네', '다섯', '여섯', '일곱', '여덟', '아홉', '열', '열한', '열두', '열세', '열네', '열다섯', '열여섯', '열일곱', '열여덟', '열아홉', '스무']


def ways_section(c, by):
    """15년 페이지 안의 '책을 읽는 N 가지 방법' (예전 /ways/ 페이지를 옮겨 옴, 항목 주소 #id 그대로)"""
    W = c.get('WAYS', [])
    if not W: return ''
    k = KO_NUM[len(W)] if len(W) < len(KO_NUM) else str(len(W))
    out = (f'<section id="ways"><h2>책을 읽는 {k} 가지 방법</h2>'
           '<p>같은 책을 읽고 이야기하는 데에도 여러 길이 있었어요. 2012년부터 카페에 남은 글과 모임 기록에서, 실제로 해 본 방법만 모았어요. 책 제목을 누르면 그 모임의 기록이 열려요.</p>'
           '<ul class="toc">' + ''.join(f'<li><a href="#{w["id"]}">{esc(w["name"])}</a></li>' for w in W) + '</ul>')
    for i, w in enumerate(W, 1):
        bs = [by[n] for n in w['books'] if n in by]
        out += (f'<div class="wy" id="{w["id"]}"><h3><span class="n">{i:02d}</span>{esc(w["name"])}</h3><p>{esc(w["desc"])}</p>'
                '<ul class="ch">' + ''.join(f'<li><a href="/b/{b[0]}/">{esc(b[2] if " 읽기 · " in b[2] else "『" + b[2] + "』")}<span>{b[1][:4]}</span></a></li>' for b in bs) + '</ul>'
                + (f'<p class="more"><a href="{w["more"][0].replace("/ways/", "/15/")}">{esc(w["more"][1])} →</a></p>' if w.get('more') else '') + '</div>')
    return out + '</section>'


WAYS_CSS = """
.toc{display:flex;flex-wrap:wrap;gap:8px;margin:18px 0 6px;padding:0;list-style:none}.toc a{display:inline-flex;min-height:38px;align-items:center;padding:0 14px;border:1px solid var(--line);border-radius:999px;font-size:14px;text-decoration:none}
.wy{padding:22px 0;border-top:1px solid var(--line);scroll-margin-top:120px}.wy h3{display:flex;gap:10px;align-items:baseline;margin:0 0 6px;font-size:18px}.wy h3 .n{font-size:14px;color:var(--acc)}.wy p{margin:0}
.wy ul.ch{margin-top:12px}.wy ul.ch a span{margin-left:6px;color:var(--soft)}.wy .more{margin-top:10px;font-size:15px;font-weight:600}.wy .more a{color:var(--acc);text-decoration:none}
#ways{scroll-margin-top:120px}"""

REDIRECT_WAYS = """<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><title>책을 읽는 방법 · 고궁독서</title>
<link rel="canonical" href="https://kogung.com/15/#ways"><meta name="robots" content="noindex">
<meta http-equiv="refresh" content="0;url=/15/#ways">
<script>location.replace('/15/'+(location.hash&&location.hash.length>1?location.hash:'#ways'))</script></head>
<body><p><a href="/15/#ways">고궁독서 15년 페이지의 ‘책을 읽는 방법’으로 옮겼어요 →</a></p></body></html>
"""

def main():
    import art
    d, c = load(); season, done = facts(d)
    titled = [b for b in d['B'] if b[2]]
    read = sum(1 for b in titled if done(b))
    d['C'] = sorted(set(d['C'])); build_index(d, c, read, season, done)
    os.makedirs(P('og'), exist_ok=True)
    hpath = P('og', '_hash.json'); H = json.load(open(hpath)) if os.path.exists(hpath) else {}
    made = 0; keep = set()
    for b in titled:
        no = b[0]; keep.add(str(no))
        os.makedirs(P('b', str(no)), exist_ok=True)
        open(P('b', str(no), 'index.html'), 'w').write(book_page(b, d, c, season, done))
        cov = P('covers', f'{no}.jpg') if no in d['C'] else None
        key = hashlib.sha1(json.dumps([b[1], b[2], b[3], b[5], 3] + ([hashlib.sha1(open(cov, 'rb').read()).hexdigest()] if cov else [])).encode()).hexdigest()
        if H.get(str(no)) != key or not os.path.exists(P('og', f'{no}.jpg')):
            art.og_image(b, cov, P('og', f'{no}.jpg')); H[str(no)] = key; made += 1
    for k in list(H):
        if k not in keep: H.pop(k)
    import shutil  # 시트에서 제목이 지워진 책의 페이지와 미리보기는 정리
    for k in os.listdir(P('b')):
        if k not in keep: shutil.rmtree(P('b', k))
    for f in os.listdir(P('og')):
        if f.endswith('.jpg') and f[:-4] not in keep: os.remove(P('og', f))
    json.dump(H, open(hpath, 'w'), indent=0, sort_keys=True)
    os.makedirs(P('15'), exist_ok=True)
    open(P('15', 'index.html'), 'w').write(anniversary_page(d, c, read, season, done))
    os.makedirs(P('lines'), exist_ok=True); open(P('lines', 'index.html'), 'w').write(lines_page(d, c, done))
    os.makedirs(P('ask'), exist_ok=True); open(P('ask', 'index.html'), 'w').write(ask_page(d, c, done))
    os.makedirs(P('ways'), exist_ok=True); open(P('ways', 'index.html'), 'w').write(REDIRECT_WAYS)  # 옛 주소는 15년 페이지로
    urls = [f'{SITE}/', f'{SITE}/15/', f'{SITE}/lines/', f'{SITE}/ask/'] + [f'{SITE}/b/{b[0]}/' for b in titled]
    open(P('sitemap.xml'), 'w').write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                       + ''.join(f'<url><loc>{u}</loc><lastmod>{d["asOf"]}</lastmod></url>\n' for u in urls) + '</urlset>\n')
    open(P('robots.txt'), 'w').write(f'User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n')
    print(f'index: {read} read, season {season}; book pages {len(titled)}; previews drawn {made}')


if __name__ == '__main__':
    main()
