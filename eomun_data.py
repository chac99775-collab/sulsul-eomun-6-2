# -*- coding: utf-8 -*-
"""한국어문회 6급Ⅱ 한자 복습 웹 앱 — 최종 통합 교재 데이터 정규화.

원천: work/eomun6_2_build/data62.py
  (한국어문회 6급Ⅱ 교재 3종 빌드·검증을 통과한 최종 통합 교재 데이터)
  - ENTRIES225 : 8급 50 + 7급Ⅱ 50 + 7급 50 + 6급Ⅱ 신습 75 = 누적 225자
  - all_word_pool() : 225자 범위 대표 낱말 풀(복수 정답 검사용)
"""
import importlib.util
import os
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

SOURCE_REL = os.path.join("work", "eomun6_2_build", "data62.py")
SOURCE_ATTR = "ENTRIES225"

GRADE_ORDER = ["8급", "7급Ⅱ", "7급", "6급Ⅱ"]
GRADE_SLUG = {"8급": "g8", "7급Ⅱ": "g72", "7급": "g7", "6급Ⅱ": "g62"}
GRADE_EXPECTED = {"8급": 50, "7급Ⅱ": 50, "7급": 50, "6급Ⅱ": 75}
NEW_GRADE = "6급Ⅱ"
TOTAL_EXPECTED = 225
NEW_EXPECTED = 75


def _load_source():
    path = os.path.join(ROOT, SOURCE_REL)
    assert os.path.exists(path), path
    name = "eomun_src_%s" % os.path.basename(HERE)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_entries():
    """(entries, word_pool) 반환. entries는 급수 순(8급→6급Ⅱ)으로 정렬돼 있다."""
    mod = _load_source()
    raw = list(getattr(mod, SOURCE_ATTR))
    pool = [tuple(x) for x in mod.all_word_pool()]

    order = {g: i for i, g in enumerate(GRADE_ORDER)}
    raw.sort(key=lambda e: (order[unicodedata.normalize("NFC", e["grade"])], e["seq"]))

    entries = []
    for e in raw:
        g = unicodedata.normalize("NFC", e["grade"])
        assert g in GRADE_SLUG, g
        eid = "%s-%d" % (GRADE_SLUG[g], e["seq"])
        words = [[w["hanja"], w["reading"], w["meaning"]] for w in e["words"]]
        entries.append({
            "id": eid, "c": e["char"], "g": g, "n": e["seq"],
            "hf": e["title"], "hun": e["hun"], "eum": e["eum"], "alts": list(e["alts"]),
            "w": words, "bu": e["radical"], "bh": e["radical_name"], "st": e["total_strokes"],
            "ep": e["exam_point"],
        })

    # ---- 무결성 기본 검사
    counts = {g: sum(1 for e in entries if e["g"] == g) for g in GRADE_ORDER}
    assert counts == GRADE_EXPECTED, counts
    assert len(entries) == TOTAL_EXPECTED and len({e["id"] for e in entries}) == TOTAL_EXPECTED
    assert len({e["c"] for e in entries}) == TOTAL_EXPECTED, "한자 중복"
    assert len({e["hf"] for e in entries}) == TOTAL_EXPECTED, "훈음 중복"
    chars = {e["c"] for e in entries}
    for e in entries:
        assert e["c"] and e["hf"] and e["bu"] and e["bh"] and e["st"] > 0 and e["ep"], e["id"]
        assert len(e["w"]) == 2, (e["c"], e["w"])
        for h, r, m in e["w"]:
            # 대표 낱말은 교재 그대로 쓴다(일부 8급 낱말은 배정 범위 밖 글자가 섞일 수 있음 — 예: 金曜日의 曜)
            assert e["c"] in h, (e["c"], h)
            assert len(r.replace(" ", "")) == len(h), (h, r)
            assert m.strip()
    for h, r in pool:
        assert h and r and len(r.replace(" ", "")) == len(h), (h, r)
        assert all(c in chars for c in h), (h, r)
    assert sum(1 for e in entries if e["g"] == NEW_GRADE) == NEW_EXPECTED
    return entries, pool
