# Updates news.json from Google News RSS (Arabic, Saudi edition). Runs on GitHub Actions.
import json, re, html, urllib.request, urllib.parse, email.utils, datetime as dt
import xml.etree.ElementTree as ET

RIYADH = dt.timezone(dt.timedelta(hours=3))
MONTHS = ['يناير','فبراير','مارس','أبريل','مايو','يونيو','يوليو','أغسطس','سبتمبر','أكتوبر','نوفمبر','ديسمبر']
# (category, query, how many)
FEEDS = [
    ('sa',   'السعودية واس', 4),
    ('def',  'المتحدث الرسمي باسم قوات التحالف', 1),
    ('ai',   'الذكاء الاصطناعي', 4),
    ('tech', 'آيفون OR أندرويد OR تقنية جديدة', 3),
    ('ent',  'دوري روشن OR موسم الرياض', 2),
]
MAX_AGE_H = 48

def ar_date(d):
    return f'{d.day} {MONTHS[d.month-1]} {d.year}'

def fetch(q):
    url = 'https://news.google.com/rss/search?' + urllib.parse.urlencode({'q': q + ' when:2d', 'hl': 'ar', 'gl': 'SA', 'ceid': 'SA:ar'})
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (news-bot)'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return ET.fromstring(r.read())

def clean(s):
    s = html.unescape(re.sub(r'<[^>]+>', ' ', s or ''))
    return re.sub(r'\s+', ' ', s).strip()

now = dt.datetime.now(RIYADH)
seen, items = set(), []
for cat, q, n in FEEDS:
    try:
        root = fetch(q)
    except Exception as e:
        print('feed failed', q, e); continue
    got = 0
    for it in root.iter('item'):
        if got >= n: break
        title = clean(it.findtext('title'))
        src_el = it.find('source')
        src = clean(src_el.text if src_el is not None else '')
        if src and title.endswith(' - ' + src):
            title = title[: -len(src) - 3].strip()
        link = (it.findtext('link') or '').strip()
        try:
            pub = email.utils.parsedate_to_datetime(it.findtext('pubDate')).astimezone(RIYADH)
        except Exception:
            continue
        title = re.sub(r'^(سياسي|عام|اقتصادي|رياضي|ثقافي|دولي|تقني)\s*/\s*', '', title)
        if '|' in title or not re.search(r'[\u0600-\u06FF]', title): continue
        key = re.sub(r'\W', '', title)[:40]
        if not title or not link.startswith('https://') or key in seen: continue
        if (now - pub).total_seconds() > MAX_AGE_H * 3600: continue
        seen.add(key)
        desc = clean(it.findtext('description'))
        if not desc or title[:20] in desc:
            desc = 'اضغط «اقرأ الخبر» لقراءة التفاصيل كاملة من المصدر.'
        items.append({'k': cat, 't': title[:140], 'd': desc[:220], 'dt': ar_date(pub), 'src': src or 'Google News', 'u': link, '_ts': pub.timestamp()})
        got += 1

if len(items) < 6:
    print('too few items (%d), keeping old news.json' % len(items)); raise SystemExit(0)
items.sort(key=lambda x: -x['_ts'])
for i in items: i.pop('_ts')
data = {'updated': ar_date(now), 'items': items}
with open('news.json', 'w', encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, indent=1)
print('wrote', len(items), 'items')
