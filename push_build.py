import json, sys, pathlib, base64, urllib.request, re, subprocess

# Never push from a stale copy: this rewrites the two html files from origin/main first.
# A second agent pushed a stale clone on Dec 28 19:06 and silently reverted two commits; git
# rejects a non-fast-forward, the contents API does not.
def sync_to_head():
    tok = pathlib.Path('/home/sandbox/.vault/github-token-field-log-3d2497/password').read_text().strip()
    url = 'https://x-access-token:%s@github.com/khaledmagico5-stack/field-log-8l7u56.git' % tok
    subprocess.run(['git', '-C', '/workspace/field-log', 'fetch', '-q', url, 'main'], check=True)
    subprocess.run(['git', '-C', '/workspace/field-log', 'reset', '--hard', '-q', 'FETCH_HEAD'], check=True)
    print('synced to', subprocess.run(['git', '-C', '/workspace/field-log', 'log', '--oneline', '-1'],
          capture_output=True, text=True).stdout.strip())

mode = sys.argv[1] if len(sys.argv) > 1 else 'warn'
assert mode in ('warn', 'block'), mode

root_dir = pathlib.Path('/workspace/field-log')
tok = pathlib.Path('/home/sandbox/.vault/github-token-field-log-3d2497/password').read_text().strip()
repo = 'https://api.github.com/repos/khaledmagico5-stack/field-log-8l7u56'

def api(url, data=None, method='GET'):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data else None, method=method,
        headers={'Authorization': 'Bearer ' + tok, 'Accept': 'application/vnd.github+json',
                 'User-Agent': 'instinct', 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read().decode())

def build(mode):
    sync_to_head()
    idx = (root_dir / 'index.html').read_text(encoding='utf-8')
    mgr = (root_dir / 'manager.html').read_text(encoding='utf-8')
    idx = re.sub(r"var LOCMODE = '(warn|block)';", "var LOCMODE = '%s';" % mode, idx)
    mgr = re.sub(r"var LOCMODE = '(warn|block)';", "var LOCMODE = '%s';" % mode, mgr)
    assert "var LOCMODE = '%s';" % mode in idx and "var LOCMODE = '%s';" % mode in mgr
    return idx, mgr

def put(path, content, msg):
    try:
        sha = api(repo + '/contents/' + path + '?ref=main')['sha']
    except Exception:
        sha = None
    body = {'message': msg, 'content': base64.b64encode(content.encode('utf-8')).decode(), 'branch': 'main'}
    if sha:
        body['sha'] = sha
    res = api(repo + '/contents/' + path, body, 'PUT')
    print('PUT', path, '->', res['commit']['sha'][:10])

if '--dry' in sys.argv:
    idx, mgr = build(mode)
    (pathlib.Path('/tmp') / ('idx-%s.html' % mode)).write_text(idx, encoding='utf-8')
    (pathlib.Path('/tmp') / ('mgr-%s.html' % mode)).write_text(mgr, encoding='utf-8')
    print('dry run written for mode', mode)
    sys.exit(0)

idx, mgr = build(mode)
label = 'منع الحفظ من غير لوكيشن' if mode == 'block' else 'الزيارة بتتحفظ بدون لوكيشن ومتعلمة أحمر عند المدير'
put('index.html', idx, 'لوكيشن الزيارة — %s (نسخة 1861)' % label)
put('manager.html', mgr, 'متابعة الفريق — %s (نسخة 1861)' % label)
print('shipped mode', mode)
