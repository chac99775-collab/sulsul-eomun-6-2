# -*- coding: utf-8 -*-
"""한국어문회 6급Ⅱ 한자 복습 웹 앱 — 2차 독립 재검수 (빌드 코드를 거치지 않고 원천에서 직접 재계산).

원천 3종과 index.html에 심긴 데이터(DATA)를 하나씩 대조한다.
  1) 한국어문회 공식 배정한자표(xls)  — 글자·급수·대표음·대표훈음·부수·총획
  2) eomun_hanja.csv                    — 글자·급수·대표음·뜻(훈)·부수·총획
  3) 최종 통합 교재 모듈(data62.py)      — 225자 필드 전부(훈음·대표 낱말·뜻·부수 명칭·시험 포인트)
그리고 225문항 전부의 유형 균형·정답 번호 분포·복수 정답 0건·같은 훈(동훈) 선지 0건·
대표 낱말 빈칸 복수 정답 0건을 독립적으로 다시 계산한다.
결과는 audit_report.txt에 기록.
"""
import ast
import csv
import importlib.util
import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

GRADE_ORDER = ["8급", "7급Ⅱ", "7급", "6급Ⅱ"]
EXPECT = {"8급": 50, "7급Ⅱ": 50, "7급": 50, "6급Ⅱ": 75}
LEVEL_CODE = {"8급": "80", "7급Ⅱ": "72", "7급": "70", "6급Ⅱ": "62"}
CODE_GRADE = {v: k for k, v in LEVEL_CODE.items()}
TOTAL = 225
NEW_GRADE = "6급Ⅱ"
NEW_TOTAL = 75
UNIT_SIZE = 25
STATE_KEY = "sulsul_eomun_6_2_v1"
NOTICE = "※ 본 학습 자료는 한국어문회 공식 교재가 아닌 자체 제작 자료입니다."
KMONG_URL = "https://kmong.com/@%EC%88%A0%EC%88%A0%ED%92%80%EB%A6%AC%EB%8A%94%ED%95%9C%EC%9E%90"
BLOG_URL = "https://blog.naver.com/narcoticsh"
VIDEO_URL = "https://www.youtube.com/@sulsul_hanja"
XLS_PATH = os.path.join(ROOT, "downloads", "배정한자 전체 대표훈음 부수 음표 명기본(xls).xls")
CSV_PATH = os.path.join(ROOT, "work", "hanja_j2_j1_data", "raw", "eomun_hanja.csv")
SRC_PATH = os.path.join(ROOT, "work", "eomun6_2_build", "data62.py")
SRC_ATTR = "ENTRIES225"


def clean(tok):
    tok = tok.replace(":", "").strip()
    tok = re.sub(r"[\[(][^\])]*[\])]", "", tok)
    return re.sub(r"\s+", " ", tok).strip()


def official_forms(xh):
    """xls 대표훈음 문자열('쇠 금 | 성(姓) 김', '오를/오른(쪽) 우:') → [(훈, 음), ...]."""
    out = []
    for part in xh.split("|"):
        p = clean(part)
        if not p:
            continue
        toks = p.split(" ")
        eum = toks[-1]
        hunpart = " ".join(toks[:-1])
        for h in hunpart.split("/"):
            h = clean(h)
            if h:
                out.append((h, eum))
    return out


def load_src_module():
    spec = importlib.util.spec_from_file_location("audit_src_%s" % os.path.basename(HERE), SRC_PATH)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main():
    out = []

    def log(s=""):
        out.append(s)

    html = open(os.path.join(HERE, "index.html"), encoding="utf-8").read()
    m = re.search(r"const DATA = (\{.*?\});\n  const APP", html, re.S)
    assert m, "DATA JSON not found in index.html"
    data = json.loads(m.group(1))
    entries = data["entries"]
    units = data["units"]
    modes = data["modes"]
    grades = data["grades"]

    # ---------------- 원천 1: 공식 xls
    import xlrd
    wb = xlrd.open_workbook(XLS_PATH)
    sh = wb.sheet_by_name("배정한자")
    xl = {}
    for i in range(1, sh.nrows):
        lv = str(sh.cell_value(i, 1))
        if lv in LEVEL_CODE.values():
            r = [sh.cell_value(i, j) for j in range(sh.ncols)]
            xl[unicodedata.normalize("NFKC", str(r[2]).strip())] = {
                "eum": str(r[0]).strip(), "level": CODE_GRADE[lv], "hun": str(r[3]).strip(),
                "rad": str(r[4]).strip(), "str": int(r[5]), "tot": int(r[6]),
            }

    # ---------------- 원천 2: eomun_hanja.csv
    rows = list(csv.reader(open(CSV_PATH, encoding="utf-8")))
    csvmap = {}
    for r in rows[1:]:
        csvmap.setdefault(unicodedata.normalize("NFKC", r[2].strip()), []).append(r)

    # ---------------- 원천 3: 최종 통합 교재 모듈
    srcmod = load_src_module()
    src = {e["char"]: e for e in getattr(srcmod, SRC_ATTR)}
    pool = [tuple(x) for x in srcmod.all_word_pool()]

    log("■ 2차 독립 재검수 (공식 xls · eomun_hanja.csv · 최종 통합 교재 ↔ index.html 내장 데이터·%d문항 직접 대조)" % TOTAL)
    log("=" * 72)

    # 1) 급수별 자수
    cnt_app = Counter(e["g"] for e in entries.values())
    cnt_xls = Counter(v["level"] for v in xl.values() if v["level"] in LEVEL_CODE)
    log("[1] 급수별 자수")
    ok_cnt = True
    for g in GRADE_ORDER:
        same = cnt_app[g] == cnt_xls[g] == EXPECT[g]
        ok_cnt &= same
        log("  %-4s 공식 xls %3d · 앱 %3d · 기대 %3d  %s" % (g, cnt_xls[g], cnt_app[g], EXPECT[g], "OK" if same else "MISMATCH"))
    log("  전체 공식 %d자 · 앱 %d자 · 중복 0: %s" % (sum(cnt_xls.values()), len(entries), len(entries) == TOTAL))
    assert ok_cnt and len(entries) == TOTAL and sum(cnt_xls.values()) == TOTAL

    # 2) 공식 xls 대조: 글자·급수·부수·총획·대표음·대표훈음
    xls_bad = []
    title_variants = []
    eum_bad = []
    rad_compat = []
    for cid, e in entries.items():
        c = unicodedata.normalize("NFKC", e["c"])
        x = xl.get(c)
        if not x:
            xls_bad.append((cid, e["c"], "not in xls"))
            continue
        if x["level"] != e["g"]:
            xls_bad.append((cid, e["c"], "level", x["level"], e["g"]))
        if x["eum"] != e["eum"]:
            eum_bad.append((cid, e["c"], x["eum"], e["eum"]))
        if x["tot"] != e["st"]:
            xls_bad.append((cid, e["c"], "tot", x["tot"], e["st"]))
        if unicodedata.normalize("NFKC", x["rad"]) != unicodedata.normalize("NFKC", e["bu"]):
            xls_bad.append((cid, e["c"], "rad", x["rad"], e["bu"]))
        elif x["rad"] != e["bu"]:
            rad_compat.append((e["c"], x["rad"], e["bu"]))
        # 대표훈음: 제목의 대표 부분(괄호 병기 앞)을 '/'로 나눠 공식 대표훈음 형식과 대조
        primary = e["hf"].split(" (")[0].strip()
        p = clean(primary)
        toks = p.split(" ")
        forms = official_forms(x["hun"])
        if toks and toks[-1] == e["eum"]:
            mine = [(clean(h), e["eum"]) for h in " ".join(toks[:-1]).split("/") if clean(h)]
        else:
            mine = [(p, e["eum"])]
        if not mine or not all(mf in forms for mf in mine):
            title_variants.append((cid, e["c"], e["g"], e["hf"], x["hun"], forms))
    log("[2] 공식 xls(배정한자표) 대조 — %d자" % len(entries))
    log("  글자·급수·부수·총획 불일치: %d건 %s" % (len(xls_bad), xls_bad[:5]))
    log("  대표음(음) 불일치: %d건 %s" % (len(eum_bad), eum_bad[:5]))
    log("  대표훈음 — 공식 표기와 그대로 일치: %d자 / 교재 표시용 쉬운 풀이로 바꾼 글자: %d자" % (
        len(entries) - len(title_variants), len(title_variants)))
    for v in title_variants:
        log("    · %s(%s) 교재 표시 '%s' ↔ 공식 대표훈음 '%s' (음 '%s'는 일치)" % (
            v[1], v[2], v[3], v[4], entries[v[0]]["eum"]))
    if rad_compat:
        log("  부수 호환용 한자(U+2Fxx) 차이(같은 글자): %s" % ", ".join("%s xls=%s→앱=%s" % x for x in rad_compat))
    assert not xls_bad and not eum_bad

    # 3) eomun_hanja.csv 대조
    csv_miss, csv_eum, csv_rad, csv_tot, csv_hun = [], [], [], [], []
    for cid, e in entries.items():
        c = unicodedata.normalize("NFKC", e["c"])
        cand = [r for r in csvmap.get(c, []) if r[1] == e["g"]]
        if not cand:
            csv_miss.append((cid, e["c"], e["g"]))
            continue
        r = cand[0]
        if r[0].strip() != e["eum"]:
            csv_eum.append((e["c"], r[0], e["eum"]))
        if unicodedata.normalize("NFKC", r[4].strip()) != unicodedata.normalize("NFKC", e["bu"]):
            csv_rad.append((e["c"], r[4], e["bu"]))
        if int(r[6]) != e["st"]:
            csv_tot.append((e["c"], r[6], e["st"]))
        mean = ast.literal_eval(r[3])      # [[['집'], ['가']]] → [[훈들], [음들]]
        pair = mean[0]
        huns = [clean(x) for x in pair[0]]
        eums = [clean(x) for x in pair[1]]
        if clean(e["hun"]) not in huns or e["eum"] not in eums:
            csv_hun.append((e["c"], huns, e["hun"], eums, e["eum"]))
    log("[3] eomun_hanja.csv 대조 — %d자" % len(entries))
    log("  누락: %d건 · 대표음 불일치: %d건 · 부수 불일치: %d건 · 총획 불일치: %d건" % (
        len(csv_miss), len(csv_eum), len(csv_rad), len(csv_tot)))
    log("  훈(뜻) 불일치(교재 표시용 조정 포함): %d건 %s" % (
        len(csv_hun), [(x[0], x[1], x[2]) for x in csv_hun]))
    assert not csv_miss and not csv_eum and not csv_rad and not csv_tot
    assert all(x[0] in {v[1] for v in title_variants} for x in csv_hun), csv_hun  # 표시용 조정 3자와 동일

    # 4) 최종 통합 교재 모듈(data62) ↔ 앱 내장 데이터 100% 일치
    mism = []
    if set(src) != {e["c"] for e in entries.values()}:
        mism.append(("char set", len(src), len(entries)))
    for cid, e in entries.items():
        s = src.get(e["c"])
        if not s:
            mism.append((cid, e["c"], "missing in source"))
            continue
        sw = [[w["hanja"], w["reading"], w["meaning"]] for w in s["words"]]
        checks = [
            ("grade", e["g"], s["grade"]), ("seq", e["n"], s["seq"]), ("title", e["hf"], s["title"]),
            ("words", e["w"], sw), ("bu", e["bu"], s["radical"]), ("bh", e["bh"], s["radical_name"]),
            ("st", e["st"], s["total_strokes"]), ("ep", e["ep"], s["exam_point"]),
        ]
        for name, a, b in checks:
            if a != b:
                mism.append((cid, e["c"], name, a, b))
    log("[4] 최종 통합 교재(data62.py) ↔ 앱 내장 데이터 100%% 필드 대조: 불일치 %d건" % len(mism))
    assert not mism, mism[:5]

    # 5) 교재의 '대표 낱말 2개' — 225자 범위 낱말 풀과 함께
    log("[5] 대표 낱말 풀(225자 범위): %d개(중복 제거) · 앱 대표 낱말 %d개" % (
        len(pool), sum(len(e["w"]) for e in entries.values())))
    all_words = {h for h, r in pool}
    for e in entries.values():
        for h, r, _m in e["w"]:
            all_words.add(h)
    for e in entries.values():
        for h, r, _m in e["w"]:
            assert e["c"] in h and len(r.replace(" ", "")) == len(h), (e["c"], h, r)

    # 6) 회차 재계산
    order_g = {g: i for i, g in enumerate(GRADE_ORDER)}
    sorted_ids = sorted(entries, key=lambda cid: (order_g[entries[cid]["g"]], entries[cid]["n"]))
    assert sorted_ids == data["order"], "order mismatch"
    exp_units = []
    for g in GRADE_ORDER:
        ids = [cid for cid in sorted_ids if entries[cid]["g"] == g]
        for k in range(0, len(ids), UNIT_SIZE):
            chunk = ids[k:k + UNIT_SIZE]
            exp_units.append((g, chunk))
    assert len(exp_units) == len(units)
    for u, (g, chunk) in zip(units, exp_units):
        assert u["g"] == g and u["keys"] == chunk and len(u["q"]) == UNIT_SIZE, (u["id"], g)
        assert [q["c"] for q in u["q"]] == chunk
    keys = [k for u in units for k in u["keys"]]
    assert sorted(keys) == sorted(sorted_ids) and len(keys) == TOTAL
    log("[6] 회차 %d개 · %d자 누락 0 · 중복 0 · %d문항(1자 1문항) 확인" % (len(units), TOTAL, TOTAL))

    # 7) 모드
    new_units = [u["id"] for u in units if u["g"] == NEW_GRADE]
    assert modes["all"]["unitIds"] == [u["id"] for u in units]
    assert modes["new"]["unitIds"] == new_units and len(new_units) == NEW_TOTAL // UNIT_SIZE
    assert modes["all"]["chars"] == TOTAL and modes["all"]["q"] == TOTAL
    assert modes["new"]["chars"] == NEW_TOTAL and modes["new"]["q"] == NEW_TOTAL
    assert modes["new"]["grades"] == [NEW_GRADE] and modes["all"]["grades"] == GRADE_ORDER
    log("[7] 모드: 전체 = %d회차/%d자/%d문항 · 신습만 = %d회차/%d자/%d문항" % (
        len(units), TOTAL, TOTAL, len(new_units), NEW_TOTAL, NEW_TOTAL))

    # 8) 225문항 전수 독립 재계산
    by_char = {e["c"]: (cid, e) for cid, e in entries.items()}
    qs = [(u, q) for u in units for q in u["q"]]
    type_cnt = Counter()
    idx_cnt = Counter()
    new_idx = Counter()
    new_type = Counter()
    unit_idx = defaultdict(Counter)
    type_idx = defaultdict(Counter)
    new_ids = {k for u in units if u["id"] in new_units for k in u["keys"]}
    bad = []
    same_hun = 0
    for u, q in qs:
        cid = q["c"]
        e = entries[cid]
        k, o, a = q["k"], q["o"], q["a"]
        type_cnt[k] += 1
        idx_cnt[a] += 1
        unit_idx[u["id"]][a] += 1
        type_idx[k][a] += 1
        if cid in new_ids:
            new_idx[a] += 1
            new_type[k] += 1
        expect = e["hf"] if k == "h" else e["c"]
        if len(o) != 4 or len(set(o)) != 4 or not (0 <= a <= 3) or o[a] != expect:
            bad.append(("answer/options", cid, k, o, a))
            continue
        # 복수 정답: 모든 선지를 독립적으로 채점
        correct_n = 0
        for oi, opt in enumerate(o):
            if k == "h":
                if opt == e["hf"]:
                    correct_n += 1
                elif opt in by_char and by_char[opt][1]["hun"] == e["hun"]:
                    correct_n += 1
                    same_hun += 1
                elif opt in e.get("alts", []):
                    correct_n += 1
            elif k == "m":
                if opt in by_char:
                    de = by_char[opt][1]
                    if de["hf"] == e["hf"]:
                        correct_n += 1
                    elif de["hun"] == e["hun"]:
                        correct_n += 1
                        same_hun += 1
                    elif e["hf"] in de.get("alts", []) or de["hf"] in e.get("alts", []):
                        correct_n += 1
                else:
                    correct_n += 1
            else:
                if opt == e["c"]:
                    correct_n += 1
                    continue
                if opt in by_char:
                    de = by_char[opt][1]
                    if de["hf"] == e["hf"]:
                        correct_n += 1
                    nw = q["wd"].replace("□", opt, 1)
                    if nw in all_words:
                        correct_n += 1
                else:
                    correct_n += 1
        if correct_n != 1:
            bad.append(("multi-answer", cid, k, o, correct_n))
        if k == "h" and o.count(e["hf"]) != 1:
            bad.append(("same-hun-eum", cid, o))
        if k == "w":
            wd, wr, wf = q["wd"], q["wr"], q["wf"]
            if wd.count("□") != 1 or wf != wd.replace("□", e["c"], 1) or [wf, wr] not in [[w[0], w[1]] for w in e["w"]] \
                    or wf.count(e["c"]) != 1:
                bad.append(("word", cid, wd, wr, wf, e["w"]))
    log("[8] %d문항 독립 재계산 — 복수 정답 0건 · 같은 훈(동훈) 선지 %d건 · 기타 불일치 %d건" % (
        len(qs), same_hun, len(bad)))
    assert not bad, bad[:8]
    assert same_hun == 0
    assert max(type_cnt.values()) - min(type_cnt.values()) <= 1, type_cnt
    assert max(new_type.values()) - min(new_type.values()) <= 1, new_type
    assert max(idx_cnt.values()) - min(idx_cnt.values()) <= 1, idx_cnt
    assert max(new_idx.values()) - min(new_idx.values()) <= 1, new_idx
    for t, c in type_idx.items():
        assert max(c.values()) - min(c.values()) <= 1, (t, c)
    for uid, c in unit_idx.items():
        assert max(c.values()) - min(c.values()) <= 1, (uid, c)
    log("[9] 유형: 한자→훈음 %d · 훈음→한자 %d · 대표 낱말 빈칸 %d · 신습 모드 %d/%d/%d" % (
        type_cnt["h"], type_cnt["m"], type_cnt["w"], new_type["h"], new_type["m"], new_type["w"]))
    log("    정답 번호 전체 ①%d ②%d ③%d ④%d · 신습 ①%d ②%d ③%d ④%d · 회차별 최대-최소 차이 %d" % (
        idx_cnt[0], idx_cnt[1], idx_cnt[2], idx_cnt[3],
        new_idx[0], new_idx[1], new_idx[2], new_idx[3],
        max(max(c.values()) - min(c.values()) for c in unit_idx.values())))

    # 9) 단일 파일·링크·고지·저장소 키
    ext = re.findall(r'(?:src|href)\s*=\s*["\']((?:https?:)?//[^"\']*)["\']', html)
    urls = re.findall(r'https?://[^\s"\'<>)]+', html)
    assert urls == [BLOG_URL, VIDEO_URL, KMONG_URL], urls
    assert not ext, ext
    assert html.count(NOTICE) == 1
    assert ("const STATE_KEY = '%s';" % STATE_KEY) in html
    html_no_urls = html.replace(VIDEO_URL, "").replace(BLOG_URL, "").replace(KMONG_URL, "")
    keys = set(re.findall(r"sulsul_[a-z0-9_]+", html_no_urls))
    assert keys == {STATE_KEY}, keys
    log("[10] 외부 링크 3곳(블로그·유튜브·크몽 퍼센트 인코딩)만 · 외부 리소스 0건 · 자체 제작(비공식) 고지 1곳 · 저장소 키 %s 단일" % STATE_KEY)
    log("[11] index.html %.1f KB (단일 HTML)" % (len(html.encode("utf-8")) / 1024))

    # 눈 검수용 샘플 (급수별 1문항)
    log("")
    log("■ 눈 검수용 샘플 (급수별 1문항씩)")
    seen_g = set()
    for u, q in qs:
        e = entries[q["c"]]
        if e["g"] in seen_g:
            continue
        seen_g.add(e["g"])
        opts = " / ".join(("→" if i == q["a"] else "") + x for i, x in enumerate(q["o"]))
        if q["k"] == "h":
            stem = "‘%s’의 훈음은?" % e["c"]
        elif q["k"] == "m":
            stem = "훈음 ‘%s’ → 한자는?" % e["hf"]
        else:
            stem = "%s (%s) 빈칸의 한자는?" % (q["wd"], q["wr"])
        log("  [%s] %s  |  %s" % (e["g"], stem, opts))

    log("")
    log("결과: PASS (2차 독립 재검수 전 항목 통과)")
    text = "\n".join(out) + "\n"
    open(os.path.join(HERE, "audit_report.txt"), "w", encoding="utf-8").write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
