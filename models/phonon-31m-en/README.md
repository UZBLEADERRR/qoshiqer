# Gradium Phonon 31M (English TTS)

On-device English text-to-speech model from Gradium, added for Qoshiqer
as a fast local English voice (24 kHz mono output).

| Item | Value |
| --- | --- |
| Hugging Face repo | `gradium/phonon-31m-en` |
| Pinned revision | `0a1604157a6c659480e779361a61f809451d0d49` |
| Parameters | 31M (excluding audio tokenizer) |
| Language | English only |
| License | Apache 2.0 (weights, tokenizer, voices) — commercial use allowed |
| q8 weights | `model.q8.gguf`, 64,512,352 bytes |
| Full precision | `model.safetensors`, 102,823,920 bytes |
| Runtime | https://github.com/gradium-ai/xn-ptts (`pip install ptts`) |
| Voices | ~100 presets in `gradium/phonon-voices`; `default-voice.safetensors` included in the download set |

## Why the weights are not in git

The q8 GGUF is ~61.5 MiB and the safetensors file is ~98 MiB (over
GitHub's 100 MB per-file limit in decimal terms for practical purposes),
so the weights are fetched by script instead of being committed.

## Download

```bash
python3 models/phonon-31m-en/download_model.py          # q8 set
python3 models/phonon-31m-en/download_model.py --full   # + safetensors
```

The script pins the revision above, verifies size and SHA-256 of every
file, and needs no API key or token (the model is public, not gated).

Downloaded files (git-ignored): `config.json`, `generation_config.json`,
`processor_config.json`, `tokenizer.json`, `tokenizer_config.json`,
`default-voice.safetensors`, `model.q8.gguf`, `LICENSE`
(and `model.safetensors` with `--full`).

## Quickstart (runtime)

```bash
uvx ptts --lang en --quant q8 --model hf://gradium/phonon-31m-en
# or: pip install ptts
```

Note: Phonon 31M speaks English only. Uzbek text must stay on the
existing Qoshiqer voices; use Phonon for English phrases/sentences.
The larger Phonon 40M models are CC BY-NC 4.0 (non-commercial) and
gated — do not swap them in for commercial use.
