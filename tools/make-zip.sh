#!/usr/bin/env bash
# Make the ZIP that MRI hosts: the files the page needs to run, and nothing else.
#
#   tools/make-zip.sh [out folder] [previous zip to compare with]
#
# It packs the last commit (not the working tree), inside a folder named
# MRI_25_Anniversary, as MRI_25_Anniversary_<date>.zip. Before packing it stops when
#   - a runtime file has uncommitted changes (the ZIP would not be what you see locally),
#   - a rebuild would change any committed file (index.html, stories/), so the page is stale,
#   - the passphrase screen is still on the page,
#   - a file the page asks for is missing from the list.
# It then says whether search engines are kept out (SEARCHABLE in tools/make-story-pages.py)
# and, given an older ZIP, which files were added or removed since.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD
OUT=$(cd "${1:-.}" && pwd)
PREV=${2:-}
NAME=MRI_25_Anniversary
ZIP="$OUT/${NAME}_$(date +%F).zip"
[ -e "$ZIP" ] && { echo "Stopped: $ZIP already exists." >&2; exit 1; }

# What MRI gets. Keep in step with what the page loads (see ascent.js, embeds.js, figcards.js).
list_files() {
  git ls-files -- index.html about-data.js about.css about.js ascent.css ascent.js embeds.js figcards.css figcards.js figures-data.js stories-data.js \
    'art/clips/*.webp' art/range-dark-bare.svg art/range-light-bare.svg art/route.json art/stations.json \
    figures fonts images stories 'vendor/*.js'
}

dirty=$(git status --porcelain -- $(list_files) | head -5)
[ -n "$dirty" ] && { echo "Stopped: uncommitted changes in files that go into the ZIP:" >&2; echo "$dirty" >&2; exit 1; }

TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT

# 1. Would a rebuild change anything? Rebuild a copy of the last commit and look.
echo "Rebuilding a copy of $(git rev-parse --short HEAD) to check the page is up to date..."
git clone -q --shared "$ROOT" "$TMP/check"
if ! ( cd "$TMP/check" && PYTHONDONTWRITEBYTECODE=1 bash tools/rebuild.sh >/dev/null ); then
  echo "Stopped: the rebuild itself failed (its message is above), so the page cannot be checked." >&2; exit 1
fi
stale=$(cd "$TMP/check" && git status --porcelain | head -10)
[ -n "$stale" ] && { echo "Stopped: a rebuild changes these files, so the committed page is stale. Run tools/rebuild.sh and commit:" >&2; echo "$stale" >&2; exit 1; }

# 2. Pack the files from the last commit.
mkdir "$TMP/$NAME"
list_files > "$TMP/files.txt"
git archive HEAD $(cat "$TMP/files.txt") | tar -x -C "$TMP/$NAME"

# 3. Check the copy: no passphrase screen, and every file the page asks for is there.
python3 - "$TMP/$NAME" <<'PY'
import re, sys
from pathlib import Path
site = Path(sys.argv[1])
page = (site / 'index.html').read_text(encoding='utf-8')
if '__GATE' in page or '__gate' in page:
    sys.exit('Stopped: the passphrase screen is still on the page (GATE in tools/apply-gate.py).')
need = set()
# scripts and stylesheets the page names (written with escaped quotes inside the bundle)
need |= set(re.findall(r'(?:src|href)=\\?"([\w./-]+\.(?:js|css))\?v=', page))
stories = (site / 'stories-data.js').read_text(encoding='utf-8')
need |= set(re.findall(r"['\"]((?:images|figures)/[^'\"?#]+)['\"]", stories))
for n in sorted(set(int(x) for x in re.findall(r'\bnum:\s*(\d+)', stories))):
    for t in ('dark', 'light'):
        need.add(f'art/clips/story-{n:02d}-{t}.webp')
# the live figures embeds.js loads itself: dir + css + js of each entry, and any figures/ file it names
embeds = (site / 'embeds.js').read_text(encoding='utf-8')
for d, css, js in re.findall(r"dir:\s*'([^']+)',\s*css:\s*\[([^\]]*)\],\s*js:\s*\[([^\]]*)\]", embeds):
    for f in re.findall(r"'([^']+)'", css + ',' + js):
        need.add(d + f)
need |= set(re.findall(r"'(figures/[^'?#]+\.\w+)'", embeds))
need |= {'art/route.json', 'art/stations.json', 'art/range-dark-bare.svg', 'art/range-light-bare.svg'}
# each story's own link (stories/<slug>/) and its share picture, and the main page's share picture
for slug in re.findall(r"\bslug:\s*'([^']+)'", stories):
    need |= {f'stories/{slug}/index.html', f'stories/{slug}/preview.jpg'}
need.add('images/preview.jpg')
missing = sorted(p for p in need if not (site / p).is_file())
if missing:
    sys.exit('Stopped: the page asks for files that are not in the ZIP:\n  ' + '\n  '.join(missing))
print(f'Checked {len(need)} files the page asks for: all there. No passphrase screen.')
print('Search engines: ' + ('kept out (noindex on the page; SEARCHABLE = False in tools/make-story-pages.py)'
                            if 'noindex' in page else 'allowed (no noindex on the page)'))
PY

( cd "$TMP" && find "$NAME" -name .DS_Store -delete && zip -q -X -r "$ZIP" "$NAME" )
echo "Wrote $ZIP: $(wc -l < "$TMP/files.txt" | tr -d ' ') files, $(du -h "$ZIP" | cut -f1)"

# 4. What changed since the previous ZIP?
if [ -n "$PREV" ]; then
  unzip -Z1 "$PREV" | grep -v '/$' | sed "s#^$NAME/##" | sort > "$TMP/prev.txt"
  sort "$TMP/files.txt" > "$TMP/now.txt"
  echo "Added since $(basename "$PREV"):";   comm -13 "$TMP/prev.txt" "$TMP/now.txt" | sed 's/^/  + /'
  echo "Removed since $(basename "$PREV"):"; comm -23 "$TMP/prev.txt" "$TMP/now.txt" | sed 's/^/  - /'
fi
