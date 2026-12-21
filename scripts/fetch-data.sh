#!/usr/bin/env bash
# Fetch the public data rich-broke-dead reads, and convert it into the data folder.
#
# The project ships no data. This downloads it from the publishers:
#   Shiller's ie_data.xls      fetched with curl, then converted with `rbd data shiller`.
#   SSA's period life table    ssa.gov refuses scripted downloads, so save the page from a
#                              browser to data/raw/table4c6.html and run this again.
# docs/data.md describes each source, its terms and what is derived from it.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
export RBD_DATA="${RBD_DATA:-${REPO_DIR}/data}"
RAW_DIR="${RBD_DATA}/raw"

SHILLER_PAGE="https://shillerdata.com/"
SHILLER_FALLBACK="http://www.econ.yale.edu/~shiller/data/ie_data.xls"
SSA_PAGE="https://www.ssa.gov/oact/STATS/table4c6.html"

usage() {
    cat <<EOF
Usage: $(basename "$0") [--shiller-url URL] [--dry-run]

Downloads Shiller's ie_data.xls and converts it, then converts SSA's life table page
if it has been saved to ${RAW_DIR}/table4c6.html.

  --shiller-url URL   download from URL instead of the link on ${SHILLER_PAGE}
  --dry-run           print what would be downloaded and where, and stop

Files go to \$RBD_DATA, now ${RBD_DATA}.
EOF
}

rbd_cmd() {
    if command -v rbd > /dev/null 2>&1; then
        rbd "$@"
    else
        PYTHONPATH="${REPO_DIR}/src${PYTHONPATH:+:${PYTHONPATH}}" python3 -m rbd.cli "$@"
    fi
}

# The current download link on Shiller's site, or his older fixed copy at Yale.
shiller_url() {
    local link
    link="$(curl -fsSL "${SHILLER_PAGE}" 2> /dev/null \
        | grep -oE 'href="[^"]*ie_data\.xls[^"]*"' | head -n 1 \
        | sed -e 's/^href="//' -e 's/"$//' || true)"
    case "${link}" in
        //*) echo "https:${link}" ;;
        http*) echo "${link}" ;;
        *) echo "${SHILLER_FALLBACK}" ;;
    esac
}

main() {
    local url="" dry_run=0
    while [ $# -gt 0 ]; do
        case "$1" in
            --shiller-url) url="${2:?--shiller-url needs a URL}"; shift 2 ;;
            --dry-run) dry_run=1; shift ;;
            -h | --help) usage; exit 0 ;;
            *) usage >&2; exit 2 ;;
        esac
    done
    [ -n "${url}" ] || url="$(shiller_url)"

    if [ "${dry_run}" -eq 1 ]; then
        echo "Shiller: would download ${url}"
        echo "         to ${RAW_DIR}/ie_data.xls"
        echo "SSA:     save ${SSA_PAGE}"
        echo "         to ${RAW_DIR}/table4c6.html"
        exit 0
    fi

    mkdir -p "${RAW_DIR}"
    echo "Shiller: downloading ${url}"
    curl -fsSL -o "${RAW_DIR}/ie_data.xls" "${url}"
    rbd_cmd data shiller "${RAW_DIR}/ie_data.xls"

    if [ -f "${RAW_DIR}/table4c6.html" ]; then
        rbd_cmd data ssa "${RAW_DIR}/table4c6.html"
    else
        cat <<EOF

SSA's life table still needs fetching. ssa.gov refuses scripted downloads, so:
  1. Open ${SSA_PAGE} in a browser.
  2. Save the page, HTML only, as ${RAW_DIR}/table4c6.html
  3. Run this script again, or: rbd data ssa ${RAW_DIR}/table4c6.html
EOF
    fi
}

main "$@"
