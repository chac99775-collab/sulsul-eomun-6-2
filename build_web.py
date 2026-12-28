# -*- coding: utf-8 -*-
"""한국어문회 6급Ⅱ 한자 복습 퀴즈 — 독립 웹페이지(GitHub Pages) 생성기.

`eomun_data.load_entries()`로 최종 통합 교재(work/eomun6_2_build/data62.py)의
6급Ⅱ 225자(8급 50 + 7급Ⅱ 50 + 7급 50 + 6급Ⅱ 신습 75)를 읽어
  - `전체(225자)`(4개 급수 · 9회차) / `신습만(75자)`(6급Ⅱ · 3회차) 두 모드의 회차(unit)
    · 회차 = 25자씩 (모든 급수가 25의 배수 → 급수 경계와 회차 경계가 정확히 맞는다)
  - 회차마다 한자 1자당 1문항(225문항) 4지선다 퀴즈
    · 한자 → 훈음 (h) / 훈음 → 한자 (m) / 대표 낱말 빈칸 (w) 세 유형을 75문항씩 균등 배치
    · 정답 번호(①②③④)는 전체·모드·유형·회차 안에서 고르게 배치
  - 선지: 같은 음(동음) → 모양 비슷 → 같은 급수·같은 부수 → 같은 급수 → 전체 순으로 뽑고,
    같은 훈음(동훈·동음) 한자와 같은 훈(동훈) 한자는 절대 넣지 않으며, 대표 낱말 빈칸은
    다른 글자를 넣었을 때 실제 낱말이 되는 선지(225자 범위 낱말 풀 기준)를 자동 제외한다.
`web_src.html` 템플릿에 데이터를 심어 `web_eomun_6_2/index.html` 한 파일로 내보낸다.

실행:  python3 web_eomun_6_2/build_web.py
"""
import json
import os
import random
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
ROOT = os.path.dirname(HERE)
if os.path.join(ROOT, "hanja_review_book") not in sys.path:
    sys.path.insert(0, os.path.join(ROOT, "hanja_review_book"))

import eomun_data  # noqa: E402
import data as book_data  # noqa: E402  (SIMILAR_MAP: 모양이 비슷한 한자)

# 홈 하단 2단 링크 표준 레이아웃
BLOG_URL = "https://blog.naver.com/narcoticsh"
BLOG_LABEL = "📖 PDF 학습 자료실"
VIDEO_URL = "https://www.youtube.com/@sulsul_hanja"
VIDEO_LABEL = "▶ 영상 보기"
# 크몽 주소는 한글 깨짐 방지를 위해 퍼센트 인코딩 주소를 그대로 유지한다.
KMONG_URL = "https://kmong.com/@%EC%88%A0%EC%88%A0%ED%92%80%EB%A6%AC%EB%8A%94%ED%95%9C%EC%9E%90"
KMONG_LABEL = "🛒 PDF 교재 구매"

STATE_KEY = "sulsul_eomun_6_2_v1"
PAGE_TITLE = "한국어문회 6급Ⅱ 한자 · 복습 퀴즈"
META_DESC = "한국어문회 6급Ⅱ 한자 복습 퀴즈 — 신습 75자(누적 225자) · 훈음 맞히기 · 한자 맞히기 · 대표 낱말 빈칸"
HERO_MAIN = "6급Ⅱ 한자"
DISCLAIMER = "※ 본 학습 자료는 한국어문회 공식 교재가 아닌 자체 제작 자료입니다."
BRAND = "엄마표 학습 자료실 · 술술 풀리는 한자"

GRADE_ORDER = eomun_data.GRADE_ORDER
GRADE_SLUG = eomun_data.GRADE_SLUG
GRADE_COUNTS = eomun_data.GRADE_EXPECTED
NEW_GRADE = eomun_data.NEW_GRADE
TOTAL_EXPECTED = eomun_data.TOTAL_EXPECTED
NEW_EXPECTED = eomun_data.NEW_EXPECTED

UNIT_SIZE = 25          # 25자씩 회차로 나눈다 (50자 급수 2회차 · 75자 급수 3회차)
TYPE_CYCLE = ("h", "m", "w")   # 한자→훈음 / 훈음→한자 / 대표 낱말 빈칸
SEED = "sulsul-eomun-6-2-20261228"


# ------------------------------------------------------------------ 회차
def build_units(entries):
    by_grade = {g: [e for e in entries if e["g"] == g] for g in GRADE_ORDER}
    units = []
    for g in GRADE_ORDER:
        lst = by_grade[g]
        assert len(lst) % UNIT_SIZE == 0, (g, len(lst))
        chunks = [lst[i:i + UNIT_SIZE] for i in range(0, len(lst), UNIT_SIZE)]
        for k, chunk in enumerate(chunks, 1):
            units.append({
                "id": "%s-r%d" % (GRADE_SLUG[g], k),
                "g": g, "slug": GRADE_SLUG[g], "k": k, "rounds": len(chunks),
                "label": "%s %d회차" % (g, k),
                "sub": "%d~%d번 · %d자" % (chunk[0]["n"], chunk[-1]["n"], len(chunk)),
                "keys": [e["id"] for e in chunk],
            })
    return units


# ------------------------------------------------------------------ 퀴즈
def _shuffled(rng, seq):
    out = list(seq)
    rng.shuffle(out)
    return out


def build_questions(entries, units, word_pool):
    by_id = {e["id"]: e for e in entries}
    by_char = {e["c"]: e for e in entries}
    unit_of = {}
    for u in units:
        for k in u["keys"]:
            unit_of[k] = u["id"]

    # 225자 범위 낱말 풀(복수 정답 검사용) — 대표 낱말 + 교재의 범위 낱말 풀 전체
    all_words = {h for h, r in word_pool}
    for e in entries:
        for h, r, m in e["w"]:
            all_words.add(h)

    eum_groups = defaultdict(list)
    grade_groups = defaultdict(list)
    grade_bu_groups = defaultdict(list)
    for e in entries:
        eum_groups[e["eum"]].append(e)
        grade_groups[e["g"]].append(e)
        grade_bu_groups[(e["g"], e["bu"])].append(e)

    similar_map = book_data.SIMILAR_MAP

    def make_question(e, k, rng):
        """한자 1자에 대한 4지선다 문항 하나(선지 순서·정답 번호 제외)."""
        blank = None
        if k == "w":
            # 대표 낱말 2개 중 목표 한자가 한 번만 들어 있는 낱말을 골라 빈칸(□)으로 바꾼다.
            # (예: 日의 日曜日처럼 같은 글자가 두 번 든 낱말은 빈칸 후보에서 제외)
            choices = [w for w in e["w"] if w[0].count(e["c"]) == 1]
            assert choices, (e["c"], e["w"])
            w_hanja, w_reading, _m = _shuffled(rng, choices)[0]
            pos = w_hanja.index(e["c"])
            blank = {
                "h": w_hanja[:pos] + "□" + w_hanja[pos + 1:],
                "r": w_reading,
                "f": w_hanja,
            }
            assert len(blank["h"]) == len(w_hanja)

        def valid(d):
            if d["id"] == e["id"]:
                return False
            if d["hf"] == e["hf"]:          # 같은 훈음 = 또 하나의 정답 → 절대 제외
                return False
            if k in ("h", "m") and d["hun"] == e["hun"]:   # 같은 훈(동훈)도 제외
                return False
            if k == "h" and (d["hf"] in e["alts"] or e["hf"] in d["alts"]):
                return False
            if k == "m" and (e["hf"] in d["alts"] or d["hf"] in e["alts"]):
                return False
            if k == "w":
                if d["c"] in blank["f"]:    # 낱말 안의 다른 글자(예: 學을 빼고 學을 또 넣기) 제외
                    return False
                wrong_word = blank["h"].replace("□", d["c"], 1)
                if wrong_word in all_words:  # 다른 글자로도 실제 낱말이 되면 복수 정답 → 제외
                    return False
            return True

        # 그럴듯한 선지 우선순위: 같은 음 → (한자 고르기) 모양 비슷 → 같은 급수·같은 부수
        #                          → 같은 급수 → 전체(누적 풀)
        tiers = []
        tiers.append(_shuffled(rng, eum_groups[e["eum"]]))
        if k in ("m", "w"):
            sim_chars = similar_map.get(e["c"], set())
            sim = [x for x in entries if x["c"] in sim_chars]
            tiers.append(_shuffled(rng, sim))
        tiers.append(_shuffled(rng, grade_bu_groups[(e["g"], e["bu"])]))
        tiers.append(_shuffled(rng, grade_groups[e["g"]]))
        tiers.append(_shuffled(rng, entries))

        picked = []
        picked_ids = set()
        for tier in tiers:
            for d in tier:
                if len(picked) >= 3:
                    break
                if d["id"] in picked_ids or not valid(d):
                    continue
                picked.append(d)
                picked_ids.add(d["id"])
            if len(picked) >= 3:
                break
        assert len(picked) == 3, (e["id"], k)

        if k == "h":   # 한자 → 훈음: 선지는 훈음 문자열
            correct_text = e["hf"]
            distractor_texts = [d["hf"] for d in picked]
        else:          # 훈음 → 한자 / 대표 낱말 빈칸: 선지는 한자 글자
            correct_text = e["c"]
            distractor_texts = [d["c"] for d in picked]

        opts = distractor_texts + [correct_text]
        assert len(set(opts)) == 4, (e["id"], opts)

        q = {"k": k, "c": e["id"], "o": opts, "correct_text": correct_text}
        if blank is not None:
            q["wd"] = blank["h"]
            q["wr"] = blank["r"]
            q["wf"] = blank["f"]
        return q

    questions = []
    for idx, e in enumerate(entries):
        k = TYPE_CYCLE[idx % 3]
        rng = random.Random("%s|%s" % (SEED, e["id"]))
        q = make_question(e, k, rng)
        q["u"] = unit_of[e["id"]]
        q["i"] = idx  # 누적 순서
        questions.append(q)

    # ---- 정답 번호(①②③④) 고르게 배치 ---------------------------------
    # 회차 우선 → 유형 → 전체 순으로 가장 적게 나온 번호를 고른다.
    # (225 = 4×56+1, 300 = 4×75 → 전체·모드(75자)·유형·회차 모두 최대-최소 차이 1 이하)
    gcount = [0, 0, 0, 0]
    ucount = defaultdict(lambda: [0, 0, 0, 0])
    tcount = defaultdict(lambda: [0, 0, 0, 0])

    def assign():
        for q in questions:
            u, t = q["u"], q["k"]
            p = sorted(range(4), key=lambda x: (ucount[u][x], tcount[t][x], gcount[x], x))[0]
            q["a"] = p
            gcount[p] += 1
            ucount[u][p] += 1
            tcount[t][p] += 1

    assign()

    # ---- 문항을 회차별로 묶는다 (정답 번호 순서에 맞춰 선지 재배열) ----
    q_by_unit = defaultdict(list)
    for q in questions:
        q_by_unit[q["u"]].append(q)
    unit_q = {}
    for u in units:
        out = []
        for q in q_by_unit[u["id"]]:
            opts = [o for o in q["o"] if o != q["correct_text"]]
            assert len(opts) == 3
            final = opts[: q["a"]] + [q["correct_text"]] + opts[q["a"]:]
            assert len(final) == 4 and final[q["a"]] == q["correct_text"]
            item = {"k": q["k"], "c": q["c"], "o": final, "a": q["a"]}
            if "wd" in q:
                item["wd"], item["wr"], item["wf"] = q["wd"], q["wr"], q["wf"]
            out.append(item)
        unit_q[u["id"]] = out

    return questions, unit_q


# ------------------------------------------------------------------ 데이터 묶음
def build_modes(units):
    new_unit_ids = [u["id"] for u in units if u["g"] == NEW_GRADE]
    all_unit_ids = [u["id"] for u in units]
    return {
        "all": {
            "key": "all", "label": "전체 (%d자)" % TOTAL_EXPECTED,
            "sub": "%d회차 · %d문항" % (len(all_unit_ids), TOTAL_EXPECTED),
            "countLabel": "%d자" % TOTAL_EXPECTED, "chars": TOTAL_EXPECTED, "q": TOTAL_EXPECTED,
            "unitIds": all_unit_ids, "rounds": len(all_unit_ids), "grades": list(GRADE_ORDER),
            "heroSub": "8급~%s 누적 %d자 · %d회차로 완주" % (NEW_GRADE, TOTAL_EXPECTED, len(all_unit_ids)),
            "eyebrow": "한국어문회 · %s 전체 %d자" % (NEW_GRADE, TOTAL_EXPECTED),
        },
        "new": {
            "key": "new", "label": "신습만 (%d자)" % NEW_EXPECTED,
            "sub": "%d회차 · %d문항" % (len(new_unit_ids), NEW_EXPECTED),
            "countLabel": "%d자" % NEW_EXPECTED, "chars": NEW_EXPECTED, "q": NEW_EXPECTED,
            "unitIds": new_unit_ids, "rounds": len(new_unit_ids), "grades": [NEW_GRADE],
            "heroSub": "%s 신습 %d자 · %d회차로 완주" % (NEW_GRADE, NEW_EXPECTED, len(new_unit_ids)),
            "eyebrow": "한국어문회 · %s 신습 %d자" % (NEW_GRADE, NEW_EXPECTED),
        },
    }


def build_data():
    entries, word_pool = eomun_data.load_entries()
    units = build_units(entries)
    questions, unit_q = build_questions(entries, units, word_pool)

    by_id = {e["id"]: e for e in entries}
    ent_out = {}
    for e in entries:
        d = {
            "c": e["c"], "g": e["g"], "n": e["n"], "hf": e["hf"],
            "hun": e["hun"], "eum": e["eum"], "alts": e["alts"],
            "w": e["w"], "bu": e["bu"], "bh": e["bh"], "st": e["st"], "ep": e["ep"],
        }
        ent_out[e["id"]] = d

    units_out = []
    for u in units:
        units_out.append({
            "id": u["id"], "g": u["g"], "slug": u["slug"], "k": u["k"], "rounds": u["rounds"],
            "label": u["label"], "sub": u["sub"], "keys": u["keys"], "q": unit_q[u["id"]],
        })

    grades_out = []
    for g in GRADE_ORDER:
        gu = [u for u in units if u["g"] == g]
        grades_out.append({
            "g": g, "slug": GRADE_SLUG[g], "n": GRADE_COUNTS[g],
            "rounds": len(gu), "from": by_id[gu[0]["keys"][0]]["n"],
            "to": by_id[gu[-1]["keys"][-1]]["n"],
            "unit_ids": [u["id"] for u in gu],
        })

    data = {
        "app": {
            "grade": NEW_GRADE, "heroMain": HERO_MAIN,
            "total": TOTAL_EXPECTED, "new": NEW_EXPECTED,
            "brand": BRAND, "disclaimer": DISCLAIMER,
        },
        "grades": grades_out,
        "order": [e["id"] for e in entries],
        "entries": ent_out,
        "units": units_out,
        "modes": build_modes(units),
    }
    return data, questions, word_pool, entries


# ------------------------------------------------------------------ 검증
def verify(data, questions, word_pool, src_entries):
    entries = data["entries"]
    src = {e["id"]: e for e in src_entries}
    assert set(src) == set(entries)
    for cid, e in entries.items():
        s = src[cid]
        for f in ("c", "g", "n", "hf", "hun", "eum", "alts", "w", "bu", "bh", "st", "ep"):
            assert e[f] == s[f], (cid, f)
    order = data["order"]
    units = data["units"]
    modes = data["modes"]
    report = {}

    # 1) 급수별 자수 / 전체 자수
    counts = {g["g"]: g["n"] for g in data["grades"]}
    assert counts == GRADE_COUNTS, counts
    assert sum(counts.values()) == TOTAL_EXPECTED and len(entries) == TOTAL_EXPECTED and len(order) == TOTAL_EXPECTED
    assert len(set(order)) == TOTAL_EXPECTED and set(order) == set(entries)
    assert all(e["c"] for e in entries.values())
    assert len({e["c"] for e in entries.values()}) == TOTAL_EXPECTED, "한자 중복"
    assert len({e["hf"] for e in entries.values()}) == TOTAL_EXPECTED, "훈음 중복"
    report["grade_counts"] = counts
    report["total"] = sum(counts.values())

    # 2) 회차: 전체 자를 한 번씩, 빠뜨림·중복 없이
    seen = []
    for u in units:
        for k in u["keys"]:
            seen.append(k)
        assert len(u["q"]) == len(u["keys"]), (u["id"], len(u["q"]), len(u["keys"]))
    assert sorted(seen) == sorted(order) and len(seen) == TOTAL_EXPECTED, "회차 누락/중복"
    assert len(units) == TOTAL_EXPECTED // UNIT_SIZE
    new_units = [u for u in units if u["g"] == NEW_GRADE]
    assert [u["id"] for u in new_units] == ["%s-r%d" % (GRADE_SLUG[NEW_GRADE], i) for i in range(1, 4)]
    assert sum(len(u["keys"]) for u in new_units) == NEW_EXPECTED
    assert [u["id"] for u in units if u["g"] != NEW_GRADE] == [
        u["id"] for u in units if u["g"] != NEW_GRADE]
    report["units"] = [(u["id"], len(u["keys"])) for u in units]

    # 3) 모드
    assert modes["all"]["unitIds"] == [u["id"] for u in units]
    assert modes["all"]["chars"] == TOTAL_EXPECTED and modes["all"]["q"] == TOTAL_EXPECTED
    assert modes["new"]["unitIds"] == [u["id"] for u in new_units]
    assert modes["new"]["chars"] == NEW_EXPECTED and modes["new"]["q"] == NEW_EXPECTED
    assert modes["new"]["grades"] == [NEW_GRADE] and modes["all"]["grades"] == list(GRADE_ORDER)
    assert modes["all"]["rounds"] == len(units) and modes["new"]["rounds"] == len(new_units)

    # 4) 문항: 한자 1자당 1문항, 중복/누락 없음
    all_words = {h for h, r in word_pool}
    for e in entries.values():
        for h, r, m in e["w"]:
            all_words.add(h)
    by_id = {e["c"]: (cid, e) for cid, e in src.items()}
    qs = []
    for u in units:
        for q in u["q"]:
            qs.append((u["id"], q))
    assert len(qs) == TOTAL_EXPECTED
    assert len({q["c"] for _, q in qs}) == TOTAL_EXPECTED and {q["c"] for _, q in qs} == set(entries)
    report["questions"] = len(qs)

    type_counts = {"h": 0, "m": 0, "w": 0}
    idx_counts = [0, 0, 0, 0]
    mode_idx = {"all": [0, 0, 0, 0], "new": [0, 0, 0, 0]}
    type_idx = {"h": [0, 0, 0, 0], "m": [0, 0, 0, 0], "w": [0, 0, 0, 0]}
    new_types = {"h": 0, "m": 0, "w": 0}
    unit_idx = {}
    new_unit_ids = set(modes["new"]["unitIds"])
    new_char_ids = {k for u in units if u["id"] in new_unit_ids for k in u["keys"]}
    problems = []
    same_hun_cnt = 0

    for uid, q in qs:
        cid = q["c"]
        e = src[cid]
        k = q["k"]
        opts = q["o"]
        a = q["a"]
        type_counts[k] += 1
        idx_counts[a] += 1
        type_idx[k][a] += 1
        unit_idx.setdefault(uid, [0, 0, 0, 0])[a] += 1
        mode_idx["all"][a] += 1
        if cid in new_char_ids:
            mode_idx["new"][a] += 1
            new_types[k] += 1
        if not (len(opts) == 4 and len(set(opts)) == 4 and 0 <= a <= 3):
            problems.append(("options", uid, cid, opts, a))
            continue
        if opts[a] != (e["hf"] if k == "h" else e["c"]):
            problems.append(("answer", uid, cid, k, opts[a]))
            continue

        # 복수 정답 검증: 나머지 선지 중에서도 정답이 되는 것이 하나라도 있으면 탈락
        extra = 0
        for i, o in enumerate(opts):
            if i == a:
                continue
            if k == "h":
                # 선지(훈음 문자열)가 목표 한자와 같은 훈음이면 정답이 둘 → 탈락
                if o == e["hf"]:
                    extra += 1
                if o in by_id and by_id[o][1]["hun"] == e["hun"]:
                    same_hun_cnt += 1
                    extra += 1
                if o in e["alts"]:
                    extra += 1
            elif k == "m":
                if o in by_id:
                    de = by_id[o][1]
                    if de["hf"] == e["hf"]:
                        extra += 1
                    if de["hun"] == e["hun"]:
                        same_hun_cnt += 1
                        extra += 1
                    if e["hf"] in de["alts"] or de["hf"] in e["alts"]:
                        extra += 1
                else:
                    extra += 1
            else:  # w
                if o == e["c"]:
                    extra += 1
                    continue
                if o in by_id:
                    de = by_id[o][1]
                    if de["hf"] == e["hf"]:
                        extra += 1
                    nw = q["wd"].replace("□", o, 1)
                    if nw in all_words:
                        extra += 1
                else:
                    extra += 1
        if extra:
            problems.append(("multi-answer", uid, cid, k, opts))
        # 동훈·동음(같은 훈음) 선지 금지 — 목표와 같은 훈음 문자열이 다른 자리에 있으면 탈락
        if k == "h" and opts.count(e["hf"]) != 1:
            problems.append(("same-hun-eum", uid, cid, opts))
        # 대표 낱말 빈칸: 빈칸 위치·독음 확인
        if k == "w":
            if (q["wd"].count("□") != 1 or e["c"] not in q["wf"] or len(q["wd"]) != len(q["wf"])
                    or q["wf"].count(e["c"]) != 1):
                problems.append(("word", uid, cid, q.get("wd"), q.get("wf")))
            elif q["wd"].replace("□", e["c"], 1) != q["wf"]:
                problems.append(("word-char", uid, cid, q["wf"]))
            elif [q["wf"], q["wr"]] not in [[w[0], w[1]] for w in e["w"]]:
                problems.append(("word-src", uid, cid, q["wf"], q["wr"]))

    assert not problems, problems[:10]

    # 5) 유형 균형: 전체 75/75/75(6급Ⅱ) · 신습 모드 25/25/25
    assert sum(type_counts.values()) == TOTAL_EXPECTED
    assert max(type_counts.values()) - min(type_counts.values()) <= 1, type_counts
    assert max(new_types.values()) - min(new_types.values()) <= 1, new_types
    assert sum(new_types.values()) == NEW_EXPECTED

    # 6) 정답 번호 균형: 전체·모드·유형별·회차별 모두 최대-최소 차이 ≤ 1
    assert max(idx_counts) - min(idx_counts) <= 1, idx_counts
    assert max(mode_idx["new"]) - min(mode_idx["new"]) <= 1, mode_idx
    assert max(mode_idx["all"]) - min(mode_idx["all"]) <= 1, mode_idx
    for t, c in type_idx.items():
        assert max(c) - min(c) <= 1, (t, c)
    for uid, c in unit_idx.items():
        assert max(c) - min(c) <= 1, (uid, c)

    report["type_counts"] = type_counts
    report["new_type_counts"] = new_types
    report["answer_index_counts"] = idx_counts
    report["mode_answer_index_counts"] = mode_idx
    report["type_answer_index_counts"] = type_idx
    report["unit_answer_index_counts"] = unit_idx
    report["mode_units"] = {k: len(v["unitIds"]) for k, v in modes.items()}
    report["new_mode_share"] = (NEW_EXPECTED, TOTAL_EXPECTED - NEW_EXPECTED)
    report["same_hun_distractors"] = same_hun_cnt
    return report


# ------------------------------------------------------------------ 메인
def main():
    data, questions, word_pool, src_entries = build_data()
    report = verify(data, questions, word_pool, src_entries)

    data_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    data_json = data_json.replace("</", "<\\/")

    src_path = os.path.join(HERE, "web_src.html")
    with open(src_path, "r", encoding="utf-8") as f:
        html = f.read()
    placeholders = {
        "__PAGE_TITLE__": PAGE_TITLE,
        "__META_DESC__": META_DESC,
        "__STATE_KEY__": STATE_KEY,
        "__BLOG_URL__": BLOG_URL,
        "__VIDEO_URL__": VIDEO_URL,
        "__KMONG_URL__": KMONG_URL,
    }
    for ph, val in placeholders.items():
        assert html.count(ph) == 1, (ph, html.count(ph))
        html = html.replace(ph, val)
    assert html.count("__DATA_JSON__") == 1
    html = html.replace("__DATA_JSON__", data_json)
    for ph in list(placeholders.keys()) + ["__DATA_JSON__"]:
        assert ph not in html, ph

    # 외부 링크/리소스는 홈 하단 2단 링크(블로그·유튜브·크몽)만 허용한다.
    ext = re.findall(r'(?:src|href)\s*=\s*["\']((?:https?:)?//[^"\']*)["\']', html)
    bad = [u for u in ext if u not in (BLOG_URL, VIDEO_URL, KMONG_URL)]
    assert not bad, bad
    urls = re.findall(r'https?://[^\s"\'<>)]+', html)
    assert urls == [BLOG_URL, VIDEO_URL, KMONG_URL], urls
    assert html.count(KMONG_URL) == 1 and html.count(BLOG_URL) == 1 and html.count(VIDEO_URL) == 1
    assert KMONG_URL == "https://kmong.com/@%EC%88%A0%EC%88%A0%ED%92%80%EB%A6%AC%EB%8A%94%ED%95%9C%EC%9E%90"
    assert BLOG_LABEL in html and VIDEO_LABEL in html and KMONG_LABEL in html
    assert ("href=\"' + BLOG_URL + '\" target=\"_blank\" rel=\"noopener noreferrer\">" + BLOG_LABEL) in html, "블로그 버튼 문구/속성 불일치"
    assert ("href=\"' + VIDEO_URL + '\" target=\"_blank\" rel=\"noopener noreferrer\">" + VIDEO_LABEL) in html, "영상 버튼 문구/속성 불일치"
    assert ("id=\"kmong-link\"" in html) and ('rel="noopener noreferrer">' + KMONG_LABEL) in html, "크몽 버튼 문구/속성 불일치"
    assert ("const BLOG_URL = '" + BLOG_URL + "';") in html, "BLOG_URL 상수 불일치"
    assert ("const VIDEO_URL = '" + VIDEO_URL + "';") in html, "VIDEO_URL 상수 불일치"
    assert ("const KMONG_URL = '" + KMONG_URL + "';") in html, "KMONG_URL 상수 불일치"
    assert ("const STATE_KEY = '" + STATE_KEY + "';") in html, "STATE_KEY 불일치"
    assert html.count(DISCLAIMER) == 1, html.count(DISCLAIMER)
    assert ("<title>" + PAGE_TITLE + "</title>") in html
    assert ('content="' + META_DESC + '"') in html

    # 저장소 키는 이 앱 것 하나만 (URL 안의 유튜브 핸들 @sulsul_hanja 는 제외)
    html_no_urls = html.replace(VIDEO_URL, "").replace(BLOG_URL, "").replace(KMONG_URL, "")
    keys = set(re.findall(r"sulsul_[a-z0-9_]+", html_no_urls))
    assert keys == {STATE_KEY}, keys

    out_path = os.path.join(HERE, "index.html")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)

    # 검수 요약 파일
    lines = []
    lines.append("한국어문회 6급Ⅱ 한자 복습 웹 앱 — 빌드·데이터 무결성 검증")
    lines.append("=" * 62)
    lines.append("[급수별 자수]")
    for g in GRADE_ORDER:
        lines.append("  %-4s %3d자" % (g, report["grade_counts"][g]))
    lines.append("  전체 %d자 (8급~6급Ⅱ 누적, 중복 0 · 훈음 0)" % report["total"])
    lines.append("")
    lines.append("[모드]")
    for k, v in data["modes"].items():
        lines.append("  %s: %s — %d자 / %d회차 / %d문항 · 보기 급수 %s" % (
            k, v["label"], v["chars"], v["rounds"], v["q"], ", ".join(v["grades"])))
    lines.append("")
    lines.append("[회차 구성]")
    for u in data["units"]:
        lines.append("  %-7s %-10s %-16s %2d자  문항 %2d" % (
            u["id"], u["label"], u["sub"], len(u["keys"]), len(u["q"])))
    lines.append("")
    lines.append("[문항 유형] 한자→훈음 %d · 훈음→한자 %d · 대표 낱말 빈칸 %d (전체 %d)" % (
        report["type_counts"]["h"], report["type_counts"]["m"], report["type_counts"]["w"], report["questions"]))
    lines.append("  신습 %d자 모드: 한자→훈음 %d · 훈음→한자 %d · 대표 낱말 빈칸 %d" % (
        NEW_EXPECTED, report["new_type_counts"]["h"], report["new_type_counts"]["m"], report["new_type_counts"]["w"]))
    lines.append("")
    lines.append("[정답 번호 분포]")
    lines.append("  전체 %d문항: ①%d ②%d ③%d ④%d" % ((report["questions"],) + tuple(report["answer_index_counts"])))
    lines.append("  전체 모드 %d문항: ①%d ②%d ③%d ④%d" % (
        (TOTAL_EXPECTED,) + tuple(report["mode_answer_index_counts"]["all"])))
    lines.append("  신습만 %d문항: ①%d ②%d ③%d ④%d" % (
        (NEW_EXPECTED,) + tuple(report["mode_answer_index_counts"]["new"])))
    for t, name in (("h", "한자→훈음"), ("m", "훈음→한자"), ("w", "대표 낱말 빈칸")):
        c = report["type_answer_index_counts"][t]
        lines.append("  %s %d문항: ①%d ②%d ③%d ④%d" % ((name, sum(c)) + tuple(c)))
    worst = max(max(c) - min(c) for c in report["unit_answer_index_counts"].values())
    lines.append("  회차별(25문항) 번호 개수 최대 차이: %d" % worst)
    lines.append("")
    lines.append("[무결성] 중복/누락 0 · 복수 정답 0 · 같은 훈음(동훈·동음) 선지 0 · 같은 훈(동훈) 선지 0 · 대표 낱말 빈칸 복수 정답 0")
    lines.append("  (대표 낱말 빈칸 복수 정답 검사: 225자 범위 낱말 풀 %d개 + 대표 낱말 사용)" % len(word_pool))
    lines.append("")
    lines.append("[홈 하단 2단 링크 · 표준 레이아웃]")
    lines.append("  윗줄   %s  → %s" % (BLOG_LABEL, BLOG_URL))
    lines.append("  아랫줄 %s  → %s" % (VIDEO_LABEL, VIDEO_URL))
    lines.append("  아랫줄 %s  → %s" % (KMONG_LABEL, KMONG_URL))
    lines.append("  (크몽 주소는 퍼센트 인코딩 주소 유지 · target=\"_blank\" rel=\"noopener noreferrer\" · 외부 리소스 요청 0건)")
    lines.append("  고지: " + DISCLAIMER)
    lines.append("  저장소 키: " + STATE_KEY)
    lines.append("[출력] %s (%.1f KB)" % (out_path, os.path.getsize(out_path) / 1024))
    with open(os.path.join(HERE, "build_report.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
