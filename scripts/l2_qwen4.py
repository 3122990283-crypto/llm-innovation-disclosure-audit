# -*- coding: utf-8 -*-
"""B12-L2 本地主通道 · 单模型脚本（Qwen4-35B-A3B）—— 一个脚本只管一个模型。

通道: http://127.0.0.1:8080/v1/chat/completions（D:\\Basalt，model alias "qwen4-35b"）
关思考: reasoning_effort="none"
共用件: l2_common.py（PROMPT / segment / parse_into / build_sample / build_full / gates_table）
输出: 数据/l2_local_scores.csv（每调用一行，可断点续跑）、l2_local_gates.csv
用法: python l2_qwen4.py [--limit N] [--full] [--gates]

Gemma-4-26B-A4B 走独立脚本 l2_gemma.py（同 l2_common，不同端口/模型/输出文件）。
**两个模型不在同一个脚本里切换**，避免改错通道或写错文件。
"""
import argparse
import csv
import json
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "02_数据")
sys.path.insert(0, HERE)
import l2_common as C  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

URL = "http://127.0.0.1:8080/v1/chat/completions"
MODEL_ID = "qwen4-35b"
TAG = "Qwen4-35B-A3B"
OUT_SCORES = os.path.join(DATA, "l2_local_scores.csv")
OUT_GATES = os.path.join(DATA, "l2_local_gates.csv")
FIELDS = C.FIELDS
VER = "v1"


_BASE_OUT = (OUT_SCORES, OUT_GATES)


def use_version(v):
    """--prompt 切版本：v2/v3 = 0–100 量程，另写 *_v2/_v3.csv。幂等——切回 v1 会把文件名还原。"""
    global OUT_SCORES, OUT_GATES, VER
    VER = str(v)
    C.set_version(VER)
    OUT_SCORES = C.versioned(_BASE_OUT[0], VER)
    OUT_GATES = C.versioned(_BASE_OUT[1], VER)
    return VER



def _health():
    try:
        d = json.loads(urllib.request.urlopen(URL.rsplit("/v1/", 1)[0] + "/health", timeout=5).read())
        return d.get("loaded") and d.get("status") == "ok"
    except Exception:
        return False


def _post(body, retries=3):
    last = None
    for k in range(retries):
        try:
            req = urllib.request.Request(URL, data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=900) as r:
                return json.loads(r.read()), None
        except Exception as e:
            last = repr(e)[:160]
            time.sleep(3 * (k + 1))
    return None, last


def call_one(row):
    t0 = time.time()
    text = open(row["mda_path"], encoding="utf-8", errors="replace").read()
    seg, kind = C.segment(text)
    body = {"model": MODEL_ID, "temperature": 0, "max_tokens": C.MAX_TOKENS,
            "reasoning_effort": "none",
            "messages": [{"role": "user", "content": C.PROMPT + seg}]}
    rec = {k: "" for k in FIELDS}
    rec.update(row_id=row["row_id"], year=int(row["year"]), sec_code=row["sec_code"],
               model=TAG, raw_len=len(seg))
    o, err = _post(body)
    rec["latency_s"] = round(time.time() - t0, 2)
    if o is None:
        rec["err"] = err
        return rec
    return C.parse_into(rec, o, seg)


def load_done():
    done = set()
    if os.path.exists(OUT_SCORES):
        for r in csv.DictReader(open(OUT_SCORES, encoding="utf-8-sig")):
            if str(r.get("ok")) == "1":
                done.add(r["row_id"])
    return done


def append(rec):
    C.append_row(OUT_SCORES, rec)


def run(limit=None, full=False, workers=4, gold=False):
    if not _health():
        raise SystemExit("Qwen4 Basalt(8080) 未运行：先 D:\\Basalt\\start-basalt.bat")
    smp = C.build_full() if (full or gold) else C.build_sample()
    if gold:
        smp = smp[smp["row_id"].astype(str).isin(C.gold_ids())]
    done = load_done()
    todo = [r for _, r in smp.iterrows() if r["row_id"] not in done]
    if limit:
        todo = todo[:limit]
    print("样本 %d ｜ 已完成 %d ｜ 本次 %d ｜ 模型 %s ｜ prompt %s → %s"
          % (len(smp), len(done), len(todo), TAG, VER, os.path.basename(OUT_SCORES)), flush=True)
    t0 = time.time()
    ok = err = 0
    n = 0
    if workers <= 1:
        for r in todo:
            rec = call_one(r)
            append(rec)
            n += 1
            if str(rec.get("ok")) == "1":
                ok += 1
            else:
                err += 1
            if n % 5 == 0 or n == len(todo):
                el = time.time() - t0
                print("[%d/%d] ok=%d err=%d %.0fs (%.1fs/份) eta=%.0fmin"
                      % (n, len(todo), ok, err, el, el / n, (len(todo) - n) * el / n / 60), flush=True)
    else:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            for rec in ex.map(call_one, todo):
                append(rec)
                n += 1
                if str(rec.get("ok")) == "1":
                    ok += 1
                else:
                    err += 1
                if n % 5 == 0 or n == len(todo):
                    el = time.time() - t0
                    print("[%d/%d] ok=%d err=%d %.0fs (%.1fs/份) eta=%.0fmin"
                          % (n, len(todo), ok, err, el, el / n, (len(todo) - n) * el / n / 60), flush=True)
    print("完成 ok=%d err=%d %.0fs" % (ok, err, time.time() - t0))


def gates():
    return C.gates_table(OUT_SCORES, OUT_GATES, TAG)


def status(workers=4):
    return C.status(OUT_SCORES, os.path.basename(__file__), workers=workers)



def bench(docs=8, workers=(1, 2, 4, 8), port=None, model_id=None, one=None):
    """并发基准：取前 docs 份样本按 workers 各跑一遍（不写正式结果文件，只打印聚合吞吐）。
    port/model_id 只在本函数运行期间改模块变量，返回前恢复——用于 bench 端口（如 16080）。"""
    import time as _t
    global URL, MODEL_ID
    old_url, old_mid = URL, MODEL_ID
    if port:
        URL = "http://127.0.0.1:%d/v1/chat/completions" % port
    if model_id:
        MODEL_ID = model_id
    # 每个 w 用不相交的 docs 份文档（避免同一 prompt 的前缀缓存命中把后面几个 w 测快）
    smp = C.build_sample().sort_values("row_id")
    all_rows = [r for _, r in smp.iterrows()]
    for k, w in enumerate(workers):
        if one and w != one:
            continue
        rows = all_rows[k * docs:(k + 1) * docs] if one is None else all_rows[:docs]
        if not rows:
            continue
        t0 = _t.time()
        with ThreadPoolExecutor(max_workers=w) as ex:
            res = list(ex.map(call_one, rows))
        el = _t.time() - t0
        ok = sum(1 for x in res if str(x.get("ok")) == "1")
        ct = sum(float(x.get("completion_tokens") or 0) for x in res)
        print("workers=%d  docs=%d  ok=%d/%d  壁钟 %.1fs  %.2fs/份  聚合 %.1f tok/s"
              % (w, docs, ok, docs, el, el / docs, ct / el if el else 0), flush=True)
    URL, MODEL_ID = old_url, old_mid


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--gates", action="store_true")
    ap.add_argument("--status", action="store_true", help="只看断点进度/ETA/续跑命令，不发请求")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--bench", type=int, default=None, help="并发基准：前 N 份 × workers∈{1,2,4,8}")
    ap.add_argument("--port", type=int, default=None, help="bench 时改用此端口（不动正式 808x）")
    ap.add_argument("--model-id", default=None, help="bench 时改用此 model id")
    ap.add_argument("--bench-worker", type=int, default=None, help="只跑这一个 worker 档（配合重启服务清缓存）")
    ap.add_argument("--prompt", default="v1", help="v1=绝对锚点(0–1)；v2=相对分档(0–100)；v3=同 v2 但改 rd_stage/distance 判据；另写 *_vN.csv")
    ap.add_argument("--gold", action="store_true", help="只跑金标准 800 份（先对人类分验收再全量）")
    a = ap.parse_args()
    use_version(a.prompt)
    if a.bench:
        bench(a.bench, port=a.port, model_id=a.model_id, one=a.bench_worker)
        raise SystemExit(0)
    if a.status:
        status(a.workers)
        raise SystemExit(0)
    if a.gates:
        gates()
    else:
        run(a.limit, a.full, a.workers, a.gold)
        gates()
