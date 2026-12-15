"""AI 태깅: 작업 지침 생성 → (작업자가 태깅) → 병합 → 블라인드 검증 → 그룹별 집계.

태그 출력 형식 (입력 1줄당 1줄):   번호|코드+,코드-,...|플래그;플래그
  예) 12|PR-,MO-,CR+|cp:w;comp=Genshin
파일 위치 (work/tagging/out/)
  pilot_tags.txt      파일럿 태그 — 사람이 전수 검토·수정한 최종본 (검증의 기준)
  chunk_N_tags.txt    본 표본 태그 (병렬 작업자)
  verify_tags.txt     파일럿 일부를 원본 태그를 보지 않은 다른 작업자가 다시 태깅한 것
"""

import json
import re
from collections import Counter, defaultdict

from .config import ROOT
from .io import write_csv, write_dicts


def _codes(project):
    return [(c["code"], c["name"]) for c in project.tagging["codes"]]


def _parse(line, valid):
    parts = (line.rstrip("\n").split("|") + ["", ""])[:3]
    idx, cats, flags = parts
    tags = set()
    for c in cats.split(","):
        c = c.strip()
        if len(c) >= 2 and c[:-1] in valid and c[-1] in "+-":
            tags.add((c[:-1], c[-1]))
    fl = {}
    for x in flags.split(";"):
        x = x.strip()
        if not x:
            continue
        for sep in ("=", ":"):
            if sep in x:
                k, v = x.split(sep, 1)
                fl[k] = v
                break
        else:
            fl[x] = True
    return int(idx), tags, fl


def _load(path, valid):
    out = {}
    if not path.exists():
        return out
    for line in path.open(encoding="utf-8"):
        head = line.split("|")[0].strip()
        if head.isdigit():
            i, t, f = _parse(line, valid)
            out[i] = (t, f)
    return out


def prompt(project):
    codes = _codes(project)
    flags = project.tagging.get("flags", [])
    tpl = (ROOT / "prompts" / "agent_instructions.md").read_text(encoding="utf-8")
    code_table = "\n".join(f"| {c} | {n} |" for c, n in codes)
    flag_table = "\n".join(f"| `{f['key']}` | {f['format']} | {f['meaning']} |" for f in flags)
    text = (tpl.replace("{title}", project.title)
               .replace("{codebook}", str(ROOT / project.tagging["codebook"]))
               .replace("{code_table}", code_table)
               .replace("{flag_table}", flag_table)
               .replace("{examples}", project.tagging.get("examples", "").strip()))
    out = project.work_dir / "tagging" / "AGENT_INSTRUCTIONS.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(f"작업 지침: {out}")


def verify(project):
    valid = {c for c, _ in _codes(project)}
    base = project.work_dir / "tagging" / "out"
    P = _load(base / "pilot_tags.txt", valid)
    V = _load(base / "verify_tags.txt", valid)
    ids = [i for i in V if i in P]
    if not ids:
        print("검증 파일이 없거나 파일럿과 겹치는 번호가 없습니다.")
        return None
    tp, fp, fn = Counter(), Counter(), Counter()
    exact, jac = 0, []
    for i in ids:
        a, b = P[i][0], V[i][0]
        exact += a == b
        u = a | b
        jac.append(len(a & b) / len(u) if u else 1.0)
        for t in a & b:
            tp[t[0]] += 1
        for t in b - a:
            fp[t[0]] += 1
        for t in a - b:
            fn[t[0]] += 1

    def f1(t, p, n):
        return 2 * t / (2 * t + p + n) if t + p + n else ""

    micro = f1(sum(tp.values()), sum(fp.values()), sum(fn.values()))
    rows = [["(전체 micro)", len(ids), round(micro, 3), round(exact / len(ids), 3), round(sum(jac) / len(jac), 3)]]
    for c, name in _codes(project):
        s = f1(tp[c], fp[c], fn[c])
        rows.append([f"{c} {name}", tp[c] + fn[c], round(s, 3) if s != "" else "", "", ""])
    write_csv(project.results_dir / "tagging_verify.csv", ["항목", "기준 태그 수", "F1", "완전 일치", "평균 자카드"], rows)
    print(f"[블라인드 검증] n={len(ids)} micro-F1={micro:.2f} 완전일치={exact / len(ids):.1%} 자카드={sum(jac) / len(jac):.2f}")
    weak = [r for r in rows[1:] if r[2] != "" and r[2] < 0.75 and r[1] >= 10]
    if weak:
        print("  F1 0.75 미만 (단독 결론 금지): " + ", ".join(f"{r[0]} {r[2]}" for r in weak))
    return micro


def merge(project):
    valid = {c for c, _ in _codes(project)}
    base = project.work_dir / "tagging"
    S = json.load((base / "sample.json").open(encoding="utf-8"))
    tags = {}
    tags.update(_load(base / "out" / "pilot_tags.txt", valid))
    for p in sorted((base / "out").glob("chunk_*_tags.txt")):
        tags.update(_load(p, valid))
    rows, miss = [], 0
    for r in S:
        if r["idx"] not in tags:
            miss += 1
            continue
        t, f = tags[r["idx"]]
        r = dict(r)
        r["tags"] = sorted(f"{c}{s}" for c, s in t)
        r["flags"] = f
        rows.append(r)
    json.dump(rows, (base / "tagged_all.json").open("w", encoding="utf-8"), ensure_ascii=False)
    print(f"[병합] {len(rows)}건, 누락 {miss}건")
    return rows


def aggregate(project, rows):
    codes = _codes(project)
    flag_keys = [f["key"] for f in project.tagging.get("flags", [])]
    labels = {g["name"]: g.get("label", g["name"]) for g in project.sampling.get("groups", [])}
    by = defaultdict(list)
    for r in rows:
        by[r["group"]].append(r)
    out = []
    for g in sorted(by):
        rs = by[g]
        content = [r for r in rs if not r["flags"].get("generic")]
        n = len(content)
        row = {"group": g, "label": labels.get(g, labels.get(g.rsplit("_", 1)[0], g)), "n": len(rs), "n_content": n}
        for c, _ in codes:
            for s in "+-":
                row[f"{c}{s}"] = round(sum(f"{c}{s}" in r["tags"] for r in content) / n, 3) if n else ""
        for k in flag_keys:
            row[f"flag_{k}"] = round(sum(bool(r["flags"].get(k)) for r in rs) / len(rs), 3)
        out.append(row)
    write_dicts(project.results_dir / "group_category_rates.csv", out)
    names = dict(codes)
    for row in out:
        neg = sorted(((k, v) for k, v in row.items() if k[:-1] in names and k[-1] == "-" and v), key=lambda x: -x[1])[:4]
        print(f"{row['label']} (n={row['n_content']}) 불만 상위: " + ", ".join(f"{names[k[:-1]]} {v:.0%}" for k, v in neg))


def run(project):
    verify(project)
    rows = merge(project)
    if rows:
        aggregate(project, rows)
