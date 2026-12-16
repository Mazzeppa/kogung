"""Pull the archive sheet, turn it into the public, name-free data, add covers and spines for new books, rebuild the site.

Runs every day in GitHub Actions with two secrets:
  APPS_URL   the club's Apps Script address (its raw data has members' full names, so it never goes in the repo)
  YES24_KEY  YES24 Open API key (for spine images and YES24 links; once the key has the 애드온 add-on, the links are add-on links)
Members' names are read from the sheet itself at run time; any public text that contains one stops the update.
"""
import json, os, re, sys, io, time, hashlib, urllib.request, urllib.parse, urllib.error
from datetime import datetime, timedelta
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
P = lambda *a: os.path.join(ROOT, *a)

API, KEY = os.environ.get('APPS_URL', '').strip(), os.environ.get('YES24_KEY', '').strip()
if not API:
    print('APPS_URL이 없어 시트 반영을 건너뜁니다.'); sys.exit(0)
NAMES = []  # filled from the sheet in main()
THEME_FIX = {'(참고: 양수 1박 2일)': '양수 1박 2일 나들이', '(참고: 서도호 전시, 강연)': '서도호 전시·강연 관람', '병렬 독서 3회차': '병렬 독서'}
YES = 'https://apis.yes24.com/v1/goods/'
PLACEHOLDER = '198fae0afee2d702b843f0d3ea8d4c1c'  # YES24 "이미지 준비중"

# --- public clean-up rules (no names here)
DATE_FIX = {203: '2026-11-22', 204: '2026-12-13'}  # 시트에 날짜가 비어 있던 모임: 팟캐스트 녹음 날짜
TITLE_FIX = {'청소부 메뉴얼': '청소부 매뉴얼', '속삭이는자': '속삭이는 자', '우리사이엔 오해가 있다': '우리 사이엔 오해가 있다',
             '물은 답을 알고있다': '물은 답을 알고 있다', '스티브잡스': '스티브 잡스', '산책안에 담은 것들': '산책 안에 담은 것들',
             '털없는 원숭이': '털 없는 원숭이', '작별 인사': '작별인사', '자본론 1(상), 자본론 1(하)': '자본론 1',
             '송곳(총 6권)': '송곳 (전 6권)', '우리가 사랑하는 다큐멘터리 14인(총 2권)': '우리가 사랑하는 다큐멘터리 14인'}
PREFIX = {'주제_': '주제 읽기 · ', '작가_': '작가 읽기 · ', '시리즈_': '시리즈 읽기 · '}
TEXT_FIX = [('못먹습니다', '못 먹습니다'), ('타입슬립', '타임슬립'), ('슌교', '순교'), ('위하여!고', '위하여!'),
            ('장강명칼럼모음집', '장강명 칼럼 모음집'), ('분위기가 이야기들', '분위기와 이야기들')]
SUM_DROP = {'순교자로 책선정'}
EXTRA_R = {204: ['기록되지 않는 삶에도 이야기가 남아 있을까?', '사랑이 슬픔보다 강하다.', '이야기가 더해지니 삶이 되었다.',
                 '이토록 담백한 이야기를 들려주고 싶다.', '이야기를 들어 줄게요.', "나는 오만한 사람이지만, '이야기를 들려주세요'라고 하고 싶었어요."]}


def get(url, yes=False, t=90):
    h = {'User-Agent': 'Mozilla/5.0'}
    if yes: h['X-Api-Key'] = KEY; time.sleep(.2)
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=t) as r: return r.read()
        except Exception as e:
            err = e
            if isinstance(e, urllib.error.HTTPError) and 400 <= e.code < 500 and e.code != 429: break  # 없는 책·키 오류는 다시 물어도 같아요
            time.sleep(2 + 3 * i)
    raise err


def api(**q): return json.loads(get(API + '?' + urllib.parse.urlencode(q)) if q else get(API))


def kdate(v):
    if not v: return ''
    return (datetime.strptime(v[:19], '%Y-%m-%dT%H:%M:%S') + timedelta(hours=9)).strftime('%Y-%m-%d')


def theme(t):
    t = str(t).strip()
    if t in THEME_FIX: return THEME_FIX[t]
    t = re.sub(r'\(총 (\d+)권\)', r' (\1권)', t)
    if ' - ' in t:
        a, b = t.split(' - ', 1)
        if any(n in b for n in NAMES): return a
        t = f'{a} · {b}'
    if any(n in t for n in NAMES):  # '○○샘 결혼식' -> '멤버 결혼식', 이름뿐이면 비움
        names = '|'.join(sorted(map(re.escape, NAMES), key=len, reverse=True))
        t = re.sub(f'({names})(이형|이누나|샘|쌤|형|누나|언니|오빠|씨|님)?', '멤버', t)
        if re.fullmatch(r'(?:멤버|[\s?!.,·&])+', t): return ''
    return t


def member_names(d, x):
    full = {str(c).strip() for k in ('reviews', 'attendance', 'completion') for c in (x.get(k) or [[]])[0][3:]}
    full |= {str(r[5]).strip() for r in d['data'][2:] if len(r) > 5}
    full = {n for n in full if re.fullmatch(r'[가-힣]{2,4}', n)}
    return sorted(full | {n[1:] for n in full if len(n) == 3})


def text(s):
    s = str(s).strip()
    for a, b in TEXT_FIX: s = s.replace(a, b)
    if any(n in s for n in NAMES): raise SystemExit(f'이름이 들어간 글이 있어 반영을 멈춥니다 (모임 총평·한줄평 확인): {s[:20]}…')
    return s


def title(s):
    s = TITLE_FIX.get(str(s).strip(), str(s).strip())
    for p, r in PREFIX.items():
        if s.startswith(p): return r + s[len(p):].replace('_', ' ')
    return s


def season(v):
    m = re.match(r'\s*(\d+)', str(v))
    return (int(m.group(1)) if m else 0), (1 if '번외' in str(v) else 0)


def build(d, x, meta):
    att = {}
    for r in x['attendance'][1:]:
        cells = [str(c).strip() for c in r[3:] if str(c).strip()]
        if len(cells) >= 6: att[r[0]] = sum(c in ('참석', '호스트') for c in cells)
    B = []
    for r, link in zip(d['data'][2:], d['links'][2:]):
        no, dt, ttl, author, genre, _host, rnd, thm, summary, place = (list(r) + [''] * 10)[:10]
        if not isinstance(no, int): continue
        s, extra = season(rnd)
        ttl_c = title(ttl) if str(ttl).strip() else ''
        author = re.sub(r'\s*,\s*', ', ', str(author)).replace('(시인)', '').replace('클레이 키건', '클레어 키건').strip()
        if author == '-': author = ''
        m = meta.get(link) or {}; y = m.get('y24') or {}
        B.append([no, DATE_FIX.get(no, kdate(dt)), ttl_c, author, genre, s, extra, theme(thm),
                  '' if summary in SUM_DROP else text(summary), str(place), link or '', m.get('publisher') or '',
                  (m.get('publishedDate') or '')[:4], att.get(no, 0),
                  y.get('a') or y.get('l') or '', 1 if y.get('a') else 0])  # 예스24 링크, 애드온 링크인지
    R = {}
    for r in x['reviews'][1:]:
        t = [text(c) for c in r[3:] if str(c).strip()]
        if t: R[str(r[0])] = t
    for no, extra in EXTRA_R.items():
        R[str(no)] = R.get(str(no), []) + [e for e in extra if e not in R.get(str(no), [])]
    return B, R


def sheet_lines():
    """시트 '간직하고 싶은 문장' 탭 → {no: [[문장, 쪽]]}.
    Apps Script가 action=lines로 {"lines": [{no, text, page, who}, ...]}를 내보낼 때만 써요.
    스크립트에 아직 없거나, 탭이 없거나 비어 있으면 None을 돌려줘 content.json의 LINES를 그대로 둬요.
    홈페이지에는 그 책에 실린 문장만 싣고(누구의 말이 비었거나 '(책'이 들어 있을 때), 쪽수만 붙여요."""
    try:
        j = api(action='lines')
    except Exception as e:
        print('간직하고 싶은 문장을 읽지 못했어요 (홈페이지는 그대로):', e); return None
    rows = j.get('lines') if isinstance(j, dict) else None
    if not rows: return None
    out = {}
    for r in rows:
        who, t = str(r.get('who') or '').strip(), text(r.get('text') or '')
        if not t or not str(r.get('no') or '').strip().isdigit(): continue
        if who and '(책' not in who: continue
        out.setdefault(str(int(r['no'])), []).append([t, str(r.get('page') or '').strip()])
    return out or None


def sheet_stories(d):
    """시트 [도서]아카이빙의 '나눈 이야기' 칸 → {no: 글}.
    머리글(1~2행)에서 '나눈 이야기' 칸을 찾아요. Apps Script가 그 칸을 보내지 않으면 None을 돌려줘 content.json의 STORY를 그대로 둬요.
    칸이 비어 있는 책(팟캐스트 대본에서 따로 넣은 이야기 등)은 홈페이지 글을 그대로 두고, 지우지도 않아요.
    멤버 이름이 들어간 글은 싣지 않고(그 책은 지금 홈페이지 글을 그대로 둬요) 책 번호만 알려 줘요. 다른 반영은 멈추지 않아요."""
    col = None
    for r in d['data'][:2]:
        cells = [str(c).strip() for c in r]
        if '나눈 이야기' in cells:
            col = cells.index('나눈 이야기'); break
    if col is None:
        print("시트에서 '나눈 이야기' 칸을 찾지 못했어요 (Apps Script가 그 칸까지 보내는지 확인). 나눈 이야기는 그대로 둬요."); return None
    out, skipped = {}, []
    for r in d['data'][2:]:
        if not r or not isinstance(r[0], int) or len(r) <= col: continue
        s = str(r[col]).strip()
        if not s: continue
        for a, b in TEXT_FIX: s = s.replace(a, b)
        if any(n in s for n in NAMES): skipped.append(r[0]); continue
        out[str(r[0])] = s
    if skipped: print('이름이 들어 있어 홈페이지에 싣지 않은 나눈 이야기 (시트 확인):', ', '.join(map(str, skipped)))
    return out


def save_cover(url, no):
    im = Image.open(io.BytesIO(get(url))).convert('RGB')
    im = im.resize((240, round(im.height * 240 / im.width)), Image.LANCZOS)
    im.save(P('covers', f'{no}.jpg'), 'JPEG', quality=80, progressive=True)


def yes24_spine(isbn, no):
    if not (KEY and isbn): return None
    j = json.loads(get(YES + 'itemDetail?searchType=ISBN13&detail=N&query=' + isbn, yes=True))
    it = (j.get('data') or {}).get('items') or []
    if not it or not it[0].get('sideCover'): return None
    rawb = get(it[0]['sideCover'])
    if hashlib.md5(rawb).hexdigest() == PLACEHOLDER: return None
    im = Image.open(io.BytesIO(rawb)).convert('RGB')
    if im.width / im.height > .2: return None  # not a spine
    im = im.resize((round(im.width * 400 / im.height), 400), Image.LANCZOS)
    im.save(P('spines', f'{no}.jpg'), 'JPEG', quality=85, progressive=True)
    return round(im.width / im.height, 4)


def yes24_item(isbn):
    """예스24 상품 번호와 링크. 키에 애드온을 신청해 두면 addOnLink(수익 연결 링크)도 함께 와요."""
    try:
        j = json.loads(get(YES + 'itemDetail?searchType=ISBN13&detail=N&query=' + isbn, yes=True))
    except urllib.error.HTTPError as e:
        if e.code in (400, 404): return {'id': 0, 'l': '', 'a': ''}  # 예스24에 없는 책
        raise
    it = (j.get('data') or {}).get('items') or []
    x = it[0] if it else {}
    return {'id': x.get('itemId') or 0, 'l': x.get('link') or '', 'a': x.get('addOnLink') or ''}


def yes24_links(meta, links):
    """책마다 예스24 링크를 한 번 찾아 두고, 애드온이 켜지면 일반 링크를 애드온 링크로 바꿔요.
    애드온이 꺼져 있는 동안에는 하루 한 권만 물어봐서 켜졌는지 확인해요."""
    if not KEY: return []
    new = [l for l in links if (meta.get(l) or {}).get('isbn') and 'y24' not in meta[l]]
    plain = [l for l in links if ((meta.get(l) or {}).get('y24') or {}).get('id') and not meta[l]['y24'].get('a')]
    done, on = [], None

    def look(l):
        nonlocal on
        y = yes24_item(meta[l]['isbn']); meta[l]['y24'] = y; done.append(l)
        if y['id']: on = bool(y['a'])
    try:
        for l in new: look(l)
        if plain and on is None: look(plain.pop(0))
        if on:
            for l in plain: look(l)
    except Exception as e:
        print('예스24 링크 찾기를 멈춥니다 (다음 실행 때 이어서):', e)
    return done


def main():
    import art, build_site
    site = json.load(open(P('data', 'site.json'))); meta = json.load(open(P('data', 'meta.json')))
    d = api(); x = api(action='extra')
    NAMES[:] = member_names(d, x)
    if len(NAMES) < 10: raise SystemExit('시트에서 멤버 이름을 찾지 못해 멈춥니다.')
    links = sorted({l for l in d['links'][2:] if l})
    for l in links:
        if not meta.get(l):
            try:
                j = api(action='book', url=l)
                meta[l] = {k: j.get(k) for k in ('publisher', 'publishedDate', 'pages', 'author', 'isbn', 'cover')}
            except Exception as e: print('책 정보 실패', l, e)
    meta0 = json.dumps(meta, sort_keys=True)
    y24 = yes24_links(meta, links)
    if y24: print(f'예스24 링크 {len(y24)}권 확인 (애드온 링크 {sum(1 for l in links if ((meta.get(l) or {}).get("y24") or {}).get("a"))}권)')
    B, R = build(d, x, meta)
    blob = json.dumps([B, R], ensure_ascii=False)
    for n in NAMES: assert n not in blob, '이름이 섞여 있어 멈춥니다'
    C, S, K = set(site['C']), site['S'], site.get('K', {})
    new = []
    for b in B:
        no, ttl, link = b[0], b[2], b[10]
        if not ttl: continue
        topic = ' 읽기 · ' in ttl
        if no not in C:
            try:
                cv = ((meta.get(link) or {}).get('cover') or api(action='cover', url=link).get('cover')) if link else None
                if cv:
                    save_cover(cv, no); C.add(no); new.append(f'{no} 표지')
                elif topic and b[1]:
                    name = re.sub(r'^.+? 읽기 · ', '', ttl)
                    S[str(no)] = art.theme_card(no, name, b[1], P('covers', f'{no}.jpg'), P('spines', f'{no}.jpg'), sub=b[7] if b[7] != ttl else '')
                    C.add(no); new.append(f'{no} 주제 표지')
            except Exception as e: print('표지 실패', no, e)
        if str(no) not in S and no in C:
            try:
                r = yes24_spine((meta.get(link) or {}).get('isbn'), no) if link else None
                if r: S[str(no)] = r; new.append(f'{no} 책등')
                else:
                    S[str(no)] = art.design_spine(b, P('covers', f'{no}.jpg'), P('spines', f'{no}.jpg'), K.get(str(no))); new.append(f'{no} 책등(디자인)')
            except Exception as e: print('책등 실패', no, e)
    as_of = d['meta']['generatedAt'][:10]
    out = {'B': B, 'R': R, 'asOf': as_of, 'C': sorted(C), 'S': S, 'K': K}
    changed = json.dumps({k: out[k] for k in ('B', 'R', 'C', 'S')}, sort_keys=True) != json.dumps({k: site[k] for k in ('B', 'R', 'C', 'S')}, sort_keys=True)
    if json.dumps(meta, sort_keys=True) != meta0 or changed:
        json.dump(meta, open(P('data', 'meta.json'), 'w'), ensure_ascii=False, indent=0)
    L = sheet_lines()
    SK = sheet_stories(d) or {}
    content = json.load(open(P('data', 'content.json')))
    lines_changed = L is not None and L != content.get('LINES')
    if lines_changed:
        content['LINES'] = L
        new.append(f'간직하고 싶은 문장 {sum(len(v) for v in L.values())}개')
    story_new = sorted((k for k, v in SK.items() if content['STORY'].get(k) != v), key=int)
    if story_new:
        content['STORY'].update({k: SK[k] for k in story_new})
        new.append(f"나눈 이야기 {len(story_new)}권 ({', '.join(story_new[:10])}{' 외' if len(story_new) > 10 else ''})")
    if lines_changed or story_new:
        json.dump(content, open(P('data', 'content.json'), 'w'), ensure_ascii=False, indent=1)
    if not changed and not lines_changed and not story_new:
        print('시트에 바뀐 기록이 없어요.'); return
    if changed: json.dump(out, open(P('data', 'site.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    build_site.main()
    print('반영:', ', '.join(new) or '기록 수정')


if __name__ == '__main__':
    main()
