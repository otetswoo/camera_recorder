#!/usr/bin/env python3
"""Прототип локальной сегментации человека и размытия фона (версия 0.1.4).

Только CPU, только локальные модели из research/blur/models/.

Примеры:
    .venv/bin/python prototype.py bench --video samples/webcam-640x480-8s.mp4 \
        --model mediapipe-fp32 --mask 256 --reuse 1 --json out/mp480.json
    .venv/bin/python prototype.py bench --video samples/webcam-1280x720-6s.mp4 \
        --model modnet-int8 --mask 288 --reuse 2
    .venv/bin/python prototype.py render --video samples/webcam-640x480-8s.mp4 \
        --model mediapipe-fp32 --out out/preview.mp4
"""

import argparse
import json
import os
import statistics
import sys
import time
from dataclasses import dataclass

import cv2
import numpy as np
import onnxruntime as ort
import psutil

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(HERE, "models")


@dataclass
class ModelSpec:
    key: str
    file: str
    title: str
    size: tuple  # (w, h) входа модели
    out_kind: str  # "alpha" | "matte" | "logits2"
    note: str = ""


SPECS = {
    "mediapipe-fp32": ModelSpec(
        "mediapipe-fp32", "mediapipe-selfie-segmentation.onnx",
        "MediaPipe Selfie Segmentation (general, fp32 ONNX)", (256, 256), "alpha"),
    "mediapipe-int8": ModelSpec(
        "mediapipe-int8", "mediapipe-selfie-segmentation-int8.onnx",
        "MediaPipe Selfie Segmentation (int8 ONNX)", (256, 256), "alpha"),
    "modnet-int8": ModelSpec(
        "modnet-int8", "modnet-portrait-matting-int8.onnx",
        "MODNet portrait matting (int8 ONNX)", (288, 288), "matte"),
    "pphumanseg-fp32": ModelSpec(
        "pphumanseg-fp32", "pphumanseg-fp32.onnx",
        "PP-HumanSegV2-Lite (fp32 ONNX)", (192, 192), "logits2"),
    "pphumanseg-int8": ModelSpec(
        "pphumanseg-int8", "pphumanseg-int8.onnx",
        "PP-HumanSegV2-Lite (int8 ONNX)", (192, 192), "logits2"),
}


class Segmenter:
    def __init__(self, spec: ModelSpec, threads: int = 0):
        path = os.path.join(MODELS_DIR, spec.file)
        if not os.path.exists(path):
            raise FileNotFoundError(path)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = threads if threads > 0 else 0
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        self.sess = ort.InferenceSession(
            path, sess_options=opts, providers=["CPUExecutionProvider"])
        self.spec = spec
        self.in_name = self.sess.get_inputs()[0].name
        self.out_name = self.sess.get_outputs()[0].name
        self.model_bytes = os.path.getsize(path)
        self.w, self.h = spec.size

    def _pre(self, bgr: np.ndarray) -> np.ndarray:
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        img = cv2.resize(rgb, (self.w, self.h), interpolation=cv2.INTER_AREA)
        x = img.astype(np.float32) / 255.0
        x = (x - 0.5) / 0.5
        return np.ascontiguousarray(x.transpose(2, 0, 1)[None])

    def infer(self, bgr: np.ndarray) -> np.ndarray:
        """Возвращает маску float32 [0..1] размера (h, w) модели."""
        out = self.sess.run([self.out_name], {self.in_name: self._pre(bgr)})[0]
        if self.spec.out_kind == "logits2":
            e = np.exp(out[0] - out[0].max(axis=0))
            mask = (e[1] / e.sum(axis=0)).astype(np.float32)
        else:
            mask = out[0, 0].astype(np.float32)
            if mask.max() > 1.5:  # неожиданные логиты
                mask = 1.0 / (1.0 + np.exp(-mask))
        return np.clip(mask, 0.0, 1.0)


def blur_background(frame: np.ndarray, mask: np.ndarray, mode: str, ksize: int) -> np.ndarray:
    if mode == "box":
        bg = cv2.blur(frame, (ksize, ksize))
    elif mode == "stack":
        bg = frame
        for s in (1, 2, 4, 8):
            bg = cv2.blur(bg, (max(3, ksize // s | 1), max(3, ksize // s | 1)))
    else:
        bg = cv2.GaussianBlur(frame, (ksize | 1, ksize | 1), 0)
    mask_u8 = (mask * 255.0).astype(np.uint8) if mask.dtype != np.uint8 else mask
    m3 = cv2.cvtColor(mask_u8, cv2.COLOR_GRAY2BGR)
    fg = cv2.multiply(frame, m3, scale=1.0 / 255.0)
    bgp = cv2.multiply(bg, cv2.bitwise_not(m3), scale=1.0 / 255.0)
    return cv2.add(fg, bgp)


class Pipeline:
    def __init__(self, segmenter: Segmenter, frame_size, mask_scale=1.0,
                 ema=0.6, reuse=1, blur_mode="box", blur_ksize=31, feather=0):
        self.seg = segmenter
        self.fw, self.fh = frame_size
        self.mask_scale = mask_scale
        self.ema = ema
        self.reuse = max(1, reuse)
        self.blur_mode = blur_mode
        self.blur_ksize = blur_ksize
        self.feather = feather
        self.state = None
        self.counter = 0

    def reset(self):
        self.state = None
        self.counter = 0

    def __call__(self, frame: np.ndarray):
        t0 = time.perf_counter()
        need_infer = (self.counter % self.reuse == 0) or self.state is None
        infer_ms = 0.0
        if need_infer:
            ti = time.perf_counter()
            raw = self.seg.infer(frame)
            infer_ms = (time.perf_counter() - ti) * 1000.0
            if self.state is not None and self.ema > 0:
                raw = self.ema * self.state + (1.0 - self.ema) * raw
            self.state = raw
        self.counter += 1

        mw = max(16, int(self.seg.w * self.mask_scale))
        mh = max(16, int(self.seg.h * self.mask_scale))
        small = self.state if (mw, mh) == (self.seg.w, self.seg.h) else cv2.resize(
            self.state, (mw, mh), interpolation=cv2.INTER_AREA)

        tm = time.perf_counter()
        mask = cv2.resize(small, (self.fw, self.fh), interpolation=cv2.INTER_LINEAR)
        if self.feather:
            mask = cv2.GaussianBlur(mask, (self.feather | 1, self.feather | 1), 0)
        mask = np.clip(mask[:, :, None], 0.0, 1.0)
        composed = blur_background(frame, mask, self.blur_mode, self.blur_ksize)
        total_ms = (time.perf_counter() - t0) * 1000.0
        return composed, mask, infer_ms, total_ms, tm - t0


def cpu_self_percent(proc: psutil.Process, wall_start: float) -> float:
    t = proc.cpu_times()
    cpu_s = t.user + t.system
    wall = time.perf_counter() - wall_start
    return 100.0 * cpu_s / wall if wall > 0 else 0.0


def run_video(args):
    spec = SPECS[args.model]
    seg = Segmenter(spec, threads=args.threads)
    cap = cv2.VideoCapture(args.video)
    if not cap.isOpened():
        sys.exit(f"не удалось открыть {args.video}")
    fw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    fh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    pipe = Pipeline(seg, (fw, fh), mask_scale=args.mask_scale, ema=args.ema,
                    reuse=args.reuse, blur_mode=args.blur, blur_ksize=args.ksize,
                    feather=args.feather)

    proc = psutil.Process()
    rss0 = proc.memory_info().rss
    wall0 = time.perf_counter()
    infer_times, total_times = [], []
    masks_for_quality = []
    writer = None
    if args.out:
        os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(args.out, fourcc, src_fps, (fw, fh))

    idx = 0
    while idx < args.frames:
        ok, frame = cap.read()
        if not ok:
            break
        out, mask, infer_ms, total_ms, _ = pipe(frame)
        infer_times.append(infer_ms)
        total_times.append(total_ms)
        if idx % max(1, args.frames // 6) == 0:
            masks_for_quality.append((idx, float(mask.mean()), float((mask > 0.5).mean())))
        if writer is not None:
            writer.write(out)
        if args.save_frames and idx in set(range(0, args.frames, max(1, args.frames // 4))):
            p = os.path.join(args.save_frames, f"{args.model}-f{idx:04d}.png")
            os.makedirs(args.save_frames, exist_ok=True)
            cv2.imwrite(p, np.hstack([frame, out]))
        idx += 1
    wall = time.perf_counter() - wall0
    peak_rss = proc.memory_info().rss
    cap.release()
    if writer is not None:
        writer.release()

    inf_only = [t for t in infer_times if t > 0]
    res = {
        "model": args.model,
        "model_title": spec.title,
        "model_file": spec.file,
        "model_bytes": seg.model_bytes,
        "video": os.path.basename(args.video),
        "frame_size": [fw, fh],
        "src_fps": src_fps,
        "frames": idx,
        "mask_scale": args.mask_scale,
        "mask_size": [int(seg.w * args.mask_scale), int(seg.h * args.mask_scale)],
        "reuse": args.reuse,
        "ema": args.ema,
        "blur": args.blur,
        "blur_ksize": args.ksize,
        "threads": args.threads,
        "infer_count": len(inf_only),
        "infer_ms_mean": round(statistics.fmean(inf_only), 2) if inf_only else 0.0,
        "infer_ms_median": round(statistics.median(inf_only), 2) if inf_only else 0.0,
        "infer_ms_p95": round(sorted(inf_only)[int(len(inf_only) * 0.95) - 1], 2) if inf_only else 0.0,
        "frame_ms_mean": round(statistics.fmean(total_times), 2),
        "frame_ms_p95": round(sorted(total_times)[int(len(total_times) * 0.95) - 1], 2),
        "wall_s": round(wall, 2),
        "fps": round(idx / wall, 1),
        "cpu_percent": round(cpu_self_percent(proc, wall0), 1),
        "rss_start_mb": round(rss0 / 2**20, 1),
        "rss_end_mb": round(peak_rss / 2**20, 1),
        "mask_mean_samples": masks_for_quality,
    }
    return res


def run_image(args):
    spec = SPECS[args.model]
    seg = Segmenter(spec, threads=args.threads)
    img = cv2.imread(args.image)
    if img is None:
        sys.exit(f"не удалось прочитать {args.image}")
    img = cv2.resize(img, (args.width, args.height)) if args.width else img
    fh, fw = img.shape[:2]
    pipe = Pipeline(seg, (fw, fh), mask_scale=args.mask_scale, ema=args.ema,
                    reuse=1, blur_mode=args.blur, blur_ksize=args.ksize,
                    feather=args.feather)
    out, mask, infer_ms, total_ms, _ = pipe(img)
    if args.save_frames:
        os.makedirs(args.save_frames, exist_ok=True)
        base = os.path.splitext(os.path.basename(args.image))[0]
        cv2.imwrite(os.path.join(args.save_frames, f"{args.model}-{base}-mask.png"),
                    (mask * 255).astype(np.uint8))
        cv2.imwrite(os.path.join(args.save_frames, f"{args.model}-{base}-composite.png"),
                    np.hstack([img, out]) if fw * 2 < 2600 else out)
    return {
        "model": args.model, "model_title": spec.title, "model_bytes": seg.model_bytes,
        "image": os.path.basename(args.image), "frame_size": [fw, fh],
        "infer_ms": round(infer_ms, 2), "frame_ms": round(total_ms, 2),
        "mask_mean": round(float(mask.mean()), 4),
        "mask_cover": round(float((mask > 0.5).mean()), 4),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode", choices=["bench", "render", "image"])
    ap.add_argument("--model", default="mediapipe-fp32", choices=list(SPECS))
    ap.add_argument("--video")
    ap.add_argument("--image")
    ap.add_argument("--width", type=int, default=0)
    ap.add_argument("--height", type=int, default=0)
    ap.add_argument("--frames", type=int, default=150)
    ap.add_argument("--mask-scale", type=float, default=1.0,
                    help="доля от размера входа модели (1.0 = полный вход)")
    ap.add_argument("--reuse", type=int, default=1, help="инференс раз в N кадров")
    ap.add_argument("--ema", type=float, default=0.6, help="вес предыдущей маски, 0 = выкл")
    ap.add_argument("--blur", default="box", choices=["box", "gaussian", "stack"])
    ap.add_argument("--ksize", type=int, default=31)
    ap.add_argument("--feather", type=int, default=0, help="Gaussian blur маски, нечётное")
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--out", help="куда писать видео (render)")
    ap.add_argument("--save-frames", help="каталог для кадров превью")
    ap.add_argument("--json", help="куда сохранить метрики JSON")
    args = ap.parse_args()

    if args.mode == "image":
        if not args.image:
            ap.error("нужен --image")
        res = run_image(args)
    else:
        if not args.video:
            ap.error("нужен --video")
        if args.mode == "render" and not args.out:
            ap.error("для render нужен --out")
        res = run_video(args)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    if args.json:
        os.makedirs(os.path.dirname(args.json) or ".", exist_ok=True)
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
