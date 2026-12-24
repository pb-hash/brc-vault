"""Page checks for 1.3.0: Only test it, suggested passwords, names, reminders, dark theme.
   python3 test/more_test.py build/more-test   (after node build.mjs)"""
import json, pathlib, re, sys
from playwright.sync_api import sync_playwright, expect
ROOT = pathlib.Path(__file__).resolve().parent.parent; PAGE = (ROOT / 'dist' / 'brc-vault.html').as_uri(); OUT = pathlib.Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
n = 0
def ok(t):
    global n; n += 1; print('ok -', t)
with sync_playwright() as pw:
    b = pw.chromium.launch(); c = b.new_context(accept_downloads=True, viewport=dict(width=1100, height=1200), locale='en-US'); p = c.new_page(); errors = []; p.on('pageerror', lambda e: errors.append(str(e)))
    p.goto(PAGE); wj = p.evaluate("""() => null"""); words = set((ROOT / 'node_modules/@scure/bip39/wordlists/english.js').read_text().split('`')[1].split())
    # a new wallet with a suggested password
    p.click('#tab-new'); p.click('#n-suggest'); pw1 = p.input_value('#n-password'); assert pw1 == p.input_value('#n-confirm') and len(pw1.split('-')) == 6 and all(w in words for w in pw1.split('-')), pw1
    assert p.get_attribute('#n-password', 'type') == 'text'; expect(p.locator('#n-suggest-note')).to_contain_text('Write it down')
    p.click('#n-suggest'); PW = p.input_value('#n-password'); assert PW != pw1; ok('a suggested password: six words, in both boxes, shown so it can be written down')
    p.check('#n-understand'); p.click('#n-make'); expect(p.locator('#n-done')).to_be_visible(timeout=60000); assert p.get_attribute('#n-password', 'type') == 'password'; expect(p.locator('#n-suggest-note')).to_be_hidden(); ok('it is masked again the moment the wallet is locked')
    addr = p.inner_text('#n-done-address').replace(' ', '').replace('\n', '')
    with p.expect_download() as d: p.click('#n-download')
    f = OUT / 'backup.json'; d.value.save_as(f); bk = json.loads(f.read_text()); assert bk['address'] == addr
    # Only test it
    p.click('#tab-restore'); p.set_input_files('#r-file', str(f)); p.fill('#r-password', 'wrong password here'); p.click('#r-test'); expect(p.locator('#r-unlock-msg')).to_be_visible(timeout=60000); expect(p.locator('#r-tested')).to_be_hidden()
    p.fill('#r-password', PW); p.click('#r-test'); expect(p.locator('#r-tested')).to_be_visible(timeout=60000); expect(p.locator('#r-done')).to_be_hidden(); assert p.input_value('#r-password') == ''; expect(p.locator('#r-download')).to_be_hidden()
    p.screenshot(path=str(OUT / 'tested.png'), full_page=True); ok('Only test it proves the backup opens, and never reaches the key or the wallet file')
    with p.expect_download() as d: p.click('#r-remind')
    ics = open(d.value.path(), newline='').read(); assert d.value.suggested_filename == 'test-my-backup.ics' and ics.startswith('BEGIN:VCALENDAR\r\n') and ics.endswith('END:VCALENDAR\r\n') and addr[:8] not in ics and re.search(r'DTSTART;VALUE=DATE:\d{8}\r', ics) and all(len(l.encode()) <= 75 for l in ics.split('\r\n')), ics
    ok('the reminder is a calendar file that names no address')
    p.click('#r-test-another'); expect(p.locator('#r-tested')).to_be_hidden(); expect(p.locator('#r-loaded')).to_be_hidden()
    p.set_input_files('#r-file', str(f)); p.fill('#r-password', PW); p.click('#r-unlock'); expect(p.locator('#r-done')).to_be_visible(timeout=60000); p.check('#r-ok-address'); p.check('#r-ok-replace')
    with p.expect_download() as d: p.click('#r-download')
    w = OUT / 'wallet.json'; d.value.save_as(w); ok('another backup can be tested, and a full restore still works after a test')
    # a tampered backup must not pass the test
    bad = dict(bk); bad['address'] = 'ab' * 32; g = OUT / 'bad.json'; g.write_text(json.dumps(bad)); p.goto(PAGE); p.click('#tab-restore'); p.set_input_files('#r-file', str(g)); p.fill('#r-password', PW); p.click('#r-test'); expect(p.locator('#r-unlock-msg')).to_be_visible(timeout=60000); expect(p.locator('#r-tested')).to_be_hidden(); ok('a backup whose address was changed fails the test')
    # a name
    p.goto(PAGE); p.set_input_files('#b-file', str(w)); p.click('#b-suggest'); PW2 = p.input_value('#b-password'); p.check('#b-understand'); p.click('#b-make'); expect(p.locator('#b-done')).to_be_visible(timeout=60000)
    p.fill('#b-name', '  <i>台式 Miner</i>/..  #2 ')
    with p.expect_download() as d: p.click('#b-download')
    assert d.value.suggested_filename == f'brc-vault-backup-{addr[:8]}-i-台式-miner-i-2.json', d.value.suggested_filename; d.value.save_as(OUT / 'named.json'); assert set(json.loads((OUT / 'named.json').read_text())) == set(bk), 'the name must not be in the file'
    p.click('#theme'); p.click('#theme'); assert p.evaluate('document.documentElement.dataset.theme') == 'dark'
    p.click('#b-print'); expect(p.locator('.ps-name')).to_have_text('<i>台式 Miner</i>/.. #2'); p.wait_for_timeout(300); p.screenshot(path=str(OUT / 'paper-dark.png'))
    ink = p.evaluate("getComputedStyle(document.querySelector('.pp-paper h2')).color"); paper = p.evaluate("getComputedStyle(document.querySelector('.pp-paper')).backgroundColor"); assert paper == 'rgb(255, 255, 255)' and sum(map(int, re.findall(r'\d+', ink)[:3])) < 200, (ink, paper)
    p.emulate_media(media='print'); assert p.evaluate("getComputedStyle(document.body).backgroundColor") == 'rgb(255, 255, 255)'; pdf = p.pdf(prefer_css_page_size=True); assert len(re.findall(rb'/Type\s*/Page[^s]', pdf)) == 1, 'one page'; p.emulate_media(media='screen'); p.click('#pp-close')
    ok('a name goes in the file name and on the paper only; the paper stays black on white, on one page, in dark theme')
    for t in ['backup', 'restore', 'new']: p.click(f'#tab-{t}'); p.wait_for_timeout(200); p.screenshot(path=str(OUT / f'dark-{t}.png'), full_page=True)
    p.reload(); assert p.evaluate('document.documentElement.dataset.theme') == 'dark'
    for w_ in [320, 390, 768, 1280]:
        p.set_viewport_size(dict(width=w_, height=800))
        for t in ['backup', 'restore', 'new']:
            p.click(f'#tab-{t}'); o = p.evaluate('document.documentElement.scrollWidth - innerWidth'); assert o <= 0, (w_, t, o)
            cut = p.evaluate("(() => { const c = document.querySelector('.card').getBoundingClientRect(); return [...document.querySelectorAll('.card *')].filter((e) => e.getBoundingClientRect().width && e.getBoundingClientRect().right > c.right + 1).map((e) => e.id || e.className); })()"); assert not cut, (w_, t, cut)
    ok('the theme is remembered, and every tab fits from 320 to 1,280 pixels')
    p.set_viewport_size(dict(width=390, height=844)); p.click('#tab-restore'); p.screenshot(path=str(OUT / 'phone.png')); assert not errors, errors; ok('no page errors'); b.close()
print(n, '1.3.0 page checks passed')
