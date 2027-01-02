#!/usr/bin/env bash
# Fetch the published Velbus module protocol and extract the PDFs to text.
#
# 1. shallow-clones (or refreshes) https://github.com/velbus/moduleprotocol
# 2. extracts every protocol PDF to plain text under <workdir>/text/
#    (uv supplies pypdf for that run)
#
# Output layout:
#   $WORKDIR/README.md         - the module ID -> name table (ground truth)
#   $WORKDIR/*.pdf             - the protocol manuals
#   $WORKDIR/text/<stem>.txt   - extracted text, one file per PDF
set -euo pipefail

REPO_URL="https://github.com/velbus/moduleprotocol.git"
WORKDIR="${1:-/tmp/velbus_proto}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ -d "$WORKDIR/.git" ]; then
    echo "Refreshing existing clone in $WORKDIR"
    git -C "$WORKDIR" fetch --depth 1 origin 2>&1 | tail -2
    git -C "$WORKDIR" reset --hard origin/HEAD 2>&1 | tail -1
else
    echo "Cloning $REPO_URL into $WORKDIR"
    rm -rf "$WORKDIR"
    git clone --depth 1 "$REPO_URL" "$WORKDIR" 2>&1 | tail -2
fi

echo "Extracting PDFs..."
uv run --with "pypdf[crypto]" python "$SCRIPT_DIR/extract_pdf.py" --all "$WORKDIR" "$WORKDIR/text"

echo "Done. Protocol ready in $WORKDIR"
