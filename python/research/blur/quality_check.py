#!/usr/bin/env python3
"""Метрики стабильности маски: мерцание во времени, EMA, reuse, согласие моделей.

Мерцание = среднее |m_t - m_{t-1}| по пикселям (0 = маска не меняется).
Согласие моделей = IoU бинаризованных масок двух моделей на одних кадрах.
"""

import argparse
import json
import os
import statistics

import cv2
import numpy as np

from prototype import SPECS, Segmenter


def masks_for(video, spec_key, frames, ema, reuse=1):
    seg = Segmenter(SPECS[spec_key], threads=2)
    cap = cv2.VideoCapture(video)
    fw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    fh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    out = []
    state = None
    i = 0
    while i < frames:
        ok, frame = cap.read()
        if not ok:
            break
        if i % reuse == 0 or state is None:
            raw = seg.infer(frame)
            state = raw if (state is None or ema <= 0) else ema * state + (1 - ema) * raw
        full = cv2.resize(state, (fw, fh), interpolation=cv2.INTER_LINEAR)
        out.append(full)
        i += 1
    cap.release()
    return out


def flicker(masks, thr=0.5):
    diffs = [float(np.abs(a - b).mean()) for a, b in zip(masks, masks[1:])]
    bin_diffs = [float((np.abs(a - b) > thr).mean()) for a, b in zip(masks, masks[1:])]
    return {
        "flicker_mean_abs": round(statistics.fmean(diffs), 5),
        "flicker_p95_abs": round(sorted(diffs)[int(len(diffs) * 0.95) - 1], 5),
        "flicker_px_frac_mean": round(statistics.fmean(bin_diffs), 5),
    }


def iou(a, b, thr=0.5):
    A, B = a > thr, b > thr
    u = np.logical_or(A, B).sum()
    return float(np.logical_and(A, B).sum() / u) if u else 1.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", default="samples/webcam-640x480-8s.mp4")
    ap.add_argument("--frames", type=int, default=100)
    ap.add_argument("--json")
    args = ap.parse_args()

    res = {"video": os.path.basename(args.video), "frames": args.frames, "ema": {}, "iou_vs_mediapipe": {}}

    for ema in (0.0, 0.5, 0.7):
        m = masks_for(args.video, "mediapipe-fp32", args.frames, ema)
        res["ema"][f"ema_{ema}"] = flicker(m)

    base = masks_for(args.video, "mediapipe-fp32", args.frames, 0.6)
    for key in ("pphumanseg-fp32", "modnet-int8", "mediapipe-int8"):
        other = masks_for(args.video, key, args.frames, 0.6)
        ious = [iou(a, b) for a, b in zip(base, other)]
        res["iou_vs_mediapipe"][key] = {
            "iou_mean": round(statistics.fmean(ious), 4),
            "iou_min": round(min(ious), 4),
            "cover_mean": round(float(statistics.fmean([(x > 0.5).mean() for x in other])), 4),
        }
    res["iou_vs_mediapipe"]["mediapipe-fp32_cover_mean"] = round(
        float(statistics.fmean([(x > 0.5).mean() for x in base])), 4)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
