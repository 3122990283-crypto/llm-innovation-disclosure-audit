# -*- coding: utf-8 -*-
"""L2 打分共用件（唯一事实源）：提示、切段、样本框、解析、字段表。不调任何模型。

被三个单模型脚本 import：
  l2_qwen4.py  （本地 Basalt 8080，Qwen4-35B-A3B）
  l2_gemma.py  （本地 Basalt 8081，Gemma-4-26B-A4B）
  l2_p0.py     （AIWork 17864，网关跨族校验版，已停用只留档）
改提示词/字段只改这里；任何脚本里都不许再抄一份 PROMPT。
"""
import csv
import json
import os
import re
import sys
import threading

import numpy as np
import pandas as pd

_APPEND_LOCK = threading.Lock()

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "02_数据")
SEED = 20261219
N_PILOT = 60
N_FALLBACK = 2
CAP = 9000
MAX_TOKENS = 1500
CTRL = ["SIZE_w", "LEVERAGE_w", "YSTZ_w", "ROE_w", "XSMLL_w"]
KW = re.compile(r"研发|研制|创新|技术|专利|工艺|算法|软件|数字化|智能|新品|试制|中试|研发人员")

PROMPT_V1 = """你是年报文本编码员。只依据下面文本判断，不使用外部知识，不推断未写出的内容；文本没写的维度一律填 0 或 "none"。
先读编码手册锚点：0=完全未提及；0.25=仅口号式提及无对象无投入；0.5=提及具体研发对象或项目但无量化；0.75=有项目名+投入/人员/阶段等量化信息；1=有可核验的项目、投入、进度或成果指标。

输出严格 JSON（不要 Markdown、不要解释文字、不要代码块围栏），字段：
{"rd_semantic_intensity":0.0,"specificity":0.0,"novelty":0.0,"rd_stage":"none|基础研究|应用开发|中试|商业化","commercialization_distance":0.0,"risk_tone":0.0,"digital_transform":0.0,"confidence":0.0,"evidence":["原文引用1","原文引用2"]}

【文本】
"""

# v2（2026-12-20 用户裁定「换相对分档并全部重跑」）：v1 在全量 18.8k 份上 85–87% 挤进 ≥0.75 档、
# 381 种取值向量里 top-10 占 51.9%，且与切片字数 ρ=0.49（奖励了篇幅）。v2 三处改动：
#   ① 0–100 连续量程 + 写死语料校准配额（85 分以上 ≤10%），破天花板与并列；
#   ② 每字段给「数什么」的判据，明确「字数多 ≠ 分高，只有新增可核验信息才加分」，压长度混淆；
#   ③ commercialization_distance 改为锚在文字可见的进度标志上（v1 里它与字数 ρ=−0.13、与研发强度 ρ=0.00，是噪声）；
#      evidence 要求保留原文全角引号（v1 的 unparsable 全因模型把 “” 写成 ASCII 双引号）。
PROMPT_V2 = """你是年报研发信息披露的编码员。只依据下面文本判断，不使用外部知识，不推断文本没写的东西。

【量程与校准】每项 0–100 整数，必须用满量程。这是一批 A 股年报「研发/创新/技术/数字化」相关段落，
整体写得都很多，因此按下面的语料配额定分（不是按单份文本的绝对好坏）：
- 85–100：同时出现「具体项目名」+「量化投入或人员」+「可核验成果（专利号/软件著作权/审定验收/量产上市/收入）」三者。预计本语料 ≤10%。
- 65–84：点名了具体研发对象或项目，且至少一条量化信息（金额、占比、人数、进度节点、技术指标）。
- 45–64：只提到研发方向/对象名称，没有任何量化。
- 20–44：只有口号（"加大研发投入""坚持自主创新""保持技术领先"），无对象无投入。
- 0–19：该维度在文本里确实没有内容 → 填 0–10，不要客气。
禁止把多份文本都给同一个分数。先数文本里**互相独立的可核验信息条目**再定分：
写得多但反复说同一件事，不加分；字数多 ≠ 分高，只有新增的可核验信息才加分。

【各字段判据】
- rd_semantic_intensity：研发信息披露的信息量。数可核验条目数（项目、金额、人员、进度、成果各算一类，同类重复只算一次）。
- specificity：具体性。有没有落到可指认的对象（项目名、技术名、工艺名、产品名、平台名）。只有行业套话 → ≤20。
- novelty：新颖性。按文字给出的证据分级——
  85–100 有"首次/首创/填补国内空白/国际领先/替代进口/首台(套)/自主可控突破"并给出可核对依托（专利、鉴定、查新）；
  60–84 有"国内先进/行业领先/新一代技术"且有具体技术对象；
  30–59 只写"改进/升级/迭代/优化现有工艺产品"；
  0–29 只有"先进技术/领先水平"等无依据宣称，或完全没提高低。
- rd_stage：文本显示的最新研发阶段，只能取 none|基础研究|应用开发|中试|商业化。判据：已量产/上市/产生收入→商业化；客户验证/试产/小批量/中试线→中试；有在研项目→应用开发；只提前沿探索/机理→基础研究；无→none。
- commercialization_distance：从文本描述的研发内容到批量商业化的距离，0=已量产并产生收入，25=中试/客户验证，50=样品/试产，75=实验室/原理阶段，100=仅概念或未提及。必须与 rd_stage 一致，不要凭印象。
- risk_tone：研发相关风险披露的充分度。点名风险对象(技术失败/管线不及预期/专利纠纷/核心人员流失/研发失败)→40 起，说明影响程度→再+30，给出应对或量化敞口→再+30；通篇无风险表述→0。
- digital_transform：数字化/智能化转型的具体度。出现可指认的系统或场景（ERP/MES/IoT/工业互联网/AI 平台/智能工厂/数据中台）且说明覆盖范围或落地效果→65 起；只有"数字化转型""智能制造"口号→≤30；未涉及→0。
- confidence：你对以上判断的把握，0–100。

【输出】严格 JSON，不要 Markdown、不要解释文字、不要代码块围栏，字段与顺序：
{"rd_semantic_intensity":0,"specificity":0,"novelty":0,"rd_stage":"none","commercialization_distance":100,"risk_tone":0,"digital_transform":0,"confidence":0,"evidence":["原文逐字摘录1","原文逐字摘录2"]}
evidence 规则：必须是原文逐字摘录，保留原文里的全角引号（“ ” 『 』），**严禁替换成英文双引号**；
每条 ≤80 字，2–8 条，且必须能覆盖你给出各分数的依据（写不出依据的字段就把分数降到对应档位）。

【文本】
"""

PROMPT = PROMPT_V1
SCALE = 1.0  # 原始量程：v1=1（0/0.25/0.5/0.75/1），v2/v3=100；parse_into 统一除以 SCALE 落成 0–1

# v3（2026-12-20 用户裁定「改 rd_stage 判据，800 份重跑一次再定」）：v2 的 702 份实测过矫——
# rd_stage 71%（501/702）判成「商业化」，commercialization_distance 均值 .161、只剩 5 种取值（=阶段标签的再编码）。
# 根因：v2 判据写「已量产/上市/产生收入→商业化」，而年报研发段几乎都会顺带写现有产品已实现收入。
# v3 **只改这两个字段的判据**（相对 v2 单变量改动，其余文本逐字相同，用 replace 保证不出意外差异）：
#   ① 阶段只认「文本里最新/在研项目自身」的进度标志，明写公司整体营收不算证据；
#   ② distance 改连续 0–100（不许只用五档），并锚在同一个项目上，让它携带独立于 stage 的信息。
_STAGE_OLD_V2 = ("- rd_stage：文本显示的最新研发阶段，只能取 none|基础研究|应用开发|中试|商业化。"
                 "判据：已量产/上市/产生收入→商业化；客户验证/试产/小批量/中试线→中试；有在研项目→应用开发；"
                 "只提前沿探索/机理→基础研究；无→none。")
_STAGE_NEW_V3 = ("- rd_stage：只看文本里**最新／当前在研的那个项目**推进到哪一步，只能取 none|基础研究|应用开发|中试|商业化。"
                 "判据只用该项目自身的进度标志：\n"
                 "  商业化＝该项目「已量产／已上市销售／取得注册证或审定验收／技术对外转让」；\n"
                 "  中试＝该项目「试产／小批量／客户验证／中试线／工程化」；\n"
                 "  应用开发＝该项目「已立项／正在研发／拟投入」且给出项目名或技术名；\n"
                 "  基础研究＝只提「前沿探索／机理研究／预研」；无研发项目→none。\n"
                 "⚠ 公司整体「主要产品实现销售收入／营业收入增长／已形成批量销售」不是研发项目商业化的证据，"
                 "别据此判商业化。本语料多数年报停在「应用开发」——如果一批全判商业化，一定是判错了。")
_DIST_OLD_V2 = ("- commercialization_distance：从文本描述的研发内容到批量商业化的距离，0=已量产并产生收入，"
                "25=中试/客户验证，50=样品/试产，75=实验室/原理阶段，100=仅概念或未提及。必须与 rd_stage 一致，不要凭印象。")
_DIST_NEW_V3 = ("- commercialization_distance：对上面选定的**同一个在研项目**，估它到批量商业化的距离，"
                "填 0–100 任意整数（不要只给 0/25/50/75/100 五个档）：0=该项目已量产并产生收入；"
                "20–30=客户验证或小批量试产；40–60=已有样品或试产线；70–85=实验室／原理阶段；90–100=仅概念或未提及。"
                "依据只能是文字里该项目的进度标志；同一文本有多个阶段并存时，取该项目链里离量产最近的一步。")

assert _STAGE_OLD_V2 in PROMPT_V2, "v2 的 rd_stage 判据文本已变，v3 的 replace 会静默失效"
assert _DIST_OLD_V2 in PROMPT_V2, "v2 的 commercialization_distance 判据文本已变，v3 的 replace 会静默失效"
PROMPT_V3 = PROMPT_V2.replace(_STAGE_OLD_V2, _STAGE_NEW_V3).replace(_DIST_OLD_V2, _DIST_NEW_V3)


def set_version(v):
    """切换提示词版本（同时改量程归一化系数）。输出文件由脚本自己加 _v2/_v3 后缀，防止多版混写。"""
    global PROMPT, SCALE
    m = re.search(r"(\d+)", str(v).lower())
    n = int(m.group(1)) if m else 1
    PROMPT = {1: PROMPT_V1, 2: PROMPT_V2}.get(n, PROMPT_V3)
    SCALE = 1.0 if n == 1 else 100.0
    return n


def versioned(path, v):
    """按提示词版本给结果文件加/去 _vN 后缀：一个 CSV 只装一个版本（量程/判据不同，混了聚合就错）。
    幂等——对同一版本重复调用不会叠出 _v2_v3，切回 v1 会还原原始文件名。"""
    d, f = os.path.split(path)
    stem, ext = os.path.splitext(f)
    while re.search(r"_v\d+$", stem):          # 剥掉任何叠层后缀，保证幂等
        stem = re.sub(r"_v\d+$", "", stem)
    m = re.search(r"(\d+)", str(v).lower())
    if m and m.group(1) != "1":
        stem += "_v" + m.group(1)
    return os.path.join(d, stem + ext)

NUM_FIELDS = ["rd_semantic_intensity", "specificity", "novelty",
              "commercialization_distance", "risk_tone", "digital_transform", "confidence"]
STAGES = {"none", "基础研究", "应用开发", "中试", "商业化"}
FIELDS = ["row_id", "year", "sec_code", "model", "ok", "err",
          "rd_semantic_intensity", "specificity", "novelty", "rd_stage",
          "commercialization_distance", "risk_tone", "digital_transform", "confidence",
          "evidence_n", "evidence_verbatim", "evidence_norm",
          "prompt_tokens", "completion_tokens", "finish_reason", "latency_s",
          "raw_len", "raw_head", "raw"]
SAMPLE_COLS = ["row_id", "year", "sec_code", "industry", "RD_INTENSITY_w", "SIZE_w",
               "q_rdi", "stratum", "input_kind", "chars_seg", "mda_path"]
OUT_SAMPLE = os.path.join(DATA, "l2_p0_sample.csv")     # 60 份 P0 试点样本（三脚本共用）
OUT_FULL = os.path.join(DATA, "l2_full_sample.csv")     # 21,255 行 L2 全量框
OUT_GOLD = os.path.join(DATA, "l2_gold_sample.csv")     # 金标准 800 份（人类 F1–F7 同尺）


def gold_ids():
    """金标准 800 份的 row_id：v2 提示词先在这批上对人类分验收，过了再决定全量重跑。"""
    ids = set()
    with open(OUT_GOLD, encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            ids.add(str(r["row_id"]))
    return ids



def _norm(s):
    return re.sub(r"[\s“”\"'‘’]", "", str(s))


def status(scores_csv, script, total=None, workers=4):
    """断点续跑状态：已写/已完成/待补/ETA + 可直接粘贴的续跑命令。
    判据只用 ok==1 的行（unparsable 行会在下次运行自动补跑，因为 load_done 只认 ok==1）。"""
    if not os.path.exists(scores_csv):
        print("尚无结果文件 %s —— 直接跑 `python %s --full`" % (os.path.basename(scores_csv), script))
        return {}
    s = pd.read_csv(scores_csv, encoding="utf-8-sig", dtype={"row_id": str, "sec_code": str})
    s = s[s["row_id"].astype(str).str.startswith("L2_")]  # P0 的 P%03d 不混进全量口径
    s["ok"] = pd.to_numeric(s["ok"], errors="coerce").fillna(0).astype(int)
    if total is None:
        total = len(build_full())
    n_done, n_ok = len(s), int(s["ok"].sum())
    todo = total - n_ok
    lat = pd.to_numeric(s["latency_s"], errors="coerce").dropna()
    per = float(lat.median()) / max(workers, 1) if len(lat) else float("nan")
    eta_h = todo * per / 3600.0
    print("文件 %s ｜ 全量框 %d ｜ 已写 %d ｜ ok %d ｜ 待跑 %d（含失败重跑）"
          % (os.path.basename(scores_csv), total, n_done, n_ok, todo))
    if len(lat):
        print("单请求延时中位 %.1fs ÷ %d 并发 = %.2fs/份 → 剩余 %d 份 ≈ **%.1f h**"
              % (lat.median(), workers, per, todo, eta_h))
    print("续跑命令（幂等，只补没成功的）: cd 数据/scripts && PYTHONIOENCODING=utf-8 python %s --full --workers %d"
          % (script, workers))
    return {"total": total, "written": n_done, "ok": n_ok, "todo": todo,
            "s_per_doc": per, "eta_h": eta_h}


def append_row(path, rec):
    """并发安全落一行：4 线程各开各的句柄写同一个文件会互插半行，加锁串行化。"""
    with _APPEND_LOCK:
        new = not os.path.exists(path)
        with open(path, "a", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, fieldnames=FIELDS)
            if new:
                w.writeheader()
            w.writerow({k: rec.get(k, "") for k in FIELDS})


def segment(t, cap=CAP):
    ps = [x.strip() for x in re.split(r"\n+", t) if len(x.strip()) > 30]
    keep = "".join(x for x in ps if KW.search(x))
    if len(keep) < 200:
        return t[:cap], "fallback_head"
    return keep[:cap], "rd_kw"


def _salvage(t):
    """严格 JSON 失败时的兜底：逐字段正则抽取。
    实测失败主因是模型把原文全角引号写成 ASCII "（temp=0 重跑输出不变，只能容错）。"""
    out = {}
    for f in NUM_FIELDS:
        m = re.search(r'"%s"\s*:\s*"?(-?[0-9.]+)"?' % f, t)
        if m:
            try:
                out[f] = float(m.group(1))
            except ValueError:
                pass
    m = re.search(r'"rd_stage"\s*:\s*"([^"]*)"', t)
    if m:
        out["rd_stage"] = m.group(1)
    m = re.search(r'"evidence"\s*:\s*\[(.*)\]', t, re.S)
    if m:
        body = m.group(1).strip().strip("[]")
        items = [re.sub(r'^\s*"?\s*|\s*"?\s*$', "", x).strip() for x in re.split(r'",\s*"', body)]
        out["evidence"] = [x for x in items if x]
    got = sum(1 for f in NUM_FIELDS if f in out)
    return out if got >= 5 else None


def parse_reply(txt):
    """从 content 抽 JSON（去围栏 → 严格 loads → 取第一个 {...} → 逐字段兜底）。返回 dict 或 None。"""
    t = (txt or "").strip()
    t = re.sub(r"^```(?:json)?\s*", "", t)
    t = re.sub(r"\s*```$", "", t)
    cands = [t]
    m = re.search(r"\{.*\}", t, re.S)
    if m:
        cands.append(m.group(0))
    for cand in cands:
        try:
            j = json.loads(cand)
        except Exception:
            continue
        if isinstance(j, dict):
            return j
    return _salvage(t)


def _frame():
    """L2 分析框：可回归 ∩ 有 MD&A 文本 = 21,255 行。"""
    sys.path.insert(0, HERE)
    from horse_race3 import load
    df = load()
    base = df.dropna(subset=["YSTZ_t1", "Fin", "RDI"] + CTRL + ["industry"]).copy()
    md = pd.read_csv(os.path.join(DATA, "mda_len.csv"), encoding="utf-8-sig", dtype={"sec_code": str})
    md["sec_code"] = md["sec_code"].str.zfill(6)
    md = md[["year", "sec_code", "path", "chars_seg9", "kind"]].rename(
        columns={"path": "mda_path", "chars_seg9": "chars_seg", "kind": "input_kind"})
    fr = base.merge(md, on=["year", "sec_code"], how="inner")
    assert len(fr) == 21255, len(fr)
    return fr


def build_sample():
    """P0 60 份分层样本（25 格 × 2–3 + 2 fallback），已落盘则直接读。"""
    if os.path.exists(OUT_SAMPLE):
        return pd.read_csv(OUT_SAMPLE, encoding="utf-8-sig", dtype={"sec_code": str})
    fr = _frame()
    fr["q_rdi"] = fr.groupby("year")["RD_INTENSITY_w"].transform(
        lambda x: pd.qcut(x.rank(method="first"), 5, labels=False))
    fr["stratum"] = fr["year"].astype(str) + "_Q" + (fr["q_rdi"] + 1).astype(str)
    rng = np.random.default_rng(SEED)
    fb = fr[fr["input_kind"] != "rd_kw"]
    pick_fb = fb.iloc[rng.choice(len(fb), size=N_FALLBACK, replace=False)].copy()
    fr2 = fr.drop(index=pick_fb.index)
    cells = fr2.groupby("stratum").size().sort_index()
    quota = cells / cells.sum() * (N_PILOT - N_FALLBACK)
    alloc = np.floor(quota).astype(int)
    rem = (quota - alloc).sort_values(ascending=False)
    for k in rem.index[: (N_PILOT - N_FALLBACK) - int(alloc.sum())]:
        alloc[k] += 1
    picks = []
    for s, n in alloc.items():
        g = fr2[fr2["stratum"] == s]
        if n > 0:
            picks.append(g.iloc[rng.choice(len(g), size=min(n, len(g)), replace=False)])
    pick = pd.concat(picks + [pick_fb], ignore_index=False)
    assert len(pick) == N_PILOT, len(pick)
    pick = pick.sort_values(["year", "sec_code"]).reset_index(drop=True)
    pick["row_id"] = ["P%03d" % (i + 1) for i in range(len(pick))]
    out = pick[SAMPLE_COLS].copy()
    out.to_csv(OUT_SAMPLE, index=False, encoding="utf-8-sig")
    print("P0 样本：%d 行，%d 格（25 格＋fallback %d）；fallback=%d"
          % (len(out), out["stratum"].nunique(), N_FALLBACK, (out.input_kind != "rd_kw").sum()))
    return out


def build_full():
    """L2 分析框 21,255 行（行号 L2_00001…），已落盘则直接读。"""
    if os.path.exists(OUT_FULL):
        return pd.read_csv(OUT_FULL, encoding="utf-8-sig", dtype={"sec_code": str})
    fr = _frame().sort_values(["year", "sec_code"]).reset_index(drop=True)
    fr["row_id"] = ["L2_%05d" % (i + 1) for i in range(len(fr))]
    out = fr[["row_id", "year", "sec_code", "industry", "RD_INTENSITY_w", "SIZE_w",
              "input_kind", "chars_seg", "mda_path"]]
    out.to_csv(OUT_FULL, index=False, encoding="utf-8-sig")
    return out


def parse_into(rec, o, seg):
    """把一次 chat.completion 响应写进 rec（两脚本共用，行为完全一致）。"""
    msg = o["choices"][0]["message"]
    txt = msg.get("content") or ""
    u = o.get("usage") or {}
    rec["prompt_tokens"] = u.get("prompt_tokens", "")
    rec["completion_tokens"] = u.get("completion_tokens", "")
    rec["finish_reason"] = o["choices"][0].get("finish_reason", "")
    rec["raw"] = txt
    rec["raw_head"] = txt[:200].replace("\n", " ")
    j = parse_reply(txt)
    if not isinstance(j, dict):
        rec["err"] = "unparsable"
        return rec
    miss = [f for f in NUM_FIELDS if f not in j]
    if "rd_stage" not in j or "evidence" not in j:
        miss.append("rd_stage/evidence")
    rec["ok"] = 1 if not miss else 0
    if miss:
        rec["err"] = "missing:" + ",".join(miss)
    for f in NUM_FIELDS:
        v = j.get(f, "")
        try:
            v = float(v) / SCALE
        except Exception:
            v = ""
        rec[f] = v if (v == "" or 0 <= v <= 1.0000001) else ""
    rec["rd_stage"] = str(j.get("rd_stage", "")).strip().lower()
    ev = j.get("evidence") or []
    if isinstance(ev, str):
        ev = [ev]
    ev = [str(x) for x in ev if str(x).strip()]
    rec["evidence_n"] = len(ev)
    n_in = sum(1 for e in ev if e.strip() and e.strip() in seg)
    n_nm = sum(1 for e in ev if e.strip() and _norm(e) in _norm(seg))
    rec["evidence_verbatim"] = 1 if (ev and n_in > 0) else 0
    rec["evidence_norm"] = 1 if (ev and n_nm > 0) else 0
    if rec["finish_reason"] == "length":
        rec["ok"] = 0
        rec["err"] = (str(rec.get("err", "")) + "|max_tokens_burned").strip("|")
    return rec


def gates_table(scores_csv, gates_csv, tag):
    """读一个模型的结果文件，打印并落盘闸门表。两个模型各调各的文件，不会串。"""
    s = pd.read_csv(scores_csv, encoding="utf-8-sig", dtype={"sec_code": str, "row_id": str})
    s = s.drop_duplicates(subset=["row_id"], keep="last")
    s["ok"] = pd.to_numeric(s["ok"], errors="coerce").fillna(0).astype(int)
    n = len(s)
    print("%s：n=%d  ok=%d (%.1f%%)  unparsable=%d  burned=%d"
          % (tag, n, s["ok"].sum(), 100 * s["ok"].mean(),
             (s["err"].astype(str) == "unparsable").sum(),
             s["err"].astype(str).str.contains("max_tokens_burned", na=False).sum()))
    print("evidence 逐字可查率 %.3f ｜ 规范化 %.3f ｜ completion 中位 %.0f ｜ 延时中位 %.1fs"
          % (s["evidence_verbatim"].astype(float).mean(), s["evidence_norm"].astype(float).mean(),
             pd.to_numeric(s["completion_tokens"], errors="coerce").median(), s["latency_s"].median()))
    rows = []
    for f in NUM_FIELDS:
        v = pd.to_numeric(s[f], errors="coerce")
        rows.append({"field": f, "n": int(v.notna().sum()), "mean": round(float(v.mean()), 3),
                     "share_top2": round(float((v >= 0.75).mean()), 3)})
    pd.DataFrame(rows).to_csv(gates_csv, index=False, encoding="utf-8-sig")
    print(pd.DataFrame(rows).to_string(index=False))
    print("rd_stage 分布:", s["rd_stage"].value_counts().to_dict())
    return s
