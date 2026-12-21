#!/usr/bin/env bash
# Vercel build for the POC: static editions in public/fr/ and public/de/.
#
# 1. Live run of both editions (real feeds and social posts), at most 20 minutes.
#    An edition whose live run finds no article is replaced by its example run.
# 2. If the live run fails as a whole, publish both example editions.
#    Example editions say on the page that their articles and posts are invented.
set -uo pipefail

python3 -m venv .venv-build
.venv-build/bin/pip install --quiet --disable-pip-version-check -r requirements.txt
export PYTHONPATH=src
PY=.venv-build/bin/python

rm -rf public
if timeout 1200 "$PY" -m newsie.cli poc --live --fallback --edition all --max-fetches 250 --out public; then
  echo "Published the editions (live where the feeds answered)."
else
  echo "Live run failed; publishing the example editions."
  rm -rf public
  "$PY" -m newsie.cli poc --edition all --out public
fi
