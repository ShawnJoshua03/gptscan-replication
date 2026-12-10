#!/usr/bin/env bash
# One-time setup for the GPTScan replication (Windows 11 + Git Bash, Linux, macOS).
# Downloads GPTScan (pinned commit), applies this repo's patch, builds a
# Python 3.10 venv, and fetches the Web3Bugs contract sources.
# Needs: git, uv (https://docs.astral.sh/uv/), Java 17+, curl.
set -euo pipefail
cd "$(dirname "$0")"

GPTSCAN_COMMIT=29a174773bd526c32ab7d6a8c78a63870330ccc7

# 1. GPTScan at the commit this replication used, plus the replication patch
if [ ! -d GPTScan ]; then
  git clone https://github.com/GPTScan/GPTScan.git
  git -C GPTScan checkout -q "$GPTSCAN_COMMIT"
  git -C GPTScan apply --whitespace=nowarn ../patches/gptscan.patch
fi

# 2. Python 3.10 venv. The upstream requirements.txt is a raw `pip freeze`
#    that includes OS packages (dbus-python, launchpadlib, ...): drop those.
#    pysha3 does not build on Windows, so falcon is installed without deps and
#    patches/windows/sha3.py stands in for it (falcon only uses keccak_256).
cd GPTScan
[ -d .venv ] || uv venv -p 3.10 .venv -q
if [ -x .venv/Scripts/python.exe ]; then PY=.venv/Scripts/python.exe; SP=.venv/Lib/site-packages
else PY=.venv/bin/python; SP=$(echo .venv/lib/python3.10/site-packages); fi
grep -vE '^(dbus-python|launchpadlib|lazr|wadllib|httplib2|oauthlib|blinker|distro|PyJWT|cryptography|pysha3|install-jdk|zipp|falcon-analyzer)' \
  requirements.txt > ../.req.txt
uv pip install -p "$PY" -q -r ../.req.txt solc-select "setuptools<70" crytic-compile==0.3.3
uv pip install -p "$PY" -q --no-deps "falcon-analyzer@git+https://github.com/MetaTrustLabs/falcon-metatrust@93c1be7914f24e5567ff17da45be6f87b506c069"
cp ../patches/windows/sha3.py "$SP/sha3.py"
# falcon imports asyncio.FastChildWatcher (Unix-only, unused): remove the import
"$PY" -c "import sys; p = sys.argv[1]; s = open(p, encoding='utf-8').read(); open(p, 'w', encoding='utf-8').write(s.replace('from asyncio import FastChildWatcher', '# (unused, Unix-only import removed)', 1))" "$SP/falcon/utils/version.py"
cd ..

# 3. Default solc 0.8.19 (solc-select's own download source returns 403, so
#    run_batch.seed_solc fetches from binaries.soliditylang.org instead)
"GPTScan/$PY" -c "import sys; sys.path.insert(0, 'scripts'); import run_batch; run_batch.seed_solc('0.8.19')"
printf 0.8.19 > GPTScan/.venv/.solc-select/global-version

# 4. Ground-truth labels: data/web3bugs_res_temp0_230723.csv ships with this repo.

# 5. Web3Bugs sources: only the 72 projects in the label sheet (~435 MB)
if [ ! -d w3b/contracts ]; then
  git clone -q --depth 1 --filter=blob:none --no-checkout https://github.com/ZhangZhuoSJTU/Web3Bugs.git w3b
  IDS=$("GPTScan/$PY" scripts/list_projects.py | tr -d '\r')
  # MSYS_NO_PATHCONV: stop Git Bash turning /contracts/5/ into a Windows path
  (cd w3b && MSYS_NO_PATHCONV=1 git -c core.longpaths=true sparse-checkout set --no-cone \
     $(for i in $IDS; do echo "/contracts/$i/"; done) \
     && git -c core.longpaths=true checkout -q)
fi
echo "Setup done: $(ls w3b/contracts | wc -l) Web3Bugs projects."
echo "Next: put your OpenAI key in openai_key.txt, then see README.md."
