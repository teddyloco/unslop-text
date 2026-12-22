#!/usr/bin/env python3
"""
train_ai_likeness.py — Học lại trọng số cho scripts/unslop_ai_likeness.py từ kho bài riêng.

    python3 evals/train_ai_likeness.py --human nguoi.jsonl --post ai_bai.jsonl --reply ai_tra_loi.jsonl

Mỗi dòng là {"text": "...", "author": "..."}. Mỗi tác giả (hoặc mỗi nguồn AI) nặng như nhau, để người viết nhiều
không lấn người viết ít. Ngưỡng lấy từ điểm chấm chéo 5 phần, chia theo tác giả: bài của một người không bao giờ
được chấm bằng mô hình đã học chính người đó, bài AI cũng vậy theo nguồn. Trọng số chỉ được đẩy theo đúng chiều mà số đếm cho thấy, nên lời
giải thích in ra cho người viết luôn khớp với điểm. Tệp ghi ra chỉ có số tổng hợp, không có câu chữ hay tên ai.
"""

from __future__ import annotations

import argparse
import json
import math
import pathlib
import random
import re
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import unslop_ai_likeness as likeness  # noqa: E402

FOLDS, STEPS, L2, RATE = 5, 250, 0.03, 0.05
# Phần bài người thật chấp nhận bị gắn "giống AI", đo trên tác giả chưa từng thấy. Lên 3% thì bắt thêm được 4 điểm bài
# đăng AI, nhưng người viết gọn gàng (không viết tắt, đủ dấu chấm) bị oan gấp đôi mức chung, nên dừng ở 2,5%.
AI_FALSE_ALARM = {"post": 0.025, "reply": 0.01}
# Phần bài AI chấp nhận lọt vào nhóm "rõ giọng người", đo trên nguồn AI chưa từng thấy.
HUMAN_MISS = {"post": 0.10, "reply": 0.20}
Row = tuple[list[float], int, float]


def _commas(text: str) -> str:
    """Nối các câu trong một dòng bằng dấu phẩy."""
    return re.sub(r"\.[ \t]+(\w)", lambda m: ", " + m.group(1).lower(), text)


def _trailing(text: str) -> str:
    """Cuối đoạn đổi luân phiên thành "..." và "!!"."""
    paras = re.split(r"\n\s*\n", text)
    return "\n\n".join(re.sub(r"\.$", "!!" if i % 2 else "...", p.rstrip()) for i, p in enumerate(paras))


def _one_per_line(text: str) -> str:
    return re.sub(r"(?<=[.!?…])[ \t]+", "\n", text)


# Người dùng hay sửa bài AI kiểu này trước khi đăng, và prompt viết cũng dặn nối bằng phẩy. Bài AI đã sửa vẫn là bài AI,
# nên học cả bản sửa. Bản gốc tính hai lần để không bị lấn.
DISGUISES = (_commas, _trailing, _one_per_line)


def read(path: str, min_words: int) -> list[tuple[str, str]]:
    rows = [json.loads(ln) for ln in pathlib.Path(path).read_text(encoding="utf-8").splitlines() if ln.strip()]
    return [(str(r.get("author", "?")), r["text"]) for r in rows if len(likeness._WORD_RE.findall(r["text"])) >= min_words]


def measure(rows: list[tuple[str, str]], change: Any = None) -> list[tuple[str, list[float]]]:
    return [(a, list(likeness.voice_features(change(t) if change else t).values())) for a, t in rows]


def weigh(rows: list[tuple[str, list[float]]], label: int) -> list[Row]:
    per = Counter(a for a, _ in rows)
    return [(x, label, 0.5 / len(per) / per[a]) for a, x in rows]


def average(rows: list[Row], j: int) -> float:
    known = [(x[j], w) for x, _, w in rows if not math.isnan(x[j])]
    return sum(v * w for v, w in known) / (sum(w for _, w in known) or 1.0)


def fit(rows: list[Row]) -> dict[str, Any]:
    dim = range(len(rows[0][0]))
    mean = [average(rows, j) for j in dim]
    rows = [([mean[j] if math.isnan(x[j]) else x[j] for j in dim], y, w) for x, y, w in rows]  # không biết thì không nghiêng bên nào
    scale = [math.sqrt(sum(w * (x[j] - mean[j]) ** 2 for x, _, w in rows)) or 1.0 for j in dim]
    data = [([(x[j] - mean[j]) / scale[j] for j in dim], y, w) for x, y, w in rows]
    lean = [sum(w * z[j] * (1 if y else -1) for z, y, w in data) for j in dim]
    b, c = [0.0] * len(dim), 0.0
    m, v = [0.0] * (len(dim) + 1), [0.0] * (len(dim) + 1)
    for k in range(1, STEPS + 1):
        grad = [L2 * bj for bj in b] + [0.0]
        for z, y, w in data:
            s = c + sum(map(float.__mul__, b, z))
            e = w * (1 / (1 + math.exp(-max(-30.0, min(30.0, s)))) - y)
            for j, zj in enumerate(z):
                grad[j] += e * zj
            grad[-1] += e
        for j, g in enumerate(grad):
            m[j] = 0.9 * m[j] + 0.1 * g
            v[j] = 0.999 * v[j] + 0.001 * g * g
            step = RATE * (m[j] / (1 - 0.9 ** k)) / (math.sqrt(v[j] / (1 - 0.999 ** k)) + 1e-8)
            if j == len(dim):
                c -= step
            else:
                b[j] = b[j] - step if (b[j] - step) * lean[j] >= 0 else 0.0
    return {"mean": mean, "scale": scale, "weight": b, "bias": c}


def predict(model: dict[str, Any], x: list[float]) -> float:
    return model["bias"] + sum(
        w * (xj - mj) / sj for w, xj, mj, sj in zip(model["weight"], x, model["mean"], model["scale"]) if not math.isnan(xj)
    )


def quantile(values: list[float], q: float) -> float:
    return sorted(values)[min(len(values) - 1, int(q * len(values)))]


def _fold(job: tuple[Any, ...]) -> tuple[Any, list[float]]:
    """Một lần học. `hide_ai=False` để lấy ngưỡng (mô hình đã thấy đủ nguồn AI, như bản dùng thật);
    `hide_ai=True` để đo tỉ lệ bắt trên nguồn AI chưa từng thấy."""
    human, ai, disguised, k, hide_ai = job
    lessons = ai + ai + disguised
    if k == FOLDS:  # không giữ lại phần nào: mô hình cuối
        return fit(weigh(human, 0) + weigh(lessons, 1)), []

    def held_out(rows: list[tuple[str, list[float]]]) -> set[str]:
        names = sorted({a for a, _ in rows})
        random.Random(3).shuffle(names)
        return {a for i, a in enumerate(names) if i % FOLDS == k}

    held, held_ai = held_out(human), held_out(ai) if hide_ai else set()
    model = fit(weigh([r for r in human if r[0] not in held], 0) + weigh([r for r in lessons if r[0] not in held_ai], 1))
    return [predict(model, x) for a, x in human if a in held], [predict(model, x) for a, x in ai if a in held_ai]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--human", required=True)
    ap.add_argument("--post", required=True)
    ap.add_argument("--reply", required=True)
    args = ap.parse_args()
    out = likeness.load_model()
    names = list(likeness.voice_features("một hai ba"))
    human = measure(read(args.human, out["min_words"]))
    raw = {"post": read(args.post, out["min_words"]), "reply": read(args.reply, out["min_words"])}
    groups = {kind: measure(rows) for kind, rows in raw.items()}
    disguised = {kind: [r for change in DISGUISES for r in measure(rows, change)] for kind, rows in raw.items()}

    def typical(rows: list[tuple[str, list[float]]]) -> list[float]:
        weighed = weigh(rows, 0)
        return [round(average(weighed, j), 3) for j in range(len(names))]

    out["features"] = names
    out["typical"] = {
        n: {"human": h, "post": p, "reply": r}
        for n, h, p, r in zip(names, typical(human), typical(groups["post"]), typical(groups["reply"]))
    }
    out["models"] = {}
    jobs = [(kind, k, hide) for kind in groups for hide in (False, True) for k in range(FOLDS + (not hide))]
    with ProcessPoolExecutor() as pool:
        results = dict(zip(jobs, pool.map(_fold, [(human, groups[kind], disguised[kind], k, hide) for kind, k, hide in jobs])))
    for kind, ai in groups.items():
        h = [s for k in range(FOLDS) for s in results[kind, k, False][0]]
        blind_h = [s for k in range(FOLDS) for s in results[kind, k, True][0]]
        a = [s for k in range(FOLDS) for s in results[kind, k, True][1]]
        model: Any = results[kind, FOLDS, False][0]
        ai_at, human_at = quantile(h, 1 - AI_FALSE_ALARM[kind]), quantile(a, HUMAN_MISS[kind])
        out["models"][kind] = {
            **{key: [round(x, 5) for x in model[key]] for key in ("mean", "scale", "weight")},
            "bias": round(model["bias"], 5), "ai_at": round(ai_at, 5), "human_at": round(min(ai_at, human_at), 5),
        }
        out["trained_on"][kind] = {
            "ai_texts": len(ai), "ai_sources": len({src for src, _ in ai}),
            "ai_caught": round(sum(s > quantile(blind_h, 1 - AI_FALSE_ALARM[kind]) for s in a) / len(a), 3),
            "human_flagged": round(sum(s > ai_at for s in h) / len(h), 3),
            "human_cleared": round(sum(s <= min(ai_at, human_at) for s in h) / len(h), 3),
        }
        print(kind, out["trained_on"][kind])
    out["trained_on"].update(human_texts=len(human), human_authors=len({a for a, _ in human}))
    likeness.MODEL_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
