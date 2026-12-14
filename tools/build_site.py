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


def load():
    d = json.load(open(P('data', 'site.json'))); c = json.load(open(P('data', 'content.json')))
    return d, c


def facts(d):
    B = d['B']; season = max(b[5] for b in B if b[2])
    nxt = min([b[0] for b in B if b[5] == season and b[2] and not b[1]] or [10 ** 9])
    done = lambda b: bool(b[2]) and (bool(b[1]) or b[0] < nxt)
    return season, done


def build_index(d, c, read, season):
    t = open(P('tools', 'template.html')).read()
    extra = open(P('tools', 'head_extra.html')).read() if os.path.exists(P('tools', 'head_extra.html')) else ''
    data = {k: d[k] for k in ('B', 'R', 'asOf', 'C', 'S', 'K')}
    out = (t.replace('__DATA__', js(data)).replace('__VIDEO__', js(c['VIDEO'])).replace('__STORY__', js(c['STORY'])).replace('__LINES__', js(c.get('LINES', {})))
           .replace('__TOPIC__', js(c['TOPIC'])).replace('__READ__', str(read)).replace('__SEASON_KO__', ordinal_ko(season)).replace('__SEASON__', str(season))
           .replace('__YEARS__', str(years_running(d['asOf'])))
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
ul.q{list-style:none;margin:0;padding:0;display:grid;gap:10px}ul.q li{padding:14px 16px;border-radius:14px;background:var(--panel)}
ul.ln{list-style:none;margin:0;padding:0;display:grid;gap:14px}ul.ln li{padding:2px 0 2px 16px;border-left:3px solid var(--acc)}ul.ln small{display:block;margin-top:4px;font-size:13px;color:var(--soft)}
.ch{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:8px}.ch a{display:inline-flex;min-height:40px;align-items:center;padding:0 14px;border:1px solid var(--line);border-radius:999px;text-decoration:none;font-size:14px}
.muted{color:var(--soft)}.note{font-size:14px;color:var(--soft)}
.v{position:relative;aspect-ratio:16/9;border-radius:16px;overflow:hidden;background:#000}.v iframe{position:absolute;inset:0;width:100%;height:100%;border:0}
.acts{display:flex;flex-wrap:wrap;gap:8px;margin:34px 0 60px}.acts a{display:inline-flex;align-items:center;min-height:46px;padding:0 20px;border-radius:999px;font-weight:600;text-decoration:none;border:1px solid var(--line)}.acts a.p{background:var(--ink);color:var(--bg);border-color:var(--ink)}
.acts a.y24b{background:#eef6ff;color:#111;border:2px solid #0080ff;font-weight:700;box-shadow:0 8px 20px -10px #0080ffb3}.y24b img{display:block;height:17px;width:auto;margin-right:1px}
.adf{margin:16px 0 0;font-size:11.5px;line-height:1.6;opacity:.85}
footer{padding:28px 0 40px;border-top:1px solid var(--line);font-size:14px;color:var(--soft)}footer a{margin-right:14px}
@media(max-width:560px){.hero{grid-template-columns:104px minmax(0,1fr);gap:18px;margin-top:28px}}"""


def book_page(b, d, c, season_of, done):
    no = b[0]; title = b[2]; short = re.sub(r'^.+? 읽기 · ', '', title); topic = short != title
    R = d['R'].get(str(no)) or []; story = c['STORY'].get(str(no)); video = c['VIDEO'].get(str(no)); T = c['TOPIC'].get(str(no))
    L = c.get('LINES', {}).get(str(no)) or []
    when = long(b[1]) if b[1] else ('날짜 기록 없음' if done(b) else '읽을 예정')
    seas = f'{b[5]}번째 바퀴' + (' 번외' if b[6] else '')
    if done(b):
        desc = f"{when}, 고궁독서 {seas} 모임에서 함께 읽은 " + (f"{b[3]}의 『{short}』." if b[3] and not topic else f"『{short}』." if not topic else f"주제 ‘{short}’.")
    else:
        desc = f"고궁독서 {seas}에서 읽을 " + (f"{b[3]}의 『{short}』." if b[3] else f"『{short}』.")
    if story: desc += ' ' + story
    elif R: desc += f" 멤버 한줄평: “{R[0]}”"
    desc = desc if len(desc) <= 150 else desc[:148] + '…'
    f = [('모임', when), ('바퀴', f'{b[5]}번째' + (' · 번외' if b[6] else '')), ('분야', b[4]), ('출판사', (b[11] + (f' · {b[12]}년 판' if b[12] else '')) if b[11] else '')]
    secs = []
    talk = f'id="talk-{no}"' in open(P('tools', 'template.html')).read()
    if story: secs.append(f'<section><h2>함께 나눈 이야기</h2><p>{esc(story)}</p>' + (f'<p><a href="/#talk-{no}">이날의 이야기 전체 보기</a></p>' if talk else '') + '</section>')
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
<title>{esc(f'『{short}』' if not topic else title)} · 고궁독서</title>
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
<dl>{''.join(f'<div><dt>{k}</dt><dd>{esc(v)}</dd></div>' for k, v in f if v)}</dl>
{''.join(secs)}
<div class="acts"><a class="p" href="/#book-{no}">고궁독서 책장에서 보기</a>{f'<a class="y24b" href="{esc(yu)}" target="_blank" rel="{"sponsored noopener" if ya else "noopener"}" aria-label="예스24에서 보기"><img src="/yes24.svg" alt="" width="48" height="17">에서 보기</a>' if yu else ''}</div>
</main>
<footer><div class="w"><p>고궁독서 · 2012년부터 같은 책을 읽고 이야기하는 독서모임</p><a href="https://www.youtube.com/@kogung.reading" target="_blank" rel="noopener">YouTube</a><a href="https://www.instagram.com/reading.in.gogung/" target="_blank" rel="noopener">Instagram</a>{f'<p class="adf">{AD}</p>' if ya else ''}</div></footer>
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
<style>{css}</style>
</head>
<body>
<header class="top"><div class="w"><a class="brand" href="/"><i></i>고궁독서</a><a class="all" href="/">책장 전체 보기 →</a></div></header>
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


def main():
    import art
    d, c = load(); season, done = facts(d)
    titled = [b for b in d['B'] if b[2]]
    read = sum(1 for b in titled if done(b))
    d['C'] = sorted(set(d['C'])); build_index(d, c, read, season)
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
    urls = [f'{SITE}/', f'{SITE}/15/'] + [f'{SITE}/b/{b[0]}/' for b in titled]
    open(P('sitemap.xml'), 'w').write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                       + ''.join(f'<url><loc>{u}</loc><lastmod>{d["asOf"]}</lastmod></url>\n' for u in urls) + '</urlset>\n')
    open(P('robots.txt'), 'w').write(f'User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n')
    print(f'index: {read} read, season {season}; book pages {len(titled)}; previews drawn {made}')


if __name__ == '__main__':
    main()
