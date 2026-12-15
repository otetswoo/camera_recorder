#!/usr/bin/env python3
"""Стоимость отдельных стадий конвейера на CPU (без декодирования видео)."""

import json
import statistics
import time

import cv2
import numpy as np


def bench(fn, n=40):
    ts = []
    for _ in range(n):
        t = time.perf_counter()
        fn()
        ts.append((time.perf_counter() - t) * 1000)
    return round(statistics.fmean(ts), 2)


def composite_numpy(frame, bg, mask):
    m3 = mask[:, :, None]
    return ((frame.astype(np.float32) * m3 + bg.astype(np.float32) * (1.0 - m3))
            .astype(np.uint8))


def composite_cv(frame, bg, mask_u8):
    m3 = cv2.cvtColor(mask_u8, cv2.COLOR_GRAY2BGR)
    inv = cv2.bitwise_not(m3)
    fg = cv2.multiply(frame, m3, scale=1 / 255.0)
    b = cv2.multiply(bg, inv, scale=1 / 255.0)
    return cv2.add(fg, b)


def composite_cv_inplace(frame, bg, mask_u8):
    m3 = cv2.cvtColor(mask_u8, cv2.COLOR_GRAY2BGR)
    out = cv2.multiply(frame, m3, scale=1 / 255.0)
    cv2.multiply(bg, cv2.bitwise_not(m3), dst=bg, scale=1 / 255.0)
    cv2.add(out, bg, dst=out)
    return out


res = {}
for w, h in [(640, 480), (1280, 720)]:
    frame = np.random.randint(0, 255, (h, w, 3), dtype=np.uint8)
    small = np.random.rand(256, 256).astype(np.float32)
    mask_full = cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)
    mask_u8 = (mask_full * 255).astype(np.uint8)
    bg_box = cv2.blur(frame, (31, 31))
    bg_gs = cv2.GaussianBlur(frame, (31, 31), 0)
    res[f"{w}x{h}"] = {
        "mask_resize_256_to_full_ms": bench(
            lambda: cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)),
        "mask_feather_gauss5_ms": bench(lambda: cv2.GaussianBlur(mask_full, (5, 5), 0)),
        "mask_to_u8_ms": bench(lambda: (mask_full * 255).astype(np.uint8)),
        "boxblur_31_ms": bench(lambda: cv2.blur(frame, (31, 31))),
        "boxblur_51_ms": bench(lambda: cv2.blur(frame, (51, 51))),
        "gaussian_31_ms": bench(lambda: cv2.GaussianBlur(frame, (31, 31), 0)),
        "composite_numpy_float32_ms": bench(lambda: composite_numpy(frame, bg_box, mask_full)),
        "composite_cv_uint8_ms": bench(lambda: composite_cv(frame, bg_box, mask_u8)),
        "composite_cv_uint8_inplace_ms": bench(
            lambda: composite_cv_inplace(frame.copy(), bg_box.copy(), mask_u8)),
    }

print(json.dumps(res, ensure_ascii=False, indent=2))
