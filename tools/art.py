"""Images the site draws itself: designed spines, theme cards for topic sessions, and link-preview images."""
import os, re, math
from PIL import Image, ImageDraw, ImageFont, ImageFilter

FONT_DIR = os.environ.get('FONT_DIR', '/home/claude/fonts/package/dist/public/static/')
_fc = {}
def font(weight, size):
    k = (weight, size)
    if k not in _fc: _fc[k] = ImageFont.truetype(os.path.join(FONT_DIR, f'Pretendard-{weight}.otf'), size)
    return _fc[k]
B_ = lambda s: font('Bold', s)
M_ = lambda s: font('Medium', s)
SB_ = lambda s: font('SemiBold', s)

hx = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
mix = lambda a, b, t: tuple(round(x * (1 - t) + y * t) for x, y in zip(a, b))


def hsh(s):
    h = 7
    for c in s: h = (h * 31 + ord(c)) & 0xffffffff
    return h


def lum(c):
    f = lambda v: (v / 255) / 12.92 if v / 255 <= .03928 else ((v / 255 + .055) / 1.055) ** 2.4
    return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2])


def contrast(a, b):
    la, lb = sorted([lum(a), lum(b)], reverse=True)
    return (la + .05) / (lb + .05)


def best_fg(bg): return (17, 17, 17) if contrast(bg, (17, 17, 17)) >= contrast(bg, (255, 255, 255)) else (255, 255, 255)


def palette(path):
    im = Image.open(path).convert('RGB').resize((48, 72))
    q = im.quantize(colors=6, method=Image.Quantize.MEDIANCUT); pal = q.getpalette()
    cols = [(n, tuple(pal[i * 3:i * 3 + 3])) for n, i in sorted(q.getcolors(), reverse=True)]
    tot = sum(n for n, _ in cols); dom = cols[0][1]
    cand = [c for n, c in cols[1:] if n / tot >= .06] or [c for n, c in cols[1:]] or [dom]
    sec = max(cand, key=lambda c: sum((x - y) ** 2 for x, y in zip(c, dom)))
    return dom, sec


# --- vertical text, one character per line, Latin runs rotated
ASCII = re.compile(r"[A-Za-z0-9][A-Za-z0-9 .\-'&:]*")
def tokens(t):
    out = []; i = 0
    while i < len(t):
        m = ASCII.match(t, i)
        if m and (len(m.group().strip()) > 2 or not m.group().strip().isdigit()):
            out.append(('run', m.group().strip())); i = m.end()
        elif m:
            out.append(('ch', m.group().strip())); i = m.end()
        else:
            out.append(('ch', t[i])); i += 1
    return out


def stack_len(t, size, f):
    L = 0
    for k, v in tokens(t):
        if k == 'run': L += f(size).getlength(v) + size * .15
        elif v == ' ': L += size * .42
        elif v in ',.·': L += size * .55
        else: L += size * 1.04
    return L


def draw_stack(img, t, size, f_, x_center, y, color, maxy):
    dr = ImageDraw.Draw(img); f = f_(size)
    for k, v in tokens(t):
        if k == 'run':
            w = int(f.getlength(v)) + 2
            tmp = Image.new('RGBA', (w, int(size * 1.3)), (0, 0, 0, 0))
            ImageDraw.Draw(tmp).text((0, 0), v, font=f, fill=color + (255,))
            tmp = tmp.rotate(-90, expand=True)
            if y + tmp.height > maxy: return y
            img.paste(tmp, (int(x_center - tmp.width / 2), int(y)), tmp); y += tmp.height + size * .15
        elif v == ' ': y += size * .42
        else:
            adv = size * .55 if v in ',.·' else size * 1.04
            if y + adv > maxy: return y
            bb = f.getbbox(v); cw = bb[2] - bb[0]
            dr.text((x_center - cw / 2 - bb[0], y + (size * .04)), v, font=f, fill=color); y += adv
    return y


def edges(dr, W, H, dom):
    dr.line([(0, 0), (0, H)], fill=mix(dom, (0, 0, 0), .18), width=2)
    dr.line([(W - 1, 0), (W - 1, H)], fill=mix(dom, (0, 0, 0), .18), width=2)
    dr.line([(3, 0), (3, H)], fill=mix(dom, (255, 255, 255), .12), width=1)


def design_spine(b, cover_path, out_path, K=None):
    """Spine in the cover's colours: emblem cropped from the cover, title and author stacked vertically."""
    H = 800
    title = re.sub(r'\s*,\s*', ' ', re.sub(r'\s*\(.*?\)', '', b[2])).strip(); author = (b[3] or '').split(', ')[0]; pub = b[11] or ''
    W = round(H * (0.078 + (hsh(title) % 42) / 1000))
    if K: dom, sec, fg = hx(K[0]), hx(K[1]), hx(K[2])
    else: dom, sec = palette(cover_path); fg = best_fg(dom)
    img = Image.new('RGB', (W, H), dom); dr = ImageDraw.Draw(img)
    dr.rectangle([0, 0, W, int(H * .04)], fill=sec)
    y = H * .075
    cv = Image.open(cover_path).convert('RGB'); s = int(min(cv.size) * .55)
    cx, cy = cv.width // 2, int(cv.height * .42); e = int(W * .74)
    img.paste(cv.crop((cx - s // 2, cy - s // 2, cx + s // 2, cy + s // 2)).resize((e, e)), ((W - e) // 2, int(y))); y += e + H * .03
    band = int(H * .885); dr.rectangle([0, band, W, H], fill=sec)
    avail = band - H * .02 - y; ts = int(W * .5); as_ = int(W * .33); gap = H * .025
    while ts > W * .34 and stack_len(title, ts, B_) + (gap + stack_len(author, as_, M_) if author else 0) > avail:
        ts -= 1; as_ = max(int(W * .26), int(ts * .66))
    y = draw_stack(img, title, ts, B_, W / 2, y, fg, band - H * .02)
    if author and y + gap + stack_len(author, as_, M_) <= band - H * .02:
        draw_stack(img, author, as_, M_, W / 2, y + gap, mix(fg, dom, .3), band - H * .02)
    if pub and len(pub) <= 4:
        ps = int(W * .27)
        if stack_len(pub, ps, SB_) <= H - band - H * .02:
            draw_stack(img, pub, ps, SB_, W / 2, band + (H - band - stack_len(pub, ps, SB_)) / 2, best_fg(sec), H)
    edges(dr, W, H, dom)
    img.save(out_path, 'JPEG', quality=86, progressive=True)
    return round(W / H, 4)


# --- theme cards: topic sessions with no record of the books brought
THEME_COLORS = [('#24406b', '#f4efe6', '#e9b949'), ('#d9475a', '#fff6f0', '#ffd3c9'), ('#5b3f8c', '#f6f0ff', '#d9c8f5'),
                ('#2f8fb3', '#ffffff', '#ffd24a'), ('#2f5d50', '#f3efe2', '#c9dcc8'), ('#efb02d', '#1b1b1b', '#e0553a')]


def motif(dr, kind, box, fg, ac, bg, s):
    x0, y0, x1, y1 = box; w = x1 - x0; h = y1 - y0; cx = (x0 + x1) / 2; cy = (y0 + y1) / 2
    if kind == 'lines':
        for i in range(5):
            y = y0 + h * (.18 + i * .17); L = w * (.92 if i < 4 else .5)
            dr.line([(x0, y), (x0 + L, y)], fill=mix(bg, fg, .55), width=max(2, int(s * .012)))
        y = y0 + h * (.18 + 4 * .17); dr.rectangle([x0 + w * .53, y - h * .13, x0 + w * .53 + s * .03, y + h * .02], fill=ac)
    elif kind == 'heart':
        r = min(w, h) * .26
        dr.ellipse([cx - 2 * r * .92, cy - r * 1.2, cx, cy - r * 1.2 + 2 * r * .92], fill=ac)
        dr.ellipse([cx, cy - r * 1.2, cx + 2 * r * .92, cy - r * 1.2 + 2 * r * .92], fill=ac)
        dr.polygon([(cx - 2 * r * .9, cy - r * .35), (cx + 2 * r * .9, cy - r * .35), (cx, cy + r * 1.55)], fill=ac)
    elif kind == 'rings':
        r = min(w, h) * .24; lw = max(3, int(s * .02))
        for dx, dy, c in ((-.55, .32, fg), (.55, .32, ac), (0, -.5, mix(fg, ac, .5))):
            dr.ellipse([cx + dx * r - r, cy + dy * r - r, cx + dx * r + r, cy + dy * r + r], outline=c, width=lw)
    elif kind == 'summer':
        r = min(w, h) * .22; dr.ellipse([cx + w * .12 - r, y0 + h * .12, cx + w * .12 + r, y0 + h * .12 + 2 * r], fill=ac)
        for k in range(3):
            yb = y0 + h * (.62 + k * .13)
            pts = [(x0 + t / 60 * w, yb + math.sin(t / 60 * math.pi * 4 + k) * h * .035) for t in range(61)]
            dr.line(pts, fill=mix(bg, fg, .35 + k * .2), width=max(3, int(s * .018)), joint='curve')
    elif kind == 'quote':
        dr.text((x0 - w * .02, y0 - h * .38), '“', font=B_(int(h * .95)), fill=ac)
        for i, L in enumerate((.62, .44, .56)):
            y = y0 + h * (.62 + i * .13); dr.line([(x0 + w * .05, y), (x0 + w * (.05 + L), y)], fill=mix(bg, fg, .5), width=max(2, int(s * .012)))
    else:  # dots
        cols = [hx(c) for c in ('#e0553a', '#3366b8', '#1f8a7a', '#1b1b1b', '#ffffff', '#8a4f7d')]; r = min(w, h) * .085
        for i in range(3):
            for j in range(3):
                c = cols[(i * 3 + j) % len(cols)]; X = x0 + w * (.18 + j * .32); Y = y0 + h * (.2 + i * .3)
                if (i + j) % 2: dr.rounded_rectangle([X - r, Y - r, X + r, Y + r], radius=r * .25, fill=c)
                else: dr.ellipse([X - r, Y - r, X + r, Y + r], fill=c)


def split_lines(name):
    words = name.split(' ')
    if len(name) <= 5 or len(words) == 1 and len(name) <= 6: return [name]
    if len(words) > 1:
        best = min(range(1, len(words)), key=lambda i: abs(len(' '.join(words[:i])) - len(' '.join(words[i:]))))
        return [' '.join(words[:best]), ' '.join(words[best:])]
    return [name[:len(name) // 2], name[len(name) // 2:]]


def theme_card(no, name, date, cover_out, spine_out, lines=None, sub='', colors=None, kind=None):
    bg, fg, ac = (hx(c) for c in (colors or THEME_COLORS[no % len(THEME_COLORS)]))
    kind = kind or ['lines', 'heart', 'rings', 'summer', 'quote', 'dots'][no % 6]; lines = lines or split_lines(name)
    S = 3; W, H = 240 * S, 350 * S
    im = Image.new('RGB', (W, H), bg); dr = ImageDraw.Draw(im); m = int(W * .1)
    dr.text((m, int(H * .065)), '고궁독서 주제 읽기', font=SB_(int(W * .052)), fill=mix(bg, fg, .75))
    dr.line([(m, int(H * .125)), (W - m, int(H * .125))], fill=mix(bg, fg, .4), width=S)
    motif(dr, kind, (m, int(H * .17), W - m, int(H * .47)), fg, ac, bg, W)
    ts = int(W * .135)
    while max(B_(ts).getlength(l) for l in lines) > W - 2 * m: ts -= 2
    y = int(H * .55)
    for l in lines: dr.text((m, y), l, font=B_(ts), fill=fg); y += int(ts * 1.22)
    if sub: dr.text((m, y + int(H * .012)), sub, font=M_(int(W * .047)), fill=mix(bg, fg, .75))
    f = SB_(int(W * .046))
    dr.text((m, int(H * .905)), date.replace('-', '.'), font=f, fill=mix(bg, fg, .7))
    dr.text((W - m - f.getlength('고궁독서'), int(H * .905)), '고궁독서', font=f, fill=mix(bg, fg, .7))
    im.resize((240, 350), Image.LANCZOS).save(cover_out, 'JPEG', quality=86, progressive=True)
    # spine
    H = 800; W = round(H * (.07 + len(name) * .002))
    im = Image.new('RGB', (W, H), bg); dr = ImageDraw.Draw(im)
    dr.rectangle([0, 0, W, int(H * .04)], fill=ac)
    r = W * .26; cy = H * .09; dr.ellipse([W / 2 - r, cy - r, W / 2 + r, cy + r], fill=ac)
    band = int(H * .885); dr.rectangle([0, band, W, H], fill=mix(bg, (0, 0, 0), .22))
    ts = int(W * .5); y0 = H * .15
    while stack_len(name, ts, B_) > band - H * .03 - y0 and ts > W * .3: ts -= 1
    draw_stack(im, name, ts, B_, W / 2, y0, fg, band - H * .02)
    ps = int(W * .27); draw_stack(im, '주제', ps, SB_, W / 2, band + (H - band - stack_len('주제', ps, SB_)) / 2, mix(bg, fg, .8), H)
    edges(dr, W, H, bg)
    im.save(spine_out, 'JPEG', quality=86, progressive=True)
    return round(W / H, 4)


# --- link preview (1200x630) for one book
def wrap(text, f, maxw, maxlines):
    words = text.split(' '); lines = []; cur = ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if f.getlength(t) <= maxw: cur = t; continue
        if cur: lines.append(cur)
        cur = w
        while f.getlength(cur) > maxw:  # very long word: break by characters
            k = len(cur)
            while k > 1 and f.getlength(cur[:k]) > maxw: k -= 1
            lines.append(cur[:k]); cur = cur[k:]
    if cur: lines.append(cur)
    return lines if len(lines) <= maxlines else None


def og_image(b, cover_path, out_path, genre_color=('#9a9aa1', '#fff')):
    W, H = 1200, 630; bg = (245, 245, 243); ink = (17, 17, 17); soft = (107, 107, 112); acc = (242, 81, 27)
    im = Image.new('RGB', (W, H), bg); dr = ImageDraw.Draw(im)
    ch = 440; x0 = 96; y0 = (H - ch) // 2
    if cover_path and os.path.exists(cover_path):
        cv = Image.open(cover_path).convert('RGB'); cw = round(cv.width * ch / cv.height)
        if cw > 360: cw = 360; ch2 = round(cv.height * cw / cv.width); y0 = (H - ch2) // 2; ch = ch2
        cv = cv.resize((cw, ch), Image.LANCZOS)
    else:
        cw = round(ch * 2 / 3); cv = Image.new('RGB', (cw, ch), hx(genre_color[0]))
    sh = Image.new('L', (W, H), 0); ImageDraw.Draw(sh).rounded_rectangle([x0 + 6, y0 + 18, x0 + cw + 6, y0 + ch + 18], 10, fill=90)
    im.paste((0, 0, 0), (0, 0), sh.filter(ImageFilter.GaussianBlur(18)))
    im.paste(cv, (x0, y0))
    tx = x0 + cw + 72; tw = W - tx - 80
    title = re.sub(r'^.+? 읽기 · ', '', b[2]); kind = re.match(r'^(.+? 읽기) · ', b[2])
    kick = ' · '.join(x for x in [f'{b[5]}번째 바퀴', b[1].replace('-', '.') if b[1] else '읽을 예정', kind.group(1) if kind else ''] if x)
    for size in (76, 68, 60, 52, 46):
        lines = wrap(f'『{title}』' if not kind else title, B_(size), tw, 3)
        if lines: break
    lines = lines or [title[:18] + '…']
    th = len(lines) * size * 1.22; ah = 52 if b[3] else 0
    y = (H - (40 + 22 + th + ah)) / 2 - 10
    dr.text((tx, y), kick, font=SB_(30), fill=soft); y += 40 + 22
    for l in lines: dr.text((tx, y), l, font=B_(size), fill=ink); y += size * 1.22
    if b[3]:
        a = b[3] if M_(34).getlength(b[3]) <= tw else b[3].split(', ')[0] + ' 외'
        dr.text((tx, y + 8), a, font=M_(34), fill=soft)
    bx, by = tx, H - 92
    dr.ellipse([bx, by + 9, bx + 16, by + 25], fill=acc)
    dr.text((bx + 28, by), '고궁독서', font=B_(32), fill=ink)
    dr.text((W - 80 - SB_(26).getlength('kogung.com'), by + 6), 'kogung.com', font=SB_(26), fill=soft)
    im.save(out_path, 'JPEG', quality=82, progressive=True)
