"""유튜브 채널에 새 팟캐스트가 올라오면 그 모임에 붙여요 — 매일 새벽 업데이트 때 실행.

채널의 공개 RSS(최근 영상 15개)만 읽고, 키는 필요 없어요. 결과는 data/videos_auto.json에 쌓이고,
build_site.py가 data/content.json의 VIDEO(손으로 넣은 것, 챕터 포함)와 합쳐요. 손으로 넣은 영상이 늘 먼저예요.
영상 제목에 책 제목이 들어 있어야 해요. 『』·‘’ 안의 제목을 먼저 보고, 없으면 제목 전체에서 찾아요.
'하이라이트'가 들어간 영상은 하이라이트, 나머지는 전체로 붙여요. 쇼츠는 건너뛰어요.
"""
import json, os, re, sys, time, urllib.request
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
HANDLE = 'kogung.reading'
NS = {'a': 'http://www.w3.org/2005/Atom', 'yt': 'http://www.youtube.com/xml/schemas/2015', 'm': 'http://search.yahoo.com/mrss/'}


def get(url, tries=4):
    """유튜브가 가끔 500·503을 돌려줘서, 잠깐 쉬었다가 몇 번 더 받아 봐요"""
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept-Language': 'ko'})
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=30) as r: return r.read().decode('utf-8', 'replace')
        except Exception as e:
            code = getattr(e, 'code', 0)
            if i == tries - 1 or (code and code < 500 and code != 429): raise
            time.sleep((4, 10, 20)[min(i, 2)])


def channel_id(meta):
    if meta.get('yt_channel'): return meta['yt_channel']
    h = get(f'https://www.youtube.com/@{HANDLE}')
    m = re.search(r'"externalId":"(UC[\w-]{22})"', h) or re.search(r'youtube\.com/channel/(UC[\w-]{22})', h)
    if not m: raise RuntimeError('채널 ID를 찾지 못했어요')
    meta['yt_channel'] = m.group(1)
    return m.group(1)


def feed(cid):
    root = ET.fromstring(get(f'https://www.youtube.com/feeds/videos.xml?channel_id={cid}'))
    out = []
    for e in root.findall('a:entry', NS):
        vid = e.findtext('yt:videoId', '', NS)
        link = (e.find('a:link', NS).get('href') if e.find('a:link', NS) is not None else '')
        out.append({'id': vid, 'title': e.findtext('a:title', '', NS), 'date': e.findtext('a:published', '', NS)[:10],
                    'shorts': '/shorts/' in link})
    return out


def videos_page(cid):
    """RSS가 계속 안 될 때: 채널의 '동영상' 탭에서 영상 번호와 제목을 읽어요 (올린 날은 알 수 없어 오늘로 봐요)"""
    h = get(f'https://www.youtube.com/channel/{cid}/videos')
    un = lambda t: json.loads('"' + t + '"')
    found = {}
    for pat in (r'"videoRenderer":\{"videoId":"([\w-]{11})".{0,3000}?"title":\{"runs":\[\{"text":"((?:[^"\\]|\\.)*)"',
                r'"lockupViewModel":\{.{0,6000}?"title":\{"content":"((?:[^"\\]|\\.)*)".{0,6000}?"contentId":"([\w-]{11})"',
                r'"lockupViewModel":\{.{0,6000}?"contentId":"([\w-]{11})".{0,6000}?"title":\{"content":"((?:[^"\\]|\\.)*)"'):
        for m in re.finditer(pat, h, re.S):
            a, b = m.group(1), m.group(2)
            vid, title = (a, b) if re.fullmatch(r'[\w-]{11}', a) and not re.fullmatch(r'[\w-]{11}', b) else (b, a)
            try: found.setdefault(vid, un(title))
            except Exception: pass
    today = time.strftime('%Y-%m-%d')
    return [{'id': k, 'title': v, 'date': today, 'shorts': False} for k, v in found.items()]


norm = lambda s: re.sub(r'[\s\W_]+', '', s or '').lower()


def match(title, books, day='9999'):
    """영상 제목 → 모임 번호. 『』 안 제목이 맞으면 그것, 아니면 제목에 들어 있는 가장 긴 책 제목 (같으면 최근 모임)."""
    quoted = [norm(x) for x in re.findall(r'[『「‘\'"“《〈]([^』」’\'"”》〉]{2,40})[』」’\'"”》〉]', title)]
    nt = norm(title)
    best = None
    for b in books:
        if not b[1] or b[1] > day: continue  # 영상이 올라오기 전에 끝난 모임만
        t = norm(re.sub(r'^(주제|작가|시리즈) 읽기 · ', '', b[2]))
        if len(t) < 2: continue
        hit = 2 if t in quoted else 1 if len(t) > 2 and t in nt else 0  # 두 글자 제목(악의·가을·일기…)은 『』 안에 있을 때만
        if hit and (not best or (hit, len(t), b[0]) > best[0]): best = ((hit, len(t), b[0]), b[0])
    return best[1] if best else None


def kind(title):
    return '하이라이트' if re.search(r'하이라이트|highlight', title, re.I) else '전체'


def main():
    meta_p, auto_p = P('data', 'meta.json'), P('data', 'videos_auto.json')
    meta = json.load(open(meta_p)) if os.path.exists(meta_p) else {}
    auto = json.load(open(auto_p)) if os.path.exists(auto_p) else {}
    manual = json.load(open(P('data', 'content.json'))).get('VIDEO', {})
    known = {x[1] for v in manual.values() for x in v} | {x[1] for v in auto.values() for x in v}
    books = [b for b in json.load(open(P('data', 'site.json')))['B'] if b[2]]
    cid0 = meta.get('yt_channel')
    try:
        cid = channel_id(meta)
    except Exception as e:
        print('유튜브 채널을 읽지 못해 이번에는 건너뛰어요:', e); return
    try:
        vids = feed(cid)
    except Exception as e:
        print('유튜브 새 영상 목록(RSS)을 읽지 못해 채널 화면에서 읽어요:', e)
        try:
            vids = videos_page(cid)
            if not vids: raise RuntimeError('채널 화면에서 영상을 찾지 못했어요')
        except Exception as e2:
            print('유튜브를 읽지 못해 이번에는 건너뛰어요:', e2); return
    if meta.get('yt_channel') != cid0:
        json.dump(meta, open(meta_p, 'w'), ensure_ascii=False, indent=0)
    added = []
    for v in sorted(vids, key=lambda v: v['date']):
        if v['shorts'] or not v['id'] or v['id'] in known: continue
        no = match(v['title'], books, v['date'] or '9999')
        if not no: print('어느 모임인지 못 찾은 영상:', v['id'], v['title']); continue
        lst = auto.setdefault(str(no), [])
        lst.append([kind(v['title']), v['id']])
        lst.sort(key=lambda x: x[0] != '하이라이트')  # 하이라이트를 먼저
        known.add(v['id']); added.append(f"{no}번 모임 {kind(v['title'])}: {v['title']}")
    print(f'유튜브 영상 {len(vids)}개 확인, 새로 붙인 영상 {len(added)}개')
    for a in added: print(' -', a)
    if added:
        json.dump(auto, open(auto_p, 'w'), ensure_ascii=False, indent=1, sort_keys=True)


if __name__ == '__main__':
    main()
