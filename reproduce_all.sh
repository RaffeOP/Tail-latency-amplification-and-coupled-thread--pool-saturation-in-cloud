#!/usr/bin/env bash
# ==============================================================================
# Master Reproduction Script for Paper R4:
# "Tail-Latency Amplification and Coupled Thread-Pool Saturation in Cloud
#  Microservice Call Graphs, with Deadline-Aware Overload Control"
# International Journal of Wavelets, Multiresolution and Information Processing (IJWMIP)
# World Scientific Publishing Co.
# ==============================================================================
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

PYTHON="${PYTHON:-python3}"

echo "========================================================================"
echo " [Step 1/4] Checking Environment & Python Dependencies"
echo "========================================================================"
command -v "$PYTHON" >/dev/null 2>&1 || { echo >&2 "Python3 not found."; exit 1; }
"$PYTHON" -c "import numpy, scipy, pandas, matplotlib, networkx, pyarrow; print('Core numerical, graph, and plotting libraries available.')"

echo "========================================================================"
echo " [Step 2/4] Regenerating Analytical Queueing Models, Tables & Figures"
echo "========================================================================"
"$PYTHON" scripts/make_model_comparison.py
"$PYTHON" scripts/plot_continuous_load_grid.py
"$PYTHON" scripts/evaluate_overload_controllers_des.py
"$PYTHON" scripts/plot_controller_comparison.py
"$PYTHON" scripts/make_journal_validation_tables.py

echo "========================================================================"
echo " [Step 3/4] Verifying Empirical Bounds & Overload Control Guarantees"
echo "========================================================================"
"$PYTHON" verify_models.py

echo "========================================================================"
echo " [Step 4/4] Building World Scientific IJWMIP Manuscript PDF"
echo "========================================================================"
if command -v tectonic >/dev/null 2>&1; then
    (cd paper && tectonic --keep-logs main.tex)
elif [ -x /opt/homebrew/bin/tectonic ]; then
    (cd paper && /opt/homebrew/bin/tectonic --keep-logs main.tex)
else
    (cd paper && pdflatex -interaction=nonstopmode main.tex && bibtex main && pdflatex -interaction=nonstopmode main.tex)
fi

echo "========================================================================"
echo " SUCCESS: Full reproduction complete. PDF generated at paper/main.pdf"
echo "========================================================================"
