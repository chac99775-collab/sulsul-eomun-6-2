# -*- coding: utf-8 -*-
"""한국어문회 6급Ⅱ 복습 퀴즈 웹 앱 — QR 코드 PNG 생성 (segno).

라이브 주소(https://chac99775-collab.github.io/sulsul-eomun-6-2/)를 담은 QR 코드 PNG를
`downloads/어문회_웹앱_QR/QR_어문회_6급II.png`로 저장한다.
  - 오류 정정 Q(약 25%) · 조용한 여백(quiet zone) 4모듈 · 1080px 안팎 · RGB 흑백
실행: python3 web_eomun_6_2/make_qr.py
"""
import os

import segno

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
URL = "https://chac99775-collab.github.io/sulsul-eomun-6-2/"
OUT_DIR = os.path.join(ROOT, "downloads", "어문회_웹앱_QR")
OUT_PATH = os.path.join(OUT_DIR, "QR_어문회_6급II.png")
TARGET = 1080


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    qr = segno.make(URL, error="q", micro=False)
    modules = qr.symbol_size(scale=1, border=4)[0]
    scale = max(8, round(TARGET / modules))
    qr.save(OUT_PATH, scale=scale, border=4, dark="#000000", light="#FFFFFF")
    w = modules * scale
    print("URL:", URL)
    print("error: q · version:", qr.version, "· modules(quiet zone 포함):", modules, "· scale:", scale)
    print("saved:", OUT_PATH, "(%dx%d, %.1f KB)" % (w, w, os.path.getsize(OUT_PATH) / 1024))
    return OUT_PATH, URL


if __name__ == "__main__":
    main()
