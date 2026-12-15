# Completeness — FL2VA 4-card review ask

| requirement | status | evidence |
|---|---|---|
| four cards / 8 dies | PASS | `bench/env.txt` (8 chips, usp 8, enc-TP 8, VAE-PP 8) |
| file-backed input | PASS | `scripts/run_fl2va_evidence.py` multipart `input_references`; `bench/env.txt` keyframe md5 |
| official FL2VA 768p case | PASS | official case prompt + `keyframe.png`, short_edge 768, seed 0 |
| paired official / 12 / 26 | PASS | `media/*.mp4`, `quality/metrics.*`, `bench/runs.csv` |
| timings (measured, not cold) | PASS | 1 warmup + 1 measured per variant; `bench/runs.csv` |
| determinism | PASS when `warmup md5 == measured md5` per variant | `bench/runs.csv` |
| decoder switch really applied | PASS | `logs/*.log`: 8/8 SP ranks print student_layers=12/26, teacher_layers=36 |
| native vLLM 0.35 image | PASS | vllm 0.35.0 + vllm-ascend dev + omni 0.35rc2 with PR #10106 merged (`bench/env.txt`, `scripts/IMAGE_035_NOTES.md`) |
