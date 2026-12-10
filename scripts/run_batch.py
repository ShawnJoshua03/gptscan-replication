"""Run GPTScan over Web3Bugs projects for one model and one repeat (Windows, Linux, macOS).

Usage:
  python run_batch.py --model gpt-3.5-turbo --run 1 [--workers 4] [--dry-run] [ids...]

The OpenAI key is read from openai_key.txt in the repository root (one line,
never printed or logged; the file is git-ignored). --dry-run makes every LLM call fail at once
(GPTSCAN_DRYRUN=1), to test the harness without a key or spending money.

No project builds in this version: GPTScan compiles single-file projects itself;
for framework projects its compile fails and the falcon-based static checks
(find_data_dependency, first_deposit_check, is_arg_taint) return "no bug".
That is GPTScan's own behaviour on a compile failure; report it as a deviation.

Writes runs/<model>/run<k>/<id>.json (+ .metadata.json, .failures.log, .log)
and appends one line per project to summary.jsonl. A project with LLM
failures is marked "llm_failures" and is not scored as clean.
"""
import argparse, csv, json, os, re, shutil, subprocess, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent  # repository root
GPTSCAN = BASE / "GPTScan"
SRC = BASE / "w3b" / "contracts"
CSV = BASE / "data" / "web3bugs_res_temp0_230723.csv"  # authors' 2023 label sheet
KEY_FILE = BASE / "openai_key.txt"
OUT_ROOT = BASE / "runs"
IS_WIN = os.name == "nt"
VENV_BIN = GPTSCAN / ".venv" / ("Scripts" if IS_WIN else "bin")
VENV_PY = VENV_BIN / ("python.exe" if IS_WIN else "python")
SOLC_PLATFORM = {"nt": "windows-amd64"}.get(os.name) or (
    "macosx-amd64" if os.uname().sysname == "Darwin" else "linux-amd64")
SKIP = {"node_modules", "lib", "artifacts", "cache", "abi", "test", "tests", "mocks"}


def project_ids():
    ids = []
    for r in csv.DictReader(open(CSV, encoding="utf-8-sig")):
        m = re.match(r"^\s*(\d+)", r["Project Name"] or "")
        if m and (r["TP"] or "0").strip().isdigit():
            ids.append(m.group(1))
    return ids


def count_loc(root: Path) -> int:
    n = 0
    for p in root.rglob("*.sol"):
        if p.is_file() and not (SKIP & {x.lower() for x in p.parts}):
            n += sum(1 for line in p.read_text(errors="ignore").splitlines() if line.strip())
    return n


def pin_solc(root: Path):
    """Single-file project: pin solc to its pragma (newest patch for ^ ranges)."""
    sols = list(root.glob("*.sol"))
    if len(sols) != 1:
        return None
    text = sols[0].read_text(errors="ignore")
    m = re.search(r"pragma solidity\s*([\^>=~]*)\s*(\d+)\.(\d+)\.(\d+)", text)
    if not m:
        return None
    latest = {"0.4": "0.4.26", "0.5": "0.5.17", "0.6": "0.6.12", "0.7": "0.7.6", "0.8": "0.8.19"}
    exact = ".".join(m.groups()[1:])
    v = exact if m.group(1) in ("", "=") else latest.get(f"{m.group(2)}.{m.group(3)}", exact)
    seed_solc(v)
    return v


SOLC_DIR = GPTSCAN / ".venv" / ".solc-select" / "artifacts"
_LIST = None


def seed_solc(v):
    """Download solc v into solc-select's dir (its own GitHub source returns 403)."""
    global _LIST
    import urllib.request
    dst = SOLC_DIR / f"solc-{v}" / f"solc-{v}"
    if dst.exists() and dst.stat().st_size:
        return
    base = f"https://binaries.soliditylang.org/{SOLC_PLATFORM}/"
    def get(url):  # the server rejects Python's default User-Agent (403)
        req = urllib.request.Request(url, headers={"User-Agent": "curl/8.0"})
        return urllib.request.urlopen(req).read()
    if _LIST is None:
        _LIST = json.loads(get(base + "list.json"))["releases"]
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(".part")
    tmp.write_bytes(get(base + _LIST[v]))
    if not IS_WIN:
        tmp.chmod(0o755)
    tmp.replace(dst)


def run_one(pid, args, outdir: Path, key: str):
    root = SRC / pid
    res = {"id": pid, "model": args.model, "run": args.run}
    out_json = outdir / f"{pid}.json"
    faillog = outdir / f"{pid}.failures.log"
    faillog.unlink(missing_ok=True)
    # private copy of src/: GPTScan writes callgraph.json and output/ into its cwd
    work_src = Path(tempfile.mkdtemp(prefix=f"gptscan-{pid}-")) / "src"
    shutil.copytree(GPTSCAN / "src", work_src)
    env = {**os.environ,
           "VIRTUAL_ENV": str(GPTSCAN / ".venv"),
           "PATH": f"{VENV_BIN}{os.pathsep}{os.environ['PATH']}",
           "PYTHONIOENCODING": "utf-8",
           "PYTHONUTF8": "1",  # open() defaults to cp1252 on Windows; sources are UTF-8
           "GPTSCAN_MODEL": args.model,
           "GPTSCAN_FAILLOG": str(faillog)}
    v = pin_solc(root)
    if v:
        env["SOLC_VERSION"] = v
        res["solc"] = v
    if args.dry_run:
        env["GPTSCAN_DRYRUN"] = "1"
    if args.prompt != "default":
        env["GPTSCAN_PROMPT"] = args.prompt
    t0 = time.time()
    with open(outdir / f"{pid}.log", "w", encoding="utf-8") as log:
        try:
            p = subprocess.run([str(VENV_PY), "main.py",
                                "-s", str(root), "-o", str(out_json), "-k", key],
                               cwd=work_src, env=env, stdout=log, stderr=subprocess.STDOUT,
                               timeout=args.timeout)
            res["exit"] = p.returncode
        except subprocess.TimeoutExpired:
            res["exit"] = "timeout"
    shutil.rmtree(work_src.parent, ignore_errors=True)
    res["wall_s"] = round(time.time() - t0, 1)
    res["loc"] = count_loc(root)
    logtext = (outdir / f"{pid}.log").read_text(encoding="utf-8", errors="ignore")
    res["compiled"] = "Compile failed" not in logtext
    meta_p = Path(str(out_json) + ".metadata.json")
    if meta_p.exists():
        meta = json.loads(meta_p.read_text())
        for k in ("used_time", "vul_before_static", "vul_after_static", "vul_after_merge",
                  "token_sent", "token_received", "estimated_cost"):
            res[k] = meta.get(k)
    nfail = sum(1 for _ in open(faillog)) if faillog.exists() else 0
    res["llm_failures"] = nfail
    res["status"] = ("no_output" if not out_json.exists() else
                     "llm_failures" if nfail else "clean")
    print(json.dumps(res), flush=True)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="gpt-3.5-turbo")
    ap.add_argument("--run", type=int, default=1)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--timeout", type=int, default=3600)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--prompt", choices=["default", "explain"], default="default",
                    help="property-question prompt; 'explain' asks for reasoning before the yes/no")
    ap.add_argument("ids", nargs="*")
    args = ap.parse_args()
    if args.dry_run:
        key = "sk-dryrun"
    else:
        key = KEY_FILE.read_text(encoding="utf-8").strip()
        if not key.startswith("sk-"):
            raise SystemExit(f"{KEY_FILE} does not contain an OpenAI key (should start with sk-)")
    ids = args.ids or project_ids()
    tag = args.model + ("-explain" if args.prompt == "explain" else "") + ("-dryrun" if args.dry_run else "")
    outdir = OUT_ROOT / tag / f"run{args.run}"
    outdir.mkdir(parents=True, exist_ok=True)

    def safe(i):
        try:
            return run_one(i, args, outdir, key)
        except Exception as e:  # one broken project must not stop the batch
            r = {"id": i, "model": args.model, "run": args.run, "status": "harness_error",
                 "error": f"{type(e).__name__}: {e}"[:300], "llm_failures": 0}
            print(json.dumps(r), flush=True)
            return r

    with ThreadPoolExecutor(max_workers=args.workers) as ex, \
            open(outdir / "summary.jsonl", "a", encoding="utf-8") as summ:
        for res in ex.map(safe, ids):
            summ.write(json.dumps(res) + "\n"); summ.flush()


if __name__ == "__main__":
    main()
