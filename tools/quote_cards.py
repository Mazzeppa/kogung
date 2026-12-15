"""인스타그램용 문장 카드 (1080×1350) — 홈페이지 '간직하고 싶은 문장'(content.json LINES)에서 만든다.

python3 tools/quote_cards.py --style paper|cover [--only 37:0,24:1] [--out _cards]
글꼴은 IBM Plex Sans KR(문장·제목)과 Pretendard(나머지). FONTS 경로에 설치돼 있어야 한다 (npm i pretendard @fontsource/ibm-plex-sans-kr).
"""
import argparse, asyncio, base64, colorsys, html, json, os, sys
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.environ.get('CARD_FONTS', '/tmp/fonts/node_modules')
HANDLE = '@reading.in.gogung'


def esc(s): return html.escape(s or '', quote=True)


def data_uri(path):
    return 'data:image/jpeg;base64,' + base64.b64encode(open(path, 'rb').read()).decode()


def cover_color(path):
    """표지에서 가장 넓게 쓰인 진한 색 하나 (흰 여백·검정 글자는 빼고)"""
    im = Image.open(path).convert('RGB').resize((60, 90))
    q = im.quantize(colors=8, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()
    best = None
    for n, i in sorted(q.getcolors(), reverse=True):
        r, g, b = pal[i * 3:i * 3 + 3]
        h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
        if l > .9 or l < .08: continue
        score = n * (0.4 + s)
        if not best or score > best[0]: best = (score, h, s)
    if not best: return (0.07, 0.10)
    return best[1], best[2]


def tone(h, s, l, sat=None):
    r, g, b = colorsys.hls_to_rgb(h, l, min(s if sat is None else sat, .55))
    return '#%02x%02x%02x' % (round(r * 255), round(g * 255), round(b * 255))


def fit(t):
    """문장 길이에 따라 글자 크기"""
    n = len(t)
    return 76 if n <= 22 else 64 if n <= 45 else 56 if n <= 75 else 50 if n <= 110 else 44 if n <= 150 else 38


def breaks(t):
    """시는 ' / '에서, 짧은 문장은 문장·쉼표 끝에서 줄을 바꿔요. 줄마다 길이를 고르게."""
    import re
    if ' / ' in t: parts = t.split(' / ')
    elif len(t) <= 70:
        parts = re.split(r'(?<=[.?!])\s+', t)
        if len(parts) == 1: parts = re.split(r'(?<=,)\s+', t)
    else: parts = [t]
    return ''.join(f'<span><i>{esc(x)}</i></span>' for x in parts)


CSS = f"""
@import url('file://{FONTS}/@fontsource/ibm-plex-sans-kr/500.css');
@import url('file://{FONTS}/@fontsource/ibm-plex-sans-kr/600.css');
@font-face{{font-family:Pretendard;font-weight:400;src:url('file://{FONTS}/pretendard/dist/public/static/Pretendard-Regular.otf')}}
@font-face{{font-family:Pretendard;font-weight:600;src:url('file://{FONTS}/pretendard/dist/public/static/Pretendard-SemiBold.otf')}}
@font-face{{font-family:Pretendard;font-weight:800;src:url('file://{FONTS}/pretendard/dist/public/static/Pretendard-ExtraBold.otf')}}
*{{box-sizing:border-box;margin:0}}
html,body{{width:1080px;height:1350px}}
body{{display:flex;flex-direction:column;padding:96px 96px 84px;font-family:Pretendard,sans-serif;background:var(--bg);color:var(--ink);word-break:keep-all;-webkit-font-smoothing:antialiased}}
.brand{{display:flex;align-items:center;gap:14px;font-size:30px;font-weight:800;letter-spacing:-.04em}}
.brand i{{width:16px;height:16px;border-radius:50%;background:var(--acc)}}
.q{{flex:1;display:flex;flex-direction:column;justify-content:center}}
.q .m{{font-family:'IBM Plex Sans KR';font-weight:600;font-size:150px;line-height:.6;height:70px;color:var(--acc)}}
.q p{{font-family:'IBM Plex Sans KR';font-weight:500;letter-spacing:-.025em;line-height:1.62;text-wrap:pretty}}
.q p span{{display:block;text-wrap:balance}}.q p i{{font-style:normal}}
.src{{display:flex;align-items:flex-end;gap:30px}}
.src img{{width:150px;border-radius:4px;box-shadow:0 18px 36px -18px #0009}}
.src div{{flex:1;min-width:0}}
.src b{{display:block;font-family:'IBM Plex Sans KR';font-weight:600;font-size:34px;letter-spacing:-.03em;line-height:1.3}}
.src span{{display:block;margin-top:8px;font-size:26px;color:var(--soft)}}
.src small{{align-self:flex-end;font-size:24px;font-weight:600;color:var(--soft);white-space:nowrap}}
"""


EXTRA = """
.top{display:flex;align-items:center;justify-content:space-between}.top small{font-size:24px;font-weight:600;color:var(--soft)}
/* hero: 표지를 크게, 흐린 표지를 배경으로 */
body.hero{position:relative;overflow:hidden;align-items:center;text-align:center;padding:84px 96px 80px}
.hero .bgi{position:absolute;inset:-120px;width:calc(100% + 240px);height:calc(100% + 240px);object-fit:cover;filter:blur(70px) saturate(1.2) brightness(.42);z-index:-1}
.hero .top{width:100%}
.hero .big{width:300px;margin:56px 0 0;border-radius:6px;box-shadow:0 40px 80px -30px #000c}
.hero .q{width:100%;justify-content:center}.hero .q p span{text-wrap:balance}
.hero .src2 b{font-family:'IBM Plex Sans KR';font-weight:600;font-size:32px}.hero .src2 span{margin-left:12px;font-size:26px;color:var(--soft)}
.hero .src2 small{display:block;margin-top:14px;font-size:22px;font-weight:600;color:var(--soft)}
/* underline: 책에 형광펜으로 그은 것처럼 */
.ul .q p i{background:linear-gradient(transparent 60%,var(--hl) 60%,var(--hl) 92%,transparent 92%);-webkit-box-decoration-break:clone;box-decoration-break:clone;padding:0 6px;margin:0 -6px}
.ul .pgn{font-weight:800;font-size:30px;letter-spacing:-.02em;color:var(--acc);margin-bottom:34px}
"""


def page(style, b, t, pg, cov):
    title = b[2] if ' 읽기 · ' in b[2] else f'『{b[2]}』'
    meta = ' · '.join(x for x in (b[3], pg) if x)
    when = f'{b[5]}번째 바퀴 · {int(b[1][:4])}년 {int(b[1][5:7])}월' if b[1] else f'{b[5]}번째 바퀴'
    cls = ''
    if style == 'paper':
        var = '--bg:#f6f3ec;--ink:#1a1a1a;--soft:#77736b;--acc:#f2511b'
    elif style == 'underline':
        var = '--bg:#fbf9f4;--ink:#1d1b18;--soft:#7d786f;--acc:#f2511b;--hl:#ffc9a8'; cls = 'ul'
    elif style == 'hero':
        var = '--bg:#151515;--ink:#fbf8f2;--soft:#d9d3c8;--acc:#ff8a5c'; cls = 'hero'
    else:
        h, s = cover_color(cov) if cov else (0.07, 0.1)
        var = f'--bg:{tone(h, s, .19)};--ink:#f7f4ee;--soft:{tone(h, s, .72, .25)};--acc:{tone(h, s, .66, .7)}'
    src = data_uri(cov) if cov else ''
    img = f'<img src="{src}" alt="">' if cov else ''
    top = f'<div class="top"><div class="brand"><i></i>고궁독서</div><small>{esc(when)}</small></div>'
    if style == 'hero':
        body = (f'<img class="bgi" src="{src}" alt="">{top}<img class="big" src="{src}" alt="">'
                f'<div class="q"><p style="font-size:{min(fit(t), 54)}px">{breaks(t)}</p></div>'
                f'<div class="src2"><b>{esc(title)}</b><span>{esc(meta)}</span><small>{HANDLE}</small></div>')
    elif style == 'underline':
        body = (f'{top}<div class="q">' + (f'<div class="pgn">{esc(pg)}</div>' if pg else '')
                + f'<p style="font-size:{fit(t)}px">{breaks(t)}</p></div>'
                f'<div class="src">{img}<div><b>{esc(title)}</b><span>{esc(b[3])}</span></div><small>{HANDLE}</small></div>')
    else:
        body = (f'{top}<div class="q"><div class="m">“</div><p style="font-size:{fit(t)}px">{breaks(t)}</p></div>'
                f'<div class="src">{img}<div><b>{esc(title)}</b><span>{esc(meta)}</span></div><small>{HANDLE}</small></div>')
    return f"""<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><style>{CSS}{EXTRA}:root{{{var}}}</style></head><body class="{cls}">{body}</body></html>"""


async def render(jobs, out):
    from playwright.async_api import async_playwright
    os.makedirs(out, exist_ok=True)
    async with async_playwright() as p:
        br = await p.chromium.launch()
        pgw = await br.new_page(viewport={'width': 1080, 'height': 1350})
        for name, doc in jobs:
            await pgw.set_content(doc, wait_until='load')
            await pgw.evaluate('document.fonts.ready')
            await pgw.screenshot(path=os.path.join(out, name), type='jpeg', quality=92)
        await br.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--style', default='paper', choices=['paper', 'cover', 'hero', 'underline'])
    ap.add_argument('--only', default='')
    ap.add_argument('--out', default=os.path.join(ROOT, '_cards'))
    a = ap.parse_args()
    c = json.load(open(os.path.join(ROOT, 'data/content.json')))
    d = json.load(open(os.path.join(ROOT, 'data/site.json')))
    by = {b[0]: b for b in d['B']}
    want = [tuple(map(int, x.split(':'))) for x in a.only.split(',') if x]
    jobs = []
    for k, lines in sorted(c['LINES'].items(), key=lambda x: int(x[0])):
        for i, (t, pg) in enumerate(lines):
            if want and (int(k), i) not in want: continue
            cov = os.path.join(ROOT, 'covers', f'{k}.jpg')
            jobs.append((f'{int(k):03d}-{i + 1}-{a.style}.jpg', page(a.style, by[int(k)], t, pg, cov if os.path.exists(cov) else None)))
    asyncio.run(render(jobs, a.out))
    print(len(jobs), 'cards →', a.out)


if __name__ == '__main__':
    main()
