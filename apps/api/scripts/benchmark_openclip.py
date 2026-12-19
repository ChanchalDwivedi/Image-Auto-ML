"""Benchmark the owner-approved local OpenCLIP checkpoint on synthetic images."""

from __future__ import annotations

import json
import os
import time
import ctypes
from ctypes import wintypes
from pathlib import Path

import torch
import open_clip


CHECKPOINT = Path(os.environ["OPENCLIP_CHECKPOINT"]).resolve()


def working_set_bytes() -> int:
    if os.name != "nt":
        return 0
    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("page_fault_count", wintypes.DWORD),
                    ("peak_working_set_size", ctypes.c_size_t), ("working_set_size", ctypes.c_size_t),
                    ("quota_peak_paged_pool_usage", ctypes.c_size_t), ("quota_paged_pool_usage", ctypes.c_size_t),
                    ("quota_peak_non_paged_pool_usage", ctypes.c_size_t), ("quota_non_paged_pool_usage", ctypes.c_size_t),
                    ("pagefile_usage", ctypes.c_size_t), ("peak_pagefile_usage", ctypes.c_size_t)]
    counters = Counters()
    counters.cb = ctypes.sizeof(Counters)
    current_process = ctypes.windll.kernel32.GetCurrentProcess
    current_process.restype = wintypes.HANDLE
    get_info = ctypes.windll.psapi.GetProcessMemoryInfo
    get_info.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    get_info.restype = wintypes.BOOL
    if not get_info(current_process(), ctypes.byref(counters), counters.cb):
        return 0
    return int(counters.peak_working_set_size)


def main() -> None:
    torch.set_num_threads(min(4, os.cpu_count() or 1))
    started = time.perf_counter()
    model, _, preprocess = open_clip.create_model_and_transforms(
        "ViT-B-32", pretrained=str(CHECKPOINT), device="cpu")
    model.eval()
    init_seconds = time.perf_counter() - started
    peak_memory = working_set_bytes()
    tokenizer = open_clip.get_tokenizer("ViT-B-32")
    text = tokenizer(["a photo of a cat", "a photo of a dog"])
    results: list[dict[str, object]] = []
    with torch.inference_mode():
        text_features = model.encode_text(text)
        text_features = text_features / text_features.norm(dim=-1, keepdim=True)
        for batch_size in (1, 2, 4):
            images = torch.rand(batch_size, 3, 224, 224)
            started = time.perf_counter()
            cpu_started = time.process_time()
            image_features = model.encode_image(images)
            image_features = image_features / image_features.norm(dim=-1, keepdim=True)
            logits = 100 * image_features @ text_features.T
            elapsed = time.perf_counter() - started
            cpu_seconds = time.process_time() - cpu_started
            peak_memory = max(peak_memory, working_set_bytes())
            results.append({
                "batch_size": batch_size,
                "seconds": round(elapsed, 4),
                "cpu_seconds": round(cpu_seconds, 4),
                "cpu_utilization_percent_of_4_threads": round(100 * cpu_seconds / max(elapsed, 1e-9) / 4, 1),
                "output_shape": list(logits.shape),
                "finite": bool(torch.isfinite(logits).all()),
                "preprocess_type": type(preprocess).__name__,
            })
    print(json.dumps({
        "checkpoint": str(CHECKPOINT),
        "architecture": "ViT-B-32",
        "torch": torch.__version__,
        "cuda_available": torch.cuda.is_available(),
        "cpu_threads": torch.get_num_threads(),
        "initialization_seconds": round(init_seconds, 3),
        "peak_working_set_bytes": peak_memory,
        "results": results,
    }))


if __name__ == "__main__":
    main()
