"""Score GPTScan batch runs against the authors' Web3Bugs labels.

Usage:
  python score_run.py                        # 2023 sheet only
  python score_run.py runs/<model>/run1 ...  # plus runs

Granularity: (project, bug type). The label CSV gives bug *types* per project,
not code locations, so this is the finest level scorable automatically:
  truth(p)     = TP-Type + FN-Type codes (incl. "(new)" bugs the paper counted)
  2023 pred(p) = TP-Type + FP-Type codes
  run pred(p)  = rule codes GPTScan emitted for p
A predicted type outside truth(p) that was NOT a 2023 FP is listed under
NEEDS_TRIAGE (possibly a real bug nobody labelled). It counts as FP until
checked by hand. Projects with LLM failures are excluded and listed.
"""
import csv, json, re, sys
from pathlib import Path

CSV = Path(__file__).resolve().parent.parent / "GPTScan-Web3Bugs" / "web3bugs_res_temp0_230723.csv"
RULE_TO_CODE = {
    "approval-not-clear": "ANC", "first-deposit": "FD", "insecure-buying-behavior": "FLB",
    "price-manipulation": "FLP", "insecure-vote-calculation": "FLV", "front-running": "FR",
    "no-slippage-limit-check": "SP", "unauthorized-transfer": "UT",
    "wrong-order-checkpoint": "WOC", "wrong-order-interest": "WOI",
}
CODES = set(RULE_TO_CODE.values())


def codes(cell):
    return {c for c in re.findall(r"[A-Z]{2,3}", cell or "") if c in CODES}


def load_labels():
    lab = {}
    for r in csv.DictReader(open(CSV, encoding="utf-8-sig")):
        m = re.match(r"^\s*(\d+)", r["Project Name"] or "")
        if not m or not (r["TP"] or "0").strip().isdigit():
            continue
        tp, fp, fn = codes(r["TP-Type"]), codes(r["FP-Type"]), codes(r["FN-Type"])
        lab[m.group(1)] = {"truth": tp | fn, "pred2023": tp | fp, "fp2023": fp}
    return lab


def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def score(pred, lab, ids):
    tp = fp = fn = 0
    triage = []
    for i in ids:
        t, pr = lab[i]["truth"], pred.get(i, set())
        tp += len(t & pr); fn += len(t - pr)
        for c in pr - t:
            fp += 1
            if c not in lab[i]["fp2023"]:
                triage.append(f"{i}:{c}")
    return tp, fp, fn, triage


def load_run(d: Path):
    pred, status = {}, {}
    for line in open(d / "summary.jsonl", encoding="utf-8"):
        s = json.loads(line); status[s["id"]] = s  # last line per id wins (reruns)
    for i, s in status.items():
        f = d / f"{i}.json"
        if s["status"] == "clean" and f.exists():
            pred[i] = {RULE_TO_CODE.get(r["code"], r["code"]) for r in json.load(open(f))["results"]}
    return pred, status


def fmt(name, tp, fp, fn):
    p, r, f = prf(tp, fp, fn)
    return f"{name:<28} TP={tp:<3} FP={fp:<3} FN={fn:<3} P={p:6.2%} R={r:6.2%} F1={f:6.2%}"


if __name__ == "__main__":
    lab = load_labels()
    all_ids = sorted(lab, key=int)
    base = {i: lab[i]["pred2023"] for i in all_ids}
    print(f"{len(all_ids)} projects, {sum(len(v['truth']) for v in lab.values())} (project,type) bugs\n")
    print(fmt("2023 sheet (all projects)", *score(base, lab, all_ids)[:3]))
    for d in map(Path, sys.argv[1:]):
        pred, status = load_run(d)
        clean = [i for i in all_ids if i in pred]
        bad = [i for i in all_ids if i not in pred]
        tp, fp, fn, triage = score(pred, lab, clean)
        print(f"\n{d}  clean={len(clean)}/{len(all_ids)}" + (f"  excluded={bad}" if bad else ""))
        print("  " + fmt("2023 sheet (same projects)", *score(base, lab, clean)[:3]))
        print("  " + fmt("this run", tp, fp, fn))
        if triage:
            print(f"  NEEDS_TRIAGE ({len(triage)}): {' '.join(triage)}")
        loc = sum(status[i].get("loc") or 0 for i in clean)
        secs = sum(status[i].get("used_time") or 0 for i in clean)
        tok = sum((status[i].get("token_sent") or 0) + (status[i].get("token_received") or 0) for i in clean)
        if loc:
            print(f"  {loc} LOC, {secs/60:.1f} min, {secs/(loc/1000):.1f} s/kLOC, "
                  f"{tok/(loc/1000):.0f} tokens/kLOC, {tok:.0f} tokens total")
        bs = sum(status[i].get("vul_before_static") or 0 for i in clean)
        as_ = sum(status[i].get("vul_after_static") or 0 for i in clean)
        if bs:
            print(f"  static check: {bs} -> {as_} candidates ({(bs-as_)/bs:.0%} removed)")
