#!/usr/bin/env python3
"""Convert a source WAV voice track into the target RVC v2 voice (e.g., nanami-v1)."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
import torch

# PyTorch 2.6+ defaults weights_only=True which blocks fairseq hubert_base loading
_orig_torch_load = torch.load


def _patched_torch_load(*args, **kwargs):
    kwargs.setdefault("weights_only", False)
    return _orig_torch_load(*args, **kwargs)


torch.load = _patched_torch_load

from rvc_python.infer import RVCInference


def main() -> int:
    parser = argparse.ArgumentParser(description="RVC v2 voice conversion helper")
    parser.add_argument("--input", required=True, help="Source WAV path")
    parser.add_argument("--output", required=True, help="Converted WAV output path")
    parser.add_argument("--model", required=True, help="Path to .pth model")
    parser.add_argument("--index", default="", help="Path to .index file")
    parser.add_argument("--index-rate", type=float, default=0.40, help="Index blend rate (0.3-0.5 keeps ID pronunciation clear)")
    parser.add_argument("--f0-method", default="pm", help="Pitch extraction method (pm, harvest, rmvpe)")
    parser.add_argument("--pitch", type=int, default=0, help="Semitone shift")
    args = parser.parse_args()

    model_dir = str(Path(args.model).resolve().parent.parent)
    rvc = RVCInference(
        models_dir=model_dir,
        device="cpu:0",
        model_path=str(Path(args.model).resolve()),
        index_path=str(Path(args.index).resolve()) if args.index else "",
        version="v2",
    )
    rvc.f0method = args.f0_method
    rvc.f0up_key = args.pitch
    rvc.index_rate = args.index_rate
    rvc.filter_radius = 3
    rvc.rms_mix_rate = 0.85
    rvc.protect = 0.33

    rvc.infer_file(str(Path(args.input).resolve()), str(Path(args.output).resolve()))
    return 0 if Path(args.output).exists() else 1


if __name__ == "__main__":
    raise SystemExit(main())
