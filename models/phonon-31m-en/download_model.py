#!/usr/bin/env python3
"""Download Gradium Phonon 31M (English) weights from Hugging Face.

Model:    gradium/phonon-31m-en
Revision: 0a1604157a6c659480e779361a61f809451d0d49 (pinned)
License:  Apache 2.0 (weights, tokenizer and voices)

The q8 GGUF weights are 64,512,352 bytes and the full-precision
safetensors are 102,823,920 bytes, so the weights are not committed to
this repository. Run this script once; it downloads the runtime files
into this directory and verifies size + SHA-256 for every file.

Usage:
    python3 download_model.py            # q8 GGUF set (default)
    python3 download_model.py --full     # also model.safetensors (Transformers)
    python3 download_model.py --dest DIR # download into DIR instead

No API key or Hugging Face token is required: the model is public
and not gated. Set HF_TOKEN only if your network requires it.
"""

import argparse
import hashlib
import os
import sys
import urllib.request
from pathlib import Path

REPO_ID = "gradium/phonon-31m-en"
REVISION = "0a1604157a6c659480e779361a61f809451d0d49"
BASE_URL = f"https://huggingface.co/{REPO_ID}/resolve/{REVISION}"

# filename -> (size_bytes, sha256)
FILES = {
    "config.json": (4634, "b5d0f88353638370d94035b7d73d7d6577c0554d78f8d7ecfd40490aae39ae85"),
    "generation_config.json": (220, "ffb086e8f531b10a43bfd17a56069f90b649171a55aae98b5e9a28c8411cffc0"),
    "processor_config.json": (747, "1ba08d75f0aba95fb494e8264e65e6b3e6b0b50981e1d49f183cb70eed58cfee"),
    "tokenizer.json": (277967, "691a00068fa7b989f2f3e5ae5daa2d1a5bb319f2d5360deafcfb19a8bb6e7936"),
    "tokenizer_config.json": (575, "17d12cf8dee2891506648bb1d5657e26fb165263686d0e2ef311513488d6446f"),
    "default-voice.safetensors": (256136, "dc537478eaadc1a5257fcda2e3501ab81e14c111a5d95a5838f350db2afd0f1a"),
    "model.q8.gguf": (64512352, "a7d9aad2cd6dc66473f24a08bc6d2939030ef4d751ef82349361fbef3272dbae"),
    "LICENSE": (11357, "c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4"),
}
# Full-precision weights for the Transformers route (size checked, hash
# verified against the pinned revision download on first fetch is not
# embedded because this file is optional and large).
FULL_FILES = {
    "model.safetensors": (102823920, None),
}


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def download(name: str, dest_dir: Path) -> Path:
    url = f"{BASE_URL}/{name}"
    target = dest_dir / name
    tmp = dest_dir / (name + ".part")
    headers = {}
    token = os.environ.get("HF_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    print(f"Downloading {name} ...", flush=True)
    with urllib.request.urlopen(req) as resp, tmp.open("wb") as out:
        while True:
            chunk = resp.read(1024 * 1024)
            if not chunk:
                break
            out.write(chunk)
    tmp.replace(target)
    return target


def ensure(name: str, size: int, sha: str | None, dest_dir: Path) -> None:
    target = dest_dir / name
    if target.exists() and target.stat().st_size == size:
        if sha is None or sha256_of(target) == sha:
            print(f"OK (cached) {name}")
            return
        print(f"Hash mismatch, re-downloading {name}")
    download(name, dest_dir)
    actual_size = target.stat().st_size
    if actual_size != size:
        sys.exit(f"Size mismatch for {name}: got {actual_size}, expected {size}")
    if sha is not None:
        actual_sha = sha256_of(target)
        if actual_sha != sha:
            sys.exit(f"SHA-256 mismatch for {name}: got {actual_sha}, expected {sha}")
    print(f"OK {name} ({size} bytes)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true",
                        help="also download model.safetensors (full precision)")
    parser.add_argument("--dest", type=Path, default=Path(__file__).resolve().parent,
                        help="destination directory (default: this folder)")
    args = parser.parse_args()
    args.dest.mkdir(parents=True, exist_ok=True)
    files = dict(FILES)
    if args.full:
        files.update(FULL_FILES)
    for name, (size, sha) in files.items():
        ensure(name, size, sha, args.dest)
    print(f"\nPhonon 31M ready in {args.dest}")
    print("Runtime: https://github.com/gradium-ai/xn-ptts  (pip install ptts)")
    print("Example: uvx ptts --lang en --quant q8 --model hf://gradium/phonon-31m-en")


if __name__ == "__main__":
    main()
