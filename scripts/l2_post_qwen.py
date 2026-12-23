# -*- coding: utf-8 -*-
"""等 Qwen v2 段收尾（链打印 REPAIR 之后）自动出全量回归读数：l2_axes.py → l2_v2_reg.py。

链本身只负责 repair → 换 serve → 下一模型，不跑回归（2026-12-20 查 `l2_chain_v2serial.py` 确认），
所以「今晚 Qwen 全量收尾后一起出 OOS/DM + confidence」需要一个显式触发器，就是这个。

锚点用链日志里的 `REPAIR` 行而不是进程表：13:56 起链一直停在 `CHAIN WAIT`，写进程消失后才会落 REPAIR，
落 REPAIR 说明失败行已用容错解析救回、分数文件到位，此时聚合才不会少算。
超时上限 150 min（Qwen 预计 00:05 前后收尾，留足余量）；超时就退出并说明原因，不静默跑半套。
"""
import io
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "02_数据")
CHAIN_LOG = os.path.join(DATA, "l2_chain_v2serial.log")
DONE_MARK = "REPAIR"
MAX_WAIT_S = 150 * 60
POLL_S = 30
STEPS = (["python", "l2_axes.py", "--models=qwen"],
         ["python", "l2_v2_reg.py", "--src=qwen"])


def log(msg):
    print(time.strftime("%m-%d %H:%M:%S ") + msg, flush=True)


def tail_text(path):
    if not os.path.exists(path):
        return ""
    return io.open(path, encoding="utf-8", errors="replace").read()


def main():
    base = tail_text(CHAIN_LOG).count(DONE_MARK)
    log("锚点：链日志现有 REPAIR %d 次（本轮要等到 %d 次）｜ 等待上限 %.0f min"
        % (base, base + 1, MAX_WAIT_S / 60))
    t0 = time.time()
    while time.time() - t0 < MAX_WAIT_S:
        if tail_text(CHAIN_LOG).count(DONE_MARK) > base:
            log("检测到 Qwen 段 REPAIR 已完成（等待 %.0f min）" % ((time.time() - t0) / 60))
            break
        time.sleep(POLL_S)
    else:
        log("超时退出：没等到 REPAIR 行，回归未跑——查 l2_chain_v2serial.log 与 l2_qwen4_full_v2.log")
        return 3

    time.sleep(20)   # 让 repair 的最后一次落盘完成，别读到半截 CSV
    for cmd in STEPS:
        name = os.path.basename(cmd[1])
        out = os.path.join(DATA, "l2_post_qwen_%s.log" % name.replace(".py", ""))
        log("开始 %s -> %s" % (name, os.path.basename(out)))
        t = time.time()
        with io.open(out, "w", encoding="utf-8") as fh:
            r = subprocess.run(cmd, cwd=HERE, stdout=fh, stderr=subprocess.STDOUT,
                               env=dict(os.environ, PYTHONIOENCODING="utf-8"), timeout=6 * 3600)
        log("%s 退出码 %d，用时 %.1f min" % (name, r.returncode, (time.time() - t) / 60))
        if r.returncode != 0:
            log("⚠ %s 非零退出，后一步不再执行（避免用半套宽表出主表）" % name)
            return r.returncode
    log("全量回归读数已出：l2_v2_reg_table_qwen.csv / l2_v2_oos_dm_qwen.csv / l2_v2_oos_by_year_qwen.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
