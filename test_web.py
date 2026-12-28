# -*- coding: utf-8 -*-
"""한국어문회 6급Ⅱ 한자 · 복습 퀴즈 웹페이지 전수 검증 (Playwright · Chromium).

- 로컬(index.html) 서버를 띄워 실제 UI로 데이터·화면·저장소·225문항 전부를 검증
- 390px(폰) · 320px(작은 폰) · 820px(태블릿) 가로 넘침 0건, console/page 오류 0건
- 모드(전체 225자 / 신습만 75자) 전환, 회차 카드/퀴즈 3유형(한자→훈음·훈음→한자·대표 낱말 빈칸),
  오답 노트, 틀린 문제만 다시 풀기, 처음부터 다시 풀기(모달), localStorage 단일 키 검증
- 홈 하단 2단 버튼(📖 PDF 학습 자료실 · ▶ 영상 보기 · 🛒 PDF 교재 구매(크몽 퍼센트 인코딩 주소)) 배치 검증
- 실행(로컬):  LD_LIBRARY_PATH=/workspace/.tmp/sysroot/usr/lib/x86_64-linux-gnu python3 web_eomun_6_2/test_web.py
- 실행(라이브): LD_LIBRARY_PATH=/workspace/.tmp/sysroot/usr/lib/x86_64-linux-gnu \\
    python3 web_eomun_6_2/test_web.py --url https://chac99775-collab.github.io/sulsul-eomun-6-2/
  (라이브 실행은 스크린샷을 shots_live/에, 결과를 test_result_live.txt에 저장)
"""
import argparse
import http.server
import json
import os
import re
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import build_web  # noqa: E402

SHOTS = os.path.join(HERE, "shots")
os.makedirs(SHOTS, exist_ok=True)
FONT_DIR = os.path.join(ROOT, "hanja_build", "shared", "fonts")
RESULT_FILE = os.path.join(HERE, "test_result.txt")

DATA, QUESTIONS, WORD_POOL, SRC_ENTRIES = build_web.build_data()
ENTRIES = DATA["entries"]
UNITS = DATA["units"]
UNIT = {u["id"]: u for u in UNITS}
MODES = DATA["modes"]
GRADES = DATA["grades"]
APP = DATA["app"]
SRC = {e["id"]: e for e in SRC_ENTRIES}

TITLE = build_web.PAGE_TITLE
FOOT = build_web.BRAND
NOTICE = build_web.DISCLAIMER
STATE_KEY = build_web.STATE_KEY
OTHER_KEY = "sulsul_vocab_g5_state_v2"
BLOG_URL = build_web.BLOG_URL
BLOG_LABEL = build_web.BLOG_LABEL
VIDEO_URL = build_web.VIDEO_URL
VIDEO_LABEL = build_web.VIDEO_LABEL
KMONG_URL = build_web.KMONG_URL
KMONG_LABEL = build_web.KMONG_LABEL
GRADE = build_web.NEW_GRADE
TOTAL = build_web.TOTAL_EXPECTED
NEW = build_web.NEW_EXPECTED
OLD = TOTAL - NEW
ALL_UNITS = TOTAL // 25
NEW_UNITS = NEW // 25
GRADE_ORDER = build_web.GRADE_ORDER
UNIT_SIZE = build_web.UNIT_SIZE
MODE_ALL = MODES["all"]
MODE_NEW = MODES["new"]
NEW_UNIT_IDS = MODE_NEW["unitIds"]
FIRST_NEW_UNIT = NEW_UNIT_IDS[0]
FIRST_NEW_UNIT_LABEL = UNIT[FIRST_NEW_UNIT]["label"]
FIRST_NEW_CHAR = UNIT[FIRST_NEW_UNIT]["keys"][0]
FIRST_ALL_UNIT = MODES["all"]["unitIds"][0]
# 가장 긴 훈음(다중 훈음) 문항 — 좁은 화면에서 글자 넘침 확인용
LONGEST_ID = max(ENTRIES, key=lambda k: len(ENTRIES[k]["hf"]))
LONGEST_UNIT = next(u for u in UNITS if LONGEST_ID in u["keys"])
LONGEST_POS = LONGEST_UNIT["keys"].index(LONGEST_ID)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path.startswith("/__fonts/"):
            name = os.path.basename(self.path)
            fp = os.path.join(FONT_DIR, name)
            if os.path.exists(fp):
                data = open(fp, "rb").read()
                ctype = "font/otf" if name.endswith(".otf") else "font/ttf"
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            self.send_error(404)
            return
        super().do_GET()


def start_server():
    handler = lambda *a, **kw: Quiet(*a, directory=HERE, **kw)
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{port}/index.html"


def font_css():
    return """
@font-face{font-family:'Pretendard';font-weight:100 900;src:url('/__fonts/NotoSansKR-var.ttf') format('truetype');}
@font-face{font-family:'Jua';font-weight:400;src:url('/__fonts/NotoSansKR-Bold.ttf') format('truetype');}
@font-face{font-family:'Noto Serif KR';font-weight:400 900;src:url('/__fonts/NotoSansCJKkr-Bold.otf') format('opentype');}
"""


def add_fonts(page):
    try:
        page.add_style_tag(content=font_css())
    except Exception:
        pass


def book_row(page):
    """홈 하단 2단 링크(윗줄 📖 PDF 학습 자료실 · 아랫줄 ▶ 영상 보기 + 🛒 PDF 교재 구매 나란히) 배치 측정."""
    return page.evaluate("""() => {
      const b = document.querySelector('a#blog-link');
      const v = document.querySelector('a#video-link');
      const k = document.querySelector('a#kmong-link');
      if (!b || !v || !k) return { missing: true };
      const br = b.getBoundingClientRect(), vr = v.getBoundingClientRect(), kr = k.getBoundingClientRect();
      const stackEl = document.querySelector('.home-book .link-stack');
      const rowEl = document.querySelector('.home-book .link-row');
      const stack = stackEl ? stackEl.getBoundingClientRect() : { left: 0, right: 0, top: 0, bottom: 0, width: 0 };
      const row = rowEl ? rowEl.getBoundingClientRect() : { left: 0, right: 0, top: 0, bottom: 0, width: 0 };
      const p = document.querySelector('.parts').getBoundingClientRect();
      const r = document.querySelector('.btn-reset').getBoundingClientRect();
      const f = document.querySelector('.home-foot').getBoundingClientRect();
      const lines = (el) => {
        const rg = document.createRange();
        rg.selectNodeContents(el);
        const rects = [...rg.getClientRects()].filter(x => x.width > 0 && x.height > 0);
        const tops = [];
        rects.forEach(x => { if (!tops.some(t => Math.abs(t - x.top) < 2)) tops.push(x.top); });
        return tops.length;
      };
      const info = (el, rc) => {
        const cs = getComputedStyle(el);
        return {
          w: rc.width, h: rc.height, left: rc.left, right: rc.right, top: rc.top, bottom: rc.bottom,
          scrollW: el.scrollWidth, clientW: el.clientWidth,
          textOverflow: el.scrollWidth > el.clientWidth + 1,
          lines: lines(el),
          fontSize: parseFloat(cs.fontSize),
          text: el.innerText.trim(),
          href: el.getAttribute('href'),
          target: el.getAttribute('target'),
          rel: el.getAttribute('rel'),
        };
      };
      return {
        missing: false,
        vw: window.innerWidth,
        blog: info(b, br), video: info(v, vr), kmong: info(k, kr),
        kmongVisible: !k.hidden && getComputedStyle(k).display !== 'none' && kr.width > 0 && kr.height > 0,
        stack: { left: stack.left, right: stack.right, top: stack.top, bottom: stack.bottom, width: stack.width },
        row: { left: row.left, right: row.right, top: row.top, bottom: row.bottom, width: row.width },
        after_parts: br.top > p.bottom && vr.top > p.bottom && kr.top > p.bottom,
        above_reset: Math.max(br.bottom, vr.bottom, kr.bottom) < r.top,
        above_foot: Math.max(br.bottom, vr.bottom, kr.bottom) < f.top,
        blog_above_video: br.bottom <= vr.top + 0.5,
        blog_full: Math.abs(br.left - stack.left) <= 1 && Math.abs(br.width - stack.width) <= 1.5,
        row_two: Math.abs(vr.top - kr.top) <= 1.5 && vr.right <= kr.left + 0.6
                 && Math.abs(vr.width - kr.width) <= 1.5
                 && Math.abs(vr.left - stack.left) <= 1.5 && Math.abs(kr.right - stack.right) <= 1.5
                 && Math.abs(kr.width - stack.width / 2) <= 12,
        inside_view: br.left >= -0.5 && vr.left >= -0.5 && kr.right <= window.innerWidth + 0.5,
        row_inside_view: row.left >= -0.5 && row.right <= window.innerWidth + 0.5,
      };
    }""")


def overflow(page, label, results):
    d = page.evaluate("""() => {
      const de = document.documentElement, vw = window.innerWidth, bad = [];
      document.querySelectorAll('body *').forEach(el => {
        const r = el.getBoundingClientRect();
        if (r.width > 0 && (r.right > vw + 0.6 || r.left < -0.6)) {
          const cs = getComputedStyle(el);
          if (cs.position === 'fixed') return;
          bad.push(el.tagName + '.' + el.className + ' [' + Math.round(r.left) + ',' + Math.round(r.right) + ']');
        }
      });
      return { vw, sw: de.scrollWidth, bad: bad.slice(0, 6) };
    }""")
    ok = d["sw"] <= d["vw"] and not d["bad"]
    results.append((f"overflow {label}", ok, d))


def main():
    global SHOTS, RESULT_FILE
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=None, help="라이브 URL 테스트 (예: https://chac99775-collab.github.io/sulsul-eomun-6-2/)")
    args, _ = ap.parse_known_args()
    live = bool(args.url)
    httpd = None
    if live:
        url = args.url
        SHOTS = os.path.join(HERE, "shots_live")
        RESULT_FILE = os.path.join(HERE, "test_result_live.txt")
        os.makedirs(SHOTS, exist_ok=True)
        print("LIVE URL:", url)
    else:
        httpd, url = start_server()
    results = []
    console_errors = []
    page_errors = []

    def ok(name, cond, detail=""):
        results.append((name, bool(cond), detail))
        if not cond:
            print("FAIL:", name, detail)

    def check_book_row(label):
        m = book_row(page)
        if m.get("missing"):
            ok("book row present " + label, False, m)
            return m
        ok("2-tier footer layout " + label,
           m["blog_above_video"] and m["blog_full"] and m["row_two"] and m["kmongVisible"]
           and m["after_parts"] and m["above_reset"] and m["above_foot"]
           and m["inside_view"] and m["row_inside_view"],
           {k: m[k] for k in ("vw", "blog_above_video", "blog_full", "row_two", "kmongVisible",
                              "after_parts", "above_reset", "above_foot", "inside_view", "row_inside_view")})
        ok("footer buttons single line no clip " + label,
           m["blog"]["lines"] == 1 and m["video"]["lines"] == 1 and m["kmong"]["lines"] == 1
           and not m["blog"]["textOverflow"] and not m["video"]["textOverflow"] and not m["kmong"]["textOverflow"]
           and m["blog"]["w"] > 100 and m["video"]["w"] > 100 and m["kmong"]["w"] > 100
           and m["blog"]["h"] <= 58 and m["video"]["h"] <= 58 and m["kmong"]["h"] <= 58,
           {"blog": m["blog"], "video": m["video"], "kmong": m["kmong"]})
        return m

    def state(page):
        raw = page.evaluate(f"localStorage.getItem('{STATE_KEY}')")
        return json.loads(raw) if raw else None

    def norm(s):
        return "".join(s.split())

    # ------------------------------------------------------------------ 데이터 자체 검증 (브라우저 전)
    counts = {g["g"]: g["n"] for g in GRADES}
    expect_counts = {g: build_web.GRADE_COUNTS[g] for g in GRADE_ORDER}
    ok("data grade counts", counts == expect_counts, counts)
    ok("data total chars", len(ENTRIES) == TOTAL and len(DATA["order"]) == TOTAL
       and len(set(DATA["order"])) == TOTAL, len(ENTRIES))
    ok("data units", len(UNITS) == ALL_UNITS and sum(len(u["keys"]) for u in UNITS) == TOTAL
       and all(len(u["keys"]) == UNIT_SIZE and len(u["q"]) == UNIT_SIZE for u in UNITS), len(UNITS))
    ok("data questions", sum(len(u["q"]) for u in UNITS) == TOTAL
       and len({q["c"] for u in UNITS for q in u["q"]}) == TOTAL)
    types = {"h": 0, "m": 0, "w": 0}
    idx = [0, 0, 0, 0]
    for u in UNITS:
        for q in u["q"]:
            types[q["k"]] += 1
            idx[q["a"]] += 1
    ok("data type balance", max(types.values()) - min(types.values()) <= 1 and types["h"] >= TOTAL // 3, types)
    ok("data answer index balance", max(idx) - min(idx) <= 1, idx)
    ok("data all mode = total", MODE_ALL["chars"] == TOTAL and MODE_ALL["q"] == TOTAL
       and len(MODE_ALL["unitIds"]) == ALL_UNITS and MODE_ALL["grades"] == GRADE_ORDER)
    ok("data new mode = 75 chars / 3 units", MODE_NEW["chars"] == NEW and MODE_NEW["q"] == NEW
       and len(MODE_NEW["unitIds"]) == NEW_UNITS and MODE_NEW["grades"] == [GRADE]
       and sum(len(UNIT[uid]["keys"]) for uid in MODE_NEW["unitIds"]) == NEW)
    new_idx = [0, 0, 0, 0]
    new_types = {"h": 0, "m": 0, "w": 0}
    new_ids = {k for uid in NEW_UNIT_IDS for k in UNIT[uid]["keys"]}
    for uid in NEW_UNIT_IDS:
        for q in UNIT[uid]["q"]:
            new_idx[q["a"]] += 1
            new_types[q["k"]] += 1
    ok("data new mode index balance", max(new_idx) - min(new_idx) <= 1, new_idx)
    ok("data new mode type balance", new_types == {"h": NEW // 3, "m": NEW // 3, "w": NEW // 3}, new_types)
    ok("data new mode unit ids", NEW_UNIT_IDS == ["%s-r%d" % (build_web.GRADE_SLUG[GRADE], i) for i in range(1, NEW_UNITS + 1)])
    ok("data prompt 3 types in first new unit", {q["k"] for q in UNIT[FIRST_NEW_UNIT]["q"]} == {"h", "m", "w"})
    ok("data source agrees", all(
        ENTRIES[k]["c"] == SRC[k]["c"] and ENTRIES[k]["hf"] == SRC[k]["hf"] and ENTRIES[k]["w"] == SRC[k]["w"]
        for k in ENTRIES))

    # 정적 검증: 단일 HTML · 외부 링크 3곳 · 퍼센트 인코딩 · 고지 · 저장소 키
    html = open(os.path.join(HERE, "index.html"), encoding="utf-8").read()
    ok("html title", ("<title>" + TITLE + "</title>") in html)
    urls = re.findall(r'https?://[^\s"\'<>)]+', html)
    ok("html external urls exactly 3", urls == [BLOG_URL, VIDEO_URL, KMONG_URL], urls)
    ok("html kmong percent-encoded",
       KMONG_URL == "https://kmong.com/@%EC%88%A0%EC%88%A0%ED%92%80%EB%A6%AC%EB%8A%94%ED%95%9C%EC%9E%90"
       and html.count(KMONG_URL) == 1)
    ok("html notice", html.count(NOTICE) == 1)
    ok("html state key single", set(re.findall(r"sulsul_[a-z0-9_]+", html.replace(VIDEO_URL, "").replace(BLOG_URL, "").replace(KMONG_URL, ""))) == {STATE_KEY})
    ok("html no external resource", not re.findall(r'(?:src|href)\s*=\s*["\']((?:https?:)?//[^"\']*)["\']', html)
       , re.findall(r'(?:src|href)\s*=\s*["\']((?:https?:)?//[^"\']*)["\']', html))
    html_no_urls = html.replace(VIDEO_URL, "").replace(BLOG_URL, "").replace(KMONG_URL, "")
    other_eomun_keys = {"sulsul_eomun_8_v1", "sulsul_eomun_7_2_v1", "sulsul_eomun_7_v1",
                        "sulsul_eomun_6_2_v1", "sulsul_eomun_6_v1"} - {STATE_KEY}
    ok("html no other app keys", "sulsul_vocab" not in html_no_urls and "sulsul_hanja" not in html_no_urls
       and not any(k in html_no_urls for k in other_eomun_keys), sorted(other_eomun_keys))

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                  locale="ko-KR", timezone_id="Asia/Seoul")
        if live:
            def _serve_font(route):
                name = os.path.basename(route.request.url.split("?")[0])
                fp = os.path.join(FONT_DIR, name)
                if os.path.exists(fp):
                    ctype = "font/otf" if name.endswith(".otf") else "font/ttf"
                    with open(fp, "rb") as ff:
                        route.fulfill(status=200, content_type=ctype, body=ff.read())
                else:
                    route.fulfill(status=404, body=b"")
            ctx.route("**/__fonts/**", _serve_font)
        page = ctx.new_page()
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: page_errors.append(str(e)))
        page.goto(url, wait_until="networkidle")
        add_fonts(page)
        page.wait_for_timeout(200)

        # ============================================================ 1. 홈 (기본 = 전체)
        ok("title", page.title() == TITLE, page.title())
        body = norm(page.inner_text("body"))
        ok("footer brand", norm(FOOT) in body)
        ok("unofficial notice exact", norm(NOTICE) in norm(page.inner_text(".home-note")), page.inner_text(".home-note"))
        ok("hero title", norm(APP["heroMain"]) in body and "복습퀴즈" in body)
        ok("mode tabs exist", page.locator(".mode-btn").count() == 2)
        ok("mode labels all/new",
           norm(MODE_ALL["label"]) in body and norm(MODE_NEW["label"]) in body
           and norm(MODE_ALL["sub"]) in body and norm(MODE_NEW["sub"]) in body,
           (MODE_ALL["label"], MODE_NEW["label"], MODE_ALL["sub"], MODE_NEW["sub"]))
        ok("default mode all on", "on" in (page.locator('.mode-btn[data-mode="all"]').get_attribute("class") or "")
           and page.locator('.mode-btn[data-mode="all"]').get_attribute("aria-selected") == "true")
        ok("hero eyebrow all", norm(MODE_ALL["eyebrow"]) in body, MODE_ALL["eyebrow"])
        ok("hero ring 0/%d" % ALL_UNITS, "0/%d" % ALL_UNITS in norm(page.inner_text(".hero-ring")), page.inner_text(".hero-ring"))
        ok("hero stats 0/%d" % TOTAL, "0/%d" % TOTAL in norm(page.inner_text(".hero-stats")) and ("복습문항%d" % TOTAL) in body)
        ok("all mode %d grade sections" % len(GRADE_ORDER), page.locator(".part").count() == len(GRADE_ORDER), page.locator(".part").count())
        tags = [page.locator(".part .part-tag").nth(i).inner_text().strip() for i in range(len(GRADE_ORDER))]
        ok("grade order", tags == GRADE_ORDER, tags)
        exp_tiles = [GRADES[i]["rounds"] for i in range(len(GRADES))]
        tile_counts = [page.locator(".part").nth(i).locator(".day-tile").count() for i in range(len(GRADES))]
        ok("unit tiles per grade", tile_counts == exp_tiles, tile_counts)
        ok("all mode %d tiles" % ALL_UNITS, page.locator(".day-tile").count() == ALL_UNITS)
        parts_txt = norm(page.inner_text(".parts"))
        for g in GRADES:
            frag = norm("%s자·%d회차(25자씩)" % (g["n"], g["rounds"]))
            ok("parts text " + g["g"], frag in parts_txt and norm("%d~%d번" % (g["from"], g["to"])) in parts_txt, frag)
        t0 = UNIT[FIRST_ALL_UNIT]
        today = norm(page.inner_text(".today"))
        ok("today card first unit", norm(t0["label"]) in today and norm(t0["sub"]) in today
           and norm("한자 25개 · 퀴즈 25문항") in today and norm(t0["label"] + " 시작하기") in today, today[:200])
        ok("reset button on home", page.locator(".btn-reset").count() == 1)
        bk = page.locator("a#blog-link")
        vd = page.locator("a#video-link")
        km = page.locator("a#kmong-link")
        ok("blog link on home", bk.count() == 1)
        ok("video link on home", vd.count() == 1)
        if bk.count() == 1 and vd.count() == 1 and km.count() == 1:
            ok("blog link label", bk.inner_text().strip() == BLOG_LABEL, bk.inner_text())
            ok("blog link href", bk.get_attribute("href") == BLOG_URL, bk.get_attribute("href"))
            ok("blog link new tab noopener noreferrer", bk.get_attribute("target") == "_blank" and bk.get_attribute("rel") == "noopener noreferrer")
            ok("video link label", vd.inner_text().strip() == VIDEO_LABEL, vd.inner_text())
            ok("video link href", vd.get_attribute("href") == VIDEO_URL, vd.get_attribute("href"))
            ok("video link new tab noopener noreferrer", vd.get_attribute("target") == "_blank" and vd.get_attribute("rel") == "noopener noreferrer")
            ok("kmong link visible", km.is_visible() and km.get_attribute("hidden") is None)
            ok("kmong link label", km.inner_text().strip() == KMONG_LABEL, km.inner_text())
            ok("kmong link href percent-encoded", km.get_attribute("href") == KMONG_URL, km.get_attribute("href"))
            ok("kmong link new tab noopener noreferrer", km.get_attribute("target") == "_blank" and km.get_attribute("rel") == "noopener noreferrer")
            m390 = check_book_row("home all 390")
        ok("no wrong cta when empty", page.locator('[data-act="wrong-quiz"]').count() == 0)
        ok("no state written before study", page.evaluate("Object.keys(localStorage)") == [], page.evaluate("Object.keys(localStorage)"))
        overflow(page, "home all 390", results)
        page.screenshot(path=os.path.join(SHOTS, "01_home_all_390.png"), full_page=True)

        # ============================================================ 2. 모드 전환: 신습만
        page.locator('.mode-btn[data-mode="new"]').click()
        page.wait_for_timeout(150)
        body = norm(page.inner_text("body"))
        ok("new mode on", page.locator('.mode-btn[data-mode="new"]').get_attribute("aria-selected") == "true")
        ok("new mode eyebrow", norm(MODE_NEW["eyebrow"]) in body, MODE_NEW["eyebrow"])
        ok("new mode ring 0/%d" % NEW_UNITS, "0/%d" % NEW_UNITS in norm(page.inner_text(".hero-ring")))
        ok("new mode stats 0/%d" % NEW, "0/%d" % NEW in norm(page.inner_text(".hero-stats")) and ("복습문항%d" % NEW) in body)
        ok("new mode 1 grade section", page.locator(".part").count() == 1)
        ok("new mode part tag", page.locator(".part .part-tag").inner_text().strip() == GRADE, page.inner_text(".part .part-tag"))
        ok("new mode %d tiles" % NEW_UNITS, page.locator(".day-tile").count() == NEW_UNITS)
        ok("new mode part title", norm("1~75번") in norm(page.inner_text(".part")), page.inner_text(".part")[:120])
        today = norm(page.inner_text(".today"))
        ok("new mode today card", norm(FIRST_NEW_UNIT_LABEL) in today and "1~25번·25자" in today and norm(GRADE) in today, today[:200])
        ok("mode persisted new", state(page) is not None and state(page)["mode"] == "new", state(page))
        ok("new mode single today marker", page.locator(".day-tile .dt-today").count() == 1
           and "오늘" in page.locator('.day-tile[data-unit="%s"] .dt-mark' % FIRST_NEW_UNIT).inner_text())
        overflow(page, "home new 390", results)
        check_book_row("home new 390")
        page.screenshot(path=os.path.join(SHOTS, "02_home_new_390.png"), full_page=True)

        # ============================================================ 3. 신습 1회차 한자 카드
        page.locator('.day-tile[data-unit="%s"]' % FIRST_NEW_UNIT).click()
        page.wait_for_timeout(150)
        head = norm(page.inner_text(".day-head"))
        ok("unit head", norm(FIRST_NEW_UNIT_LABEL) in head and norm(GRADE + " · 1~25번 · 25자") in head, head)
        ok("unit seg tabs", "한자카드0/25" in norm(page.inner_text(".seg")) and "퀴즈0/25" in norm(page.inner_text(".seg")))
        e0 = ENTRIES[FIRST_NEW_CHAR]
        card = page.inner_text(".word-card")
        ok("card0 char", page.inner_text(".ja-big").strip() == e0["c"], page.inner_text(".ja-big"))
        ok("card0 hun", norm(page.inner_text(".wc-hun")) == norm(e0["hf"]), page.inner_text(".wc-hun"))
        ok("card0 words+meaning", all(norm(x) in norm(card) for x in (e0["w"][0][0], e0["w"][0][1], e0["w"][0][2], e0["w"][1][0], e0["w"][1][1], e0["w"][1][2])), card[:300])
        ok("card0 bu", norm("부수 %s(%s) · 총획 %d획" % (e0["bu"], e0["bh"], e0["st"])) in norm(card), norm(card)[:400])
        ok("card0 exam point", norm(e0["ep"]) in norm(card), e0["ep"])
        ok("card0 count", "한자1/25" in norm(page.inner_text(".wc-count")))
        page.screenshot(path=os.path.join(SHOTS, "03_card_new_1_390.png"), full_page=True)

        # 키보드로 다음/이전
        e1 = ENTRIES[UNIT[FIRST_NEW_UNIT]["keys"][1]]
        page.keyboard.press("ArrowRight")
        page.wait_for_timeout(80)
        ok("keyboard next card", page.inner_text(".ja-big").strip() == e1["c"], page.inner_text(".ja-big"))
        page.keyboard.press("ArrowLeft")
        page.wait_for_timeout(80)
        ok("keyboard prev card", page.inner_text(".ja-big").strip() == e0["c"], page.inner_text(".ja-big"))

        # '익혔어요' → 다음 카드로 자동 이동 + 저장
        page.locator('[data-act="toggle-learn"]').click()
        page.wait_for_timeout(120)
        st = state(page)
        ok("state single key", page.evaluate("Object.keys(localStorage)") == [STATE_KEY], page.evaluate("Object.keys(localStorage)"))
        ok("state learned first new char", st and st["learned"] == [FIRST_NEW_CHAR] and st["done"] == [] and st["wrong"] == [] and st["mode"] == "new", st)
        ok("card advanced to 2", page.inner_text(".ja-big").strip() == e1["c"], page.inner_text(".ja-big"))
        ok("learned counter", "1/25" in norm(page.inner_text(".seg")) and "익힌한자1/25" in norm(page.inner_text(".pager")), norm(page.inner_text(".pager")))
        page.locator('.day-head [data-act="go-home"]').first.click()
        page.wait_for_timeout(120)
        ok("home after learn stats new", "1/75" in norm(page.inner_text(".hero-stats")), page.inner_text(".hero-stats"))
        ok("today marker stays first unit until quiz done", page.locator(".day-tile .dt-today").count() == 1
           and "오늘" in page.locator('.day-tile[data-unit="%s"] .dt-mark' % FIRST_NEW_UNIT).inner_text())

        # ============================================================ 4. 신습 1회차 퀴즈 (1번 오답 → 나머지 정답)
        page.locator('.day-tile[data-unit="%s"]' % FIRST_NEW_UNIT).click()
        page.wait_for_timeout(120)
        page.locator('[data-act="unit-tab"][data-tab="quiz"]').last.click()
        page.wait_for_timeout(120)
        u1q = UNIT[FIRST_NEW_UNIT]["q"]
        page.locator('[data-act="unit-tab"][data-tab="cards"]').last.click()
        page.wait_for_timeout(100)
        ok("quiz->cards switch", page.locator(".word-card .ja-big").count() == 1 and page.locator(".q-card").count() == 0)
        page.locator('[data-act="unit-tab"][data-tab="quiz"]').last.click()
        page.wait_for_timeout(100)
        ok("cards->quiz switch", page.locator(".q-card").count() == 1 and page.locator(".word-card").count() == 0)
        ok("quiz has 25 questions", len(u1q) == 25 and "문제1/25" in norm(page.inner_text(".q-count")), page.inner_text(".q-count"))
        ok("unit quiz has 3 types", {q["k"] for q in u1q} == {"h", "m", "w"}, sorted({q["k"] for q in u1q}))

        # q0: 한자 → 훈음
        q0 = u1q[0]
        ok("q0 type h", q0["k"] == "h" and "한자 → 훈음" in page.inner_text(".q-type"), page.inner_text(".q-type"))
        ok("q0 big hanja", page.inner_text(".q-ja").strip() == ENTRIES[q0["c"]]["c"], page.inner_text(".q-ja"))
        ok("q0 4 options", page.locator(".opt").count() == 4)
        wrong_i = (q0["a"] + 1) % 4
        page.locator(f'.opt[data-i="{wrong_i}"]').click()
        page.wait_for_timeout(150)
        fb = page.inner_text("#fb")
        ok("q0 wrong fb", "오답" in fb and "아쉬워요" in fb and ENTRIES[q0["c"]]["c"] in fb and "오답 노트에 담아 둘게요" in fb, fb[:220])
        st = state(page)
        ok("q0 wrong stored", st and st["wrong"] == [q0["c"]], st)
        ok("wrong option marked", page.locator(".opt.wrong").count() == 1 and page.locator(".opt.correct").count() == 1)
        page.screenshot(path=os.path.join(SHOTS, "05_quiz_h_wrong_390.png"), full_page=True)
        page.locator('[data-act="quiz-next"]').click()
        page.wait_for_timeout(100)

        # q1: 훈음 → 한자
        q1 = u1q[1]
        ok("q1 type m", q1["k"] == "m" and "훈음 → 한자" in page.inner_text(".q-type"), page.inner_text(".q-type"))
        ok("q1 hun shown", norm(page.inner_text(".q-hun")) == norm(ENTRIES[q1["c"]]["hf"]), page.inner_text(".q-hun"))
        ok("q1 options are hanja", page.locator(".opt .ja-opt").count() == 4)
        page.locator(f'.opt[data-i="{q1["a"]}"]').click()
        page.wait_for_timeout(120)
        ok("q1 correct fb", "정확해요" in page.inner_text("#fb") and "정답" in page.inner_text("#fb"))
        page.screenshot(path=os.path.join(SHOTS, "06_quiz_m_feedback_390.png"), full_page=True)
        page.locator('[data-act="quiz-next"]').click()
        page.wait_for_timeout(100)

        # q2: 대표 낱말 빈칸
        q2 = u1q[2]
        ok("q2 type w", q2["k"] == "w" and "대표 낱말 빈칸" in page.inner_text(".q-type"), page.inner_text(".q-type"))
        wd = norm(page.inner_text(".q-word"))
        ok("q2 blank shown", "□" in wd and norm(q2["wr"]) in wd and norm(q2["wd"].replace("□", "")) in wd, wd)
        ok("q2 options are hanja", page.locator(".opt .ja-opt").count() == 4)
        page.locator(f'.opt[data-i="{q2["a"]}"]').click()
        page.wait_for_timeout(120)
        ok("q2 correct fb", "정확해요" in page.inner_text("#fb"))
        page.screenshot(path=os.path.join(SHOTS, "07_quiz_w_feedback_390.png"), full_page=True)

        bad_q = []
        for qi in range(3, 25):
            page.locator('[data-act="quiz-next"]').click()
            page.wait_for_timeout(15)
            page.locator(f'.opt[data-i="{u1q[qi]["a"]}"]').click()
            page.wait_for_timeout(15)
            if "정확해요" not in page.inner_text("#fb"):
                bad_q.append(qi)
        ok("rest 22 questions correct", not bad_q, bad_q[:5])
        page.locator('[data-act="quiz-next"]').click()
        page.wait_for_timeout(150)
        res = page.inner_text(".result")
        ok("result shown", norm(FIRST_NEW_UNIT_LABEL + " 완료!") in norm(res) and "24" in res and "/25문제맞혔어요" in norm(res), res[:200])
        ok("result wrong chips", "틀린한자1개" in norm(res) and ENTRIES[q0["c"]]["c"] in res, res[:300])
        st = state(page)
        ok("done stored first new unit", st and st["done"] == [FIRST_NEW_UNIT] and st["wrong"] == [q0["c"]] and st["learned"] == [FIRST_NEW_CHAR], st)
        page.screenshot(path=os.path.join(SHOTS, "08_result_new_r1_390.png"), full_page=True)

        # ============================================================ 5. 홈 진행·새로고침 유지
        page.locator('.result [data-act="go-home"]').click()
        page.wait_for_timeout(150)
        ok("home ring 1/%d (new)" % NEW_UNITS, "1/%d" % NEW_UNITS in norm(page.inner_text(".hero-ring")), page.inner_text(".hero-ring"))
        ok("home wrong cta (1문제)", page.locator('.home-wrong [data-act="wrong-quiz"]').count() == 1
           and "틀린 문제만 다시 풀기 (1문제)" in page.inner_text(".home-wrong"), page.inner_text(".home-wrong"))
        ok("tile first new unit done", "done" in (page.locator('.day-tile[data-unit="%s"]' % FIRST_NEW_UNIT).get_attribute("class") or ""))
        second_new_unit = NEW_UNIT_IDS[1]
        ok("today marker moves to second new unit", page.locator(".day-tile .dt-today").count() == 1
           and "오늘" in page.locator('.day-tile[data-unit="%s"] .dt-mark' % second_new_unit).inner_text())
        ok("today card now second new unit", norm(UNIT[second_new_unit]["label"]) in norm(page.inner_text(".today"))
           and "26~50번·25자" in norm(page.inner_text(".today")), norm(page.inner_text(".today"))[:160])
        page.screenshot(path=os.path.join(SHOTS, "09_home_progress_390.png"), full_page=True)
        # 전체 모드로 바꾸면 같은 기록 공유 (1/9 · 1/225)
        page.locator('.mode-btn[data-mode="all"]').click()
        page.wait_for_timeout(150)
        ok("all mode shares done 1/%d" % ALL_UNITS, "1/%d" % ALL_UNITS in norm(page.inner_text(".hero-ring")), page.inner_text(".hero-ring"))
        ok("all mode shares learned 1/%d" % TOTAL, "1/%d" % TOTAL in norm(page.inner_text(".hero-stats")), page.inner_text(".hero-stats"))
        ok("tile done visible in all mode", "done" in (page.locator('.day-tile[data-unit="%s"]' % FIRST_NEW_UNIT).get_attribute("class") or ""))
        page.reload(wait_until="networkidle")
        add_fonts(page)
        page.wait_for_timeout(200)
        ok("persist ring 1/%d" % ALL_UNITS, "1/%d" % ALL_UNITS in norm(page.inner_text(".hero-ring")))
        ok("persist learned 1/%d" % TOTAL, "1/%d" % TOTAL in norm(page.inner_text(".hero-stats")))
        ok("persist badge 1", page.inner_text("#note-badge") == "1", page.inner_text("#note-badge"))
        ok("persist mode all", "on" in (page.locator('.mode-btn[data-mode="all"]').get_attribute("class") or ""))

        # ============================================================ 6. 틀린 문제만 다시 풀기 (맞히면 제거)
        page.locator('.home-wrong [data-act="wrong-quiz"]').click()
        page.wait_for_timeout(150)
        wh = norm(page.inner_text(".day-head"))
        ok("wrong mode header", "틀린문제다시풀기" in wh and "1문제" in wh, wh)
        ok("wrong mode q count", "문제1/1" in norm(page.inner_text(".q-count")))
        ok("wrong mode has no seg", page.locator(".seg").count() == 0)
        page.screenshot(path=os.path.join(SHOTS, "10_wrong_quiz_390.png"), full_page=True)
        page.locator(f'.opt[data-i="{q0["a"]}"]').click()
        page.wait_for_timeout(150)
        fb = page.inner_text("#fb")
        ok("wrong-mode correct fb", "정확해요" in fb and "오답 목록에서 정리했어요" in fb, fb[:200])
        ok("wrong cleared in state", state(page)["wrong"] == [], state(page))
        page.screenshot(path=os.path.join(SHOTS, "11_wrong_cleared_fb_390.png"), full_page=True)
        page.locator('[data-act="quiz-next"]').click()
        page.wait_for_timeout(200)
        wres = norm(page.inner_text(".result"))
        ok("wrong result", "틀린문제1/1맞혔어요" in wres and "오답노트를깨끗이비웠어요" in wres, wres[:200])
        page.screenshot(path=os.path.join(SHOTS, "12_wrong_result_390.png"), full_page=True)
        page.locator('.result [data-act="go-note"]').click()
        page.wait_for_timeout(150)
        ok("note empty after clear", "아직 틀린 한자가 없어요" in page.inner_text(".empty"))
        ok("badge hidden after clear", page.evaluate("document.getElementById('note-badge').hidden") is True)

        # ============================================================ 7. 오답 노트: 2개 틀림 → 노트 확인 → 정리
        page.locator('.tab[data-act="go-home"]').click()
        page.wait_for_timeout(120)
        page.locator('.day-tile[data-unit="%s"]' % FIRST_ALL_UNIT).click()
        page.wait_for_timeout(120)
        page.locator('[data-act="unit-tab"][data-tab="quiz"]').last.click()
        page.wait_for_timeout(120)
        u2q = UNIT[FIRST_ALL_UNIT]["q"]
        for qi in (0, 1):
            qi_i = (u2q[qi]["a"] + 1) % 4
            page.locator(f'.opt[data-i="{qi_i}"]').click()
            page.wait_for_timeout(80)
            page.locator('[data-act="quiz-next"]').click()
            page.wait_for_timeout(80)
        page.locator('.day-head [data-act="go-home"]').first.click()
        page.wait_for_timeout(120)
        ok("home wrong cta (2문제)", "틀린 문제만 다시 풀기 (2문제)" in page.inner_text(".home-wrong"), page.inner_text(".home-wrong"))
        page.locator('.tab[data-act="go-note"]').click()
        page.wait_for_timeout(150)
        ok("note 2 cards", page.locator(".rev-card").count() == 2, page.locator(".rev-card").count())
        first_id = u2q[0]["c"]
        first_e = ENTRIES[first_id]
        ok("note first card", page.locator(".rev-card .rc-word").first.inner_text().strip() == first_e["c"]
           and page.locator(".rev-card .rc-day").first.inner_text().strip() == first_e["g"]
           and norm(UNIT[FIRST_ALL_UNIT]["label"]) in norm(page.locator(".rev-card .rc-theme").first.inner_text()),
           page.locator(".rev-card").first.inner_text()[:120])
        ok("note body hidden initially", page.locator(".rev-card .rc-body").first.get_attribute("hidden") is not None)
        page.locator('.rev-card [data-act="toggle-reveal"]').first.click()
        page.wait_for_timeout(120)
        rcb = norm(page.locator(".rev-card .rc-body").first.inner_text())
        ok("note body revealed", norm(first_e["hf"]) in rcb and first_e["w"][0][0] in rcb and "부수" in rcb and norm(first_e["ep"]) in rcb, rcb[:240])
        ok("note CTA", "틀린문제만다시풀기(2문제)" in norm(page.inner_text(".note-cta")))
        page.screenshot(path=os.path.join(SHOTS, "13_note_390.png"), full_page=True)
        page.locator('.rev-card [data-act="clear-wrong"]').first.click()
        page.wait_for_timeout(120)
        ok("note clear removes one", page.locator(".rev-card").count() == 1 and state(page)["wrong"] == [u2q[1]["c"]], state(page))

        # 일반 퀴즈에서 맞히면 오답 목록에서 정리되는지
        page.locator('.tab[data-act="go-home"]').click()
        page.wait_for_timeout(100)
        page.locator('.day-tile[data-unit="%s"]' % FIRST_ALL_UNIT).click()
        page.wait_for_timeout(100)
        page.locator('[data-act="unit-tab"][data-tab="quiz"]').last.click()
        page.wait_for_timeout(100)
        page.locator(f'.opt[data-i="{u2q[0]["a"]}"]').click()
        page.wait_for_timeout(120)
        ok("normal quiz correct keeps other wrong", state(page)["wrong"] == [u2q[1]["c"]], state(page))
        page.locator('[data-act="quiz-next"]').click()
        page.wait_for_timeout(100)
        page.locator(f'.opt[data-i="{u2q[1]["a"]}"]').click()
        page.wait_for_timeout(120)
        ok("normal quiz re-solve clears wrong", "오답 목록에서 정리했어요" in page.inner_text("#fb") and state(page)["wrong"] == [], state(page))
        page.locator('[data-act="quiz-next"]').click()
        page.wait_for_timeout(100)
        page.locator(f'.opt[data-i="{(u2q[2]["a"] + 1) % 4}"]').click()
        page.wait_for_timeout(120)
        ok("third question wrong recorded", state(page)["wrong"] == [u2q[2]["c"]], state(page))
        page.locator('.day-head [data-act="go-home"]').first.click()
        page.wait_for_timeout(120)

        # ============================================================ 8. 처음부터 다시 풀기 (확인 모달)
        page.evaluate(f"localStorage.setItem('{OTHER_KEY}', JSON.stringify({{done:[5]}}))")
        before = state(page)
        ok("state exists before reset", before and before["done"] == [FIRST_NEW_UNIT] and before["learned"] == [FIRST_NEW_CHAR]
           and before["wrong"] == [u2q[2]["c"]], before)
        page.locator(".btn-reset").click()
        page.wait_for_timeout(120)
        ok("modal opens", page.locator("#modal").is_visible() and "처음부터 다시 풀까요?" in page.inner_text("#modal"))
        ok("modal text", "모두지워지고0%부터다시시작해요" in norm(page.inner_text("#modal")))
        page.screenshot(path=os.path.join(SHOTS, "14_reset_modal_390.png"), full_page=True)
        overflow(page, "modal 390", results)
        page.locator('#modal button[data-act="modal-cancel"]').click()
        page.wait_for_timeout(100)
        ok("cancel closes modal", not page.locator("#modal").is_visible())
        ok("cancel keeps state", state(page) == before)
        page.locator(".btn-reset").click()
        page.wait_for_timeout(80)
        page.keyboard.press("Escape")
        page.wait_for_timeout(80)
        ok("escape closes modal", not page.locator("#modal").is_visible())
        ok("escape keeps state", state(page) == before)
        page.locator(".btn-reset").click()
        page.wait_for_timeout(80)
        page.locator('#modal [data-act="modal-ok"]').click()
        page.wait_for_timeout(200)
        ok("confirm closes modal", not page.locator("#modal").is_visible())
        ok("state key removed", page.evaluate(f"localStorage.getItem('{STATE_KEY}')") is None)
        ok("other app key untouched", page.evaluate(f"localStorage.getItem('{OTHER_KEY}')") is not None)
        ok("home back to 0/%d" % ALL_UNITS, "0/%d" % ALL_UNITS in norm(page.inner_text(".hero-ring")))
        ok("learned back to 0/%d" % TOTAL, "0/%d" % TOTAL in norm(page.inner_text(".hero-stats")))
        ok("badge hidden", page.evaluate("document.getElementById('note-badge').hidden") is True)
        ok("no wrong cta after reset", page.locator('[data-act="wrong-quiz"]').count() == 0)
        ok("tiles not done", page.locator(".day-tile.done").count() == 0)
        page.reload(wait_until="networkidle")
        add_fonts(page)
        page.wait_for_timeout(200)
        ok("reset persists after reload", "0/%d" % ALL_UNITS in norm(page.inner_text(".hero-ring")))
        page.evaluate("localStorage.clear()")

        # ============================================================ 9. 전 문항 전수: 정답만 눌러 전체 누적 완주
        page.goto(url, wait_until="networkidle")
        add_fonts(page)
        page.wait_for_timeout(150)
        page.locator('.mode-btn[data-mode="all"]').click()
        page.wait_for_timeout(100)
        bad = []
        for u in UNITS:
            page.locator(f'.day-tile[data-unit="{u["id"]}"]').click()
            page.wait_for_timeout(10)
            page.locator('[data-act="unit-tab"][data-tab="quiz"]').last.click()
            page.wait_for_timeout(10)
            for qi, q in enumerate(u["q"]):
                e = ENTRIES[q["c"]]
                expected = e["hf"] if q["k"] == "h" else e["c"]
                got = page.locator(f'.opt[data-i="{q["a"]}"] .opt-text').inner_text().strip()
                if got != expected:
                    bad.append((u["id"], qi, "option text", got, expected))
                page.locator(f'.opt[data-i="{q["a"]}"]').click()
                page.wait_for_timeout(2)
                if "정확해요" not in page.inner_text("#fb"):
                    bad.append((u["id"], qi, "fb not ok"))
                page.locator('[data-act="quiz-next"]').click()
                page.wait_for_timeout(2)
            if norm(u["label"] + " 완료!") not in norm(page.inner_text(".result")):
                bad.append((u["id"], "result", page.inner_text(".result")[:80]))
            page.locator('.result [data-act="go-home"]').click()
            page.wait_for_timeout(6)
        ok("all %d questions answered correctly" % TOTAL, not bad, bad[:8])
        st = state(page)
        ok("all %d units done" % ALL_UNITS, st and len(st["done"]) == ALL_UNITS, len(st["done"]) if st else None)
        ok("no wrong after perfect run", st and st["wrong"] == [], st and st["wrong"])
        ok("all mode home %d/%d" % (ALL_UNITS, ALL_UNITS), ("%d/%d" % (ALL_UNITS, ALL_UNITS)) in norm(page.inner_text(".hero-ring")))
        ok("all mode home /%d" % TOTAL, ("/%d" % TOTAL) in norm(page.inner_text(".hero-stats")))
        page.screenshot(path=os.path.join(SHOTS, "15_home_all_complete_390.png"), full_page=True)

        # 신습 모드도 완료 상태 공유 확인
        page.locator('.mode-btn[data-mode="new"]').click()
        page.wait_for_timeout(120)
        ok("new mode shares done %d/%d" % (NEW_UNITS, NEW_UNITS), ("%d/%d" % (NEW_UNITS, NEW_UNITS)) in norm(page.inner_text(".hero-ring")), page.inner_text(".hero-ring"))
        ok("new mode all-done card", norm("별 %d개를 모았어요" % NEW_UNITS) in norm(page.inner_text(".today"))
           and norm(MODE_NEW["label"] + " %d회차를 모두 마쳤어요" % NEW_UNITS) in norm(page.inner_text(".today")), norm(page.inner_text(".today"))[:240])
        page.screenshot(path=os.path.join(SHOTS, "16_home_new_complete_390.png"), full_page=True)

        # ============================================================ 10. 가로 넘침 (390 / 320 / 820)
        page.evaluate("localStorage.clear()")
        page.goto(url, wait_until="networkidle")
        add_fonts(page)
        page.wait_for_timeout(150)
        for w in (390, 320, 820):
            page.set_viewport_size({"width": w, "height": 844})
            page.wait_for_timeout(120)
            overflow(page, f"home all {w}", results)
            check_book_row(f"home all {w}")
            page.evaluate("document.querySelector('.home-book').scrollIntoView({block:'center'})")
            page.wait_for_timeout(80)
            page.screenshot(path=os.path.join(SHOTS, f"26_book_row_{w}.png"))
            page.evaluate("window.scrollTo(0, 0)")
            if w == 320:
                page.screenshot(path=os.path.join(SHOTS, "27_home_all_320.png"), full_page=True)
            page.locator('.mode-btn[data-mode="new"]').click()
            page.wait_for_timeout(120)
            overflow(page, f"home new {w}", results)
            check_book_row(f"home new {w}")
            if w == 320:
                page.screenshot(path=os.path.join(SHOTS, "17_home_new_320.png"), full_page=True)
            if w == 820:
                page.screenshot(path=os.path.join(SHOTS, "18_home_new_820.png"), full_page=True)
            page.locator('.mode-btn[data-mode="all"]').click()
            page.wait_for_timeout(100)
            page.locator(".btn-reset").click()
            page.wait_for_timeout(100)
            overflow(page, f"modal {w}", results)
            if w == 320:
                page.wait_for_timeout(350)
                page.screenshot(path=os.path.join(SHOTS, "19_modal_320.png"), full_page=False)
            page.locator('#modal button[data-act="modal-cancel"]').click()
            page.wait_for_timeout(80)
            page.locator('.day-tile[data-unit="%s"]' % FIRST_ALL_UNIT).click()
            page.wait_for_timeout(100)
            overflow(page, f"card {w}", results)
            if w == 320:
                page.screenshot(path=os.path.join(SHOTS, "20_card_320.png"), full_page=True)
            if w == 820:
                page.screenshot(path=os.path.join(SHOTS, "21_card_820.png"), full_page=True)
            page.locator('[data-act="unit-tab"][data-tab="quiz"]').last.click()
            page.wait_for_timeout(100)
            overflow(page, f"quiz h {w}", results)
            wi = (u2q[0]["a"] + 1) % 4
            page.locator(f'.opt[data-i="{wi}"]').click()
            page.wait_for_timeout(100)
            overflow(page, f"quiz h fb {w}", results)
            if w == 390:
                page.screenshot(path=os.path.join(SHOTS, "22_quiz_h_390.png"), full_page=True)
            page.locator('[data-act="quiz-next"]').click()
            page.wait_for_timeout(80)
            overflow(page, f"quiz m {w}", results)
            page.locator(f'.opt[data-i="{u2q[1]["a"]}"]').click()
            page.wait_for_timeout(100)
            overflow(page, f"quiz m fb {w}", results)
            if w == 320:
                page.screenshot(path=os.path.join(SHOTS, "23_quiz_m_320.png"), full_page=True)
            page.locator('[data-act="quiz-next"]').click()
            page.wait_for_timeout(80)
            overflow(page, f"quiz w {w}", results)
            page.locator(f'.opt[data-i="{u2q[2]["a"]}"]').click()
            page.wait_for_timeout(100)
            overflow(page, f"quiz w fb {w}", results)
            if w == 820:
                page.screenshot(path=os.path.join(SHOTS, "24_quiz_w_820.png"), full_page=True)
            page.locator('.day-head [data-act="go-home"]').first.click()
            page.wait_for_timeout(100)
            page.locator('.home-wrong [data-act="wrong-quiz"]').click()
            page.wait_for_timeout(120)
            overflow(page, f"wrong-quiz {w}", results)
            page.locator(f'.opt[data-i="{(u2q[0]["a"] + 1) % 4}"]').click()
            page.wait_for_timeout(100)
            overflow(page, f"wrong fb {w}", results)
            page.locator('.day-head [data-act="go-home"]').first.click()
            page.wait_for_timeout(100)
            page.locator('.tab[data-act="go-note"]').click()
            page.wait_for_timeout(120)
            overflow(page, f"note {w}", results)
            if w == 320:
                page.screenshot(path=os.path.join(SHOTS, "25_note_320.png"), full_page=True)
            page.locator('.tab[data-act="go-home"]').click()
            page.wait_for_timeout(80)
            page.evaluate("localStorage.clear()")
            page.reload(wait_until="networkidle")
            add_fonts(page)
            page.wait_for_timeout(100)

        # ============================================================ 11. 가장 긴 훈음 문항 (좁은 화면 320)
        page.set_viewport_size({"width": 320, "height": 844})
        page.goto(url, wait_until="networkidle")
        add_fonts(page)
        page.wait_for_timeout(150)
        page.locator('.mode-btn[data-mode="all"]').click()
        page.wait_for_timeout(100)
        page.locator('.day-tile[data-unit="%s"]' % LONGEST_UNIT["id"]).click()
        page.wait_for_timeout(100)
        page.locator('[data-act="unit-tab"][data-tab="quiz"]').last.click()
        page.wait_for_timeout(100)
        for qi in range(LONGEST_POS):
            page.locator(f'.opt[data-i="{LONGEST_UNIT["q"][qi]["a"]}"]').click()
            page.wait_for_timeout(5)
            page.locator('[data-act="quiz-next"]').click()
            page.wait_for_timeout(5)
        lq = LONGEST_UNIT["q"][LONGEST_POS]
        ok("longest hun question reached", norm(ENTRIES[lq["c"]]["hf"]) in norm(page.inner_text(".q-card")), (LONGEST_ID, lq["k"]))
        overflow(page, "quiz longest hun 320", results)
        page.screenshot(path=os.path.join(SHOTS, "28_quiz_longest_hun_320.png"), full_page=True)
        page.locator(f'.opt[data-i="{lq["a"]}"]').click()
        page.wait_for_timeout(100)
        overflow(page, "quiz longest hun fb 320", results)
        page.screenshot(path=os.path.join(SHOTS, "29_quiz_longest_hun_fb_320.png"), full_page=True)
        page.set_viewport_size({"width": 390, "height": 844})

        browser.close()
    if httpd:
        httpd.shutdown()

    print()
    passed = sum(1 for _, c, _ in results if c)
    for name, c, detail in results:
        print(("PASS " if c else "FAIL ") + name, "" if c else str(detail)[:200])
    print(f"\n{passed}/{len(results)} passed · console errors={len(console_errors)} · page errors={len(page_errors)}")
    if console_errors:
        print("console:", console_errors[:5])
    if page_errors:
        print("pageerror:", page_errors[:5])
    with open(RESULT_FILE, "w", encoding="utf-8") as f:
        for name, c, detail in results:
            f.write(("PASS " if c else "FAIL ") + name + ("" if c else " " + str(detail)[:200]) + "\n")
        f.write(f"\n{passed}/{len(results)} passed · console errors={len(console_errors)} · page errors={len(page_errors)}\n")
    return 0 if passed == len(results) and not console_errors and not page_errors else 1


if __name__ == "__main__":
    sys.exit(main())
