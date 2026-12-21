#!/usr/bin/env bash
# Vercel build for the POC: a static edition in public/.
#
# 1. Try a live run: real feeds and social posts, at most 15 minutes.
# 2. If it fails or brings back no article, publish the offline edition instead.
#    That edition says on the page that its articles and posts are invented examples.
set -uo pipefail

python3 -m venv .venv-build
.venv-build/bin/pip install --quiet --disable-pip-version-check -r requirements.txt
export PYTHONPATH=src
PY=.venv-build/bin/python

rm -rf public
if timeout 900 "$PY" -m newsie.cli poc --live --edition "${NEWSIE_EDITION:-fr}" --out public \
   && "$PY" -c "import json,sys; sys.exit(0 if json.load(open('public/poc.json'))['articles'] > 0 else 1)"; then
  echo "Published the live edition."
else
  echo "Live run failed or found no article; publishing the offline example edition."
  rm -rf public
  "$PY" -m newsie.cli poc --edition "${NEWSIE_EDITION:-fr}" --out public
fi
