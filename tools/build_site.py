"""Build the public site from data/: index.html, one page per book (b/<no>/), link-preview images (og/), sitemap and robots."""
import json, os, re, sys, hashlib, html
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://kogung.com'
P = lambda *a: os.path.join(ROOT, *a)
esc = lambda s: html.escape(str(s or ''), quote=True)
js = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')


# 예스24 애드온: 수수료를 받는 링크에 마우스를 올리면 그 사실이 말풍선으로 떠요 (터치 화면은 버튼 아래에 적어 둬요)
AD = '예스24 링크로 구매하시면 홈페이지 운영자가 구매 금액의 3%를 예스24로부터 수수료로 받아요.'
AD_FOOT = '책마다 있는 예스24 링크는 예스24 애드온 링크라서, 이 링크로 구매하시면 홈페이지 운영자가 구매 금액의 3%를 예스24로부터 수수료로 받아요.'


def y24(b):
    """(주소, 애드온 링크인지) — 예스24 링크가 없는 책은 ('', False)"""
    return (b[14], bool(b[15])) if len(b) > 15 and b[14] else ('', False)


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
    out = (t.replace('__DATA__', js(data)).replace('__VIDEO__', js(c['VIDEO'])).replace('__STORY__', js(c['STORY']))
           .replace('__TOPIC__', js(c['TOPIC'])).replace('__READ__', str(read)).replace('__SEASON_KO__', ordinal_ko(season)).replace('__SEASON__', str(season))
           .replace('__YEARS__', str(years_running(d['asOf'])))
           .replace('__ASOF__', long(d['asOf'])).replace('__VERIFY__', extra)
           .replace('__Y24NOTE__', ' ' + AD_FOOT if any(len(b) > 15 and b[14] and b[15] for b in d['B']) else ''))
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
.ch{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:8px}.ch a{display:inline-flex;min-height:40px;align-items:center;padding:0 14px;border:1px solid var(--line);border-radius:999px;text-decoration:none;font-size:14px}
.muted{color:var(--soft)}.note{font-size:14px;color:var(--soft)}
.v{position:relative;aspect-ratio:16/9;border-radius:16px;overflow:hidden;background:#000}.v iframe{position:absolute;inset:0;width:100%;height:100%;border:0}
.acts{display:flex;flex-wrap:wrap;gap:8px;margin:34px 0 60px}.acts a{display:inline-flex;align-items:center;min-height:46px;padding:0 20px;border-radius:999px;font-weight:600;text-decoration:none;border:1px solid var(--line)}.acts a.p{background:var(--ink);color:var(--bg);border-color:var(--ink)}
.yw{position:relative;display:inline-flex}
.yw .adn{position:absolute;left:0;bottom:calc(100% + 10px);z-index:6;width:max-content;max-width:min(300px,calc(100vw - 48px));margin:0;padding:10px 14px;border-radius:12px;background:var(--ink);color:var(--bg);font-size:13px;font-weight:500;line-height:1.5;text-align:left;white-space:normal;box-shadow:0 12px 30px -12px #0008;opacity:0;visibility:hidden;transform:translateY(4px);transition:opacity .15s,transform .15s,visibility .15s;pointer-events:none}
.yw .adn::after{content:\"\";position:absolute;left:22px;top:100%;border:6px solid transparent;border-top-color:var(--ink)}
.yw:hover .adn,.yw:focus-within .adn{opacity:1;visibility:visible;transform:none}
/* 마우스가 없는 터치 화면에서는 말풍선 대신 버튼 아래에 적어 둬요 */
@media (hover:none){.yw{display:block}.yw .adn{position:static;width:auto;max-width:none;margin:8px 0 0;padding:0;background:none;color:var(--soft);box-shadow:none;opacity:1;visibility:visible;transform:none}.yw .adn::after{display:none}.acts .yw{display:contents}.acts .yw .adn{order:9;flex-basis:100%;margin:2px 0 0}}
footer{padding:28px 0 40px;border-top:1px solid var(--line);font-size:14px;color:var(--soft)}footer a{margin-right:14px}
@media(max-width:560px){.hero{grid-template-columns:104px minmax(0,1fr);gap:18px;margin-top:28px}}"""


def book_page(b, d, c, season_of, done):
    no = b[0]; title = b[2]; short = re.sub(r'^.+? 읽기 · ', '', title); topic = short != title
    R = d['R'].get(str(no)) or []; story = c['STORY'].get(str(no)); video = c['VIDEO'].get(str(no)); T = c['TOPIC'].get(str(no))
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
    if story: secs.append(f'<section><h2>함께 나눈 이야기</h2><p>{esc(story)}</p><p><a href="/#talk-{no}">이날의 이야기 전체 보기</a></p></section>')
    if video:
        v = video[0][1]
        secs.append(f'<section><h2>독서모임 팟캐스트</h2><div class="v"><iframe src="https://www.youtube.com/embed/{v}?rel=0" title="고궁독서 독서모임 팟캐스트 {esc(short)}" loading="lazy" '
                    f'allow="accelerometer; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe></div>'
                    + '<p class="note">' + ' · '.join(f'<a href="https://www.youtube.com/watch?v={x[1]}" target="_blank" rel="noopener">{esc(x[0])} 유튜브에서 보기</a>' for x in video)
                    + ' · <a href="https://www.youtube.com/@kogung.reading?sub_confirmation=1" target="_blank" rel="noopener">채널 구독하기</a></p>'
                    + '</section>')
    if T:
        body = ''
        if T.get('books'): body += f'<p>{esc(T["q"])}</p><ul class="ch">' + ''.join(f'<li><span class="muted">『{esc(x)}』</span></li>' for x in T['books']) + '</ul>'
        secs.append(f'<section>{"<h2>이날 가져온 책</h2>" if T.get("books") else ""}{body}<p class="note">{esc(T.get("note", ""))}</p></section>')
    if b[8]: secs.append(f'<section><h2>모임 총평</h2><p>“{esc(b[8])}”</p></section>')
    if R: secs.append('<section><h2>멤버 한줄평</h2><ul class="q">' + ''.join(f'<li>“{esc(r)}”</li>' for r in R) + '</ul></section>')
    if not (story or video or b[8] or R or (T and T.get('books'))):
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
<div class="acts"><a class="p" href="/#book-{no}">고궁독서 책장에서 보기</a>{f'<span class="yw"><a href="{esc(yu)}" target="_blank" rel="sponsored noopener" aria-describedby="ad">예스24에서 보기</a><span class="adn" role="tooltip" id="ad">{AD}</span></span>' if ya else f'<a href="{esc(yu)}" target="_blank" rel="noopener">예스24에서 보기</a>' if yu else ''}</div>
</main>
<footer><div class="w"><p>고궁독서 · 2012년부터 같은 책을 읽고 이야기하는 독서모임</p><a href="https://www.youtube.com/@kogung.reading" target="_blank" rel="noopener">YouTube</a><a href="https://www.instagram.com/reading.in.gogung/" target="_blank" rel="noopener">Instagram</a></div></footer>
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
    urls = [f'{SITE}/'] + [f'{SITE}/b/{b[0]}/' for b in titled]
    open(P('sitemap.xml'), 'w').write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                       + ''.join(f'<url><loc>{u}</loc><lastmod>{d["asOf"]}</lastmod></url>\n' for u in urls) + '</urlset>\n')
    open(P('robots.txt'), 'w').write(f'User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n')
    print(f'index: {read} read, season {season}; book pages {len(titled)}; previews drawn {made}')


if __name__ == '__main__':
    main()
