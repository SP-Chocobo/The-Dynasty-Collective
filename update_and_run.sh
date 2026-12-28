#!/usr/bin/env bash
# Pulls the latest code from GitHub, installs any new/changed dependencies, and
# launches the app — run this instead of `streamlit run app.py` directly if you
# want to stay current with what's been pushed.
#
# Your own data (data/, .env) is never touched by this — it's all gitignored,
# so pulling new code never overwrites your chat history, decision log, or keys.
set -e
cd "$(dirname "$0")"

echo "Pulling latest changes..."
git pull

if [ ! -d ".venv" ]; then
    echo "No virtual environment found - creating one..."
    python3 -m venv .venv
fi

echo "Activating virtual environment..."
source .venv/bin/activate

echo "Installing/updating dependencies..."
pip install -r requirements.txt --quiet

# #113 / §19.5. This script pulls new code and reinstalls dependencies, then used to launch the
# app with nothing checked in between -- so a pull that broke the engine, or a dependency that
# moved under it, reached the user's live draft board first. Running it here is the difference
# between finding out at startup and finding out mid-draft.
#
# THE JUSTIFICATION THIS CARRIED IS NO LONGER TRUE, AND THAT IS AN OPEN DECISION (`#462`).
# It said "the fast tier is ~1.5 seconds ... costs nothing a human would notice". The tier
# is now MINUTES, which is precisely what a human notices -- and the scenario this comment
# itself cites, a restart mid-draft, is the one where that cost lands hardest. The figure
# rotted and took the argument for the behaviour with it. Nothing here decides that; the
# owner does. A --skip-tests flag is the obvious shape if they want one.
#
# It WARNS rather than blocks, deliberately. This is somebody's own copy of their own app, and
# refusing to start it is a worse failure than starting it with a known problem they were told
# about -- especially mid-draft, which is exactly when they are least able to fix it.
#
# The input-manifest check (§19.4) is deliberately NOT run here. A user's own uploads
# legitimately make their input set differ from the commit's, so it would fire on every launch
# for anyone who actually uses the app -- and a warning that always fires is one nobody reads.
# It belongs where the input set is guaranteed clean: CI, and the suite.
echo "Running the fast test tier. This takes SEVERAL MINUTES -- it has not frozen."
# NO FIGURE HERE, DELIBERATELY (`#462`). This line said "(~2s)" against a tier that takes
# four and a half minutes, so a launcher that was working looked like one that had hung --
# and the comments in start.bat say a script that "does nothing" is the commonest failure.
# A launcher cannot carry the date a measurement needs to stay honest, so it states the
# SHAPE ("several minutes") and leaves the number to CLAUDE.md, which does carry one.
if ! python -m unittest $(python suite_taxonomy.py --tier fast) > /dev/null 2>&1; then
    echo ""
    echo "  !! The fast test tier FAILED on this version. The app will still start, but"
    echo "  !! something this pull changed is broken. Run this to see what:"
    echo "  !!     python -m unittest \$(python suite_taxonomy.py --tier fast)"
    echo ""
fi

# STARTS THE WEB SERVER, which is the app. This script used to end at `streamlit run app.py`
# and kept ending there for a month after the web front end became the thing in use, so the one
# launcher a returning user reaches for started the wrong program. `--streamlit` gets the old
# interface, which still holds the surfaces the web server has not been given: key entry, The
# Prytaneum, and changing a previous pick. NOT rooms -- all seven rooms have been served since
# `#444`, and this line said "rooms" until `#420`. It then named "draft history, the Decision Log
# and parts of League Controls" and said "all five rooms" until `#449`: `#440` served the Decision
# Log, `#444` served Draft History, and the owner ruled the League Controls halves out. The count
# and the exclusivity list are both DERIVED by a test now, so the eighth room fails loudly.
if [ "${1:-}" = "--streamlit" ]; then
    echo "Starting the old Streamlit interface..."
    streamlit run app.py
    exit 0
fi

# LOOPBACK BY DEFAULT, and --lan is a deliberate, stated exception. This app has no login of any
# kind and it writes files: /add, /resync and /archive all act without asking who is calling. On
# 127.0.0.1 that is fine, because only this machine can reach it. On 0.0.0.0 anything on the
# same network can add, resync or archive your leagues.
if [ "${1:-}" = "--lan" ]; then
    export GOLDWYRM_HOST=0.0.0.0
    echo ""
    echo "  LAN MODE: anything on this network can reach this app, and it has no login."
    echo ""
fi

PORT="${GOLDWYRM_PORT:-8765}"
# A PORT ALREADY IN USE IS THE ONE FAILURE THAT LOOKS LIKE NOTHING: the new server exits, the
# old one keeps serving, and the code you just pulled appears to have changed nothing at all.
if command -v lsof >/dev/null 2>&1 && lsof -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
    echo ""
    echo "  Port $PORT is already in use -- a copy of this app is probably still running."
    echo "  Stop that one first, or it will keep serving the OLD code."
    echo ""
    exit 1
fi

echo ""
echo "  Gold Wyrm is starting at http://127.0.0.1:$PORT"
echo "  First visit warms the engine and takes a second or two. Ctrl+C here to stop."
echo ""
python server.py
