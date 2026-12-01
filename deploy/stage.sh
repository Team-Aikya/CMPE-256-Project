#!/bin/sh
# Assemble a self-contained build folder that includes the real demo clips (and the trained model, if present).
#   sh deploy/stage.sh build/space           # then: docker build build/space   (or push the folder to a Hugging Face Space)
# Clips come from resources/videos/*/clips (gitignored, shared via the team Drive). Without them only seed: samples show up.
# Licensing: FHA-MTT is CC BY 4.0 (credit shown in the UI). Mixkit clips may be used in a project but not redistributed
# on their own, so keep the Mixkit clips in a PRIVATE repo/Space (use --no-mixkit for a public one).
set -e
OUT="${1:?usage: stage.sh <outdir> [--no-mixkit]}"; shift || true
rm -rf "$OUT" && mkdir -p "$OUT"
git archive HEAD | tar -x -C "$OUT"
for d in fha_mtt mixkit_aquarium; do
  [ "$d" = mixkit_aquarium ] && [ "$1" = "--no-mixkit" ] && continue
  src="resources/videos/$d/clips"
  [ -d "$src" ] && { mkdir -p "$OUT/$src"; cp -L "$src"/*.mp4 "$OUT/$src/"; }
done
[ -f p4/weights/model.joblib ] && { mkdir -p "$OUT/p4/weights"; cp p4/weights/model.joblib "$OUT/p4/weights/"; }
if [ "$1" = "--no-mixkit" ]; then   # drop manifest entries whose clip is not in the build
  python3 - "$OUT" <<'PY'
import json, os, sys
out = sys.argv[1]; p = os.path.join(out, "resources/benchmark/real_clips.json")
d = json.load(open(p)); d["clips"] = [c for c in d["clips"] if os.path.isfile(os.path.join(out, c["path"]))]
json.dump(d, open(p, "w"), indent=1)
PY
fi
# let the clips into the image
grep -v -E '^(resources/videos|\*\*/\*\.mp4)$' .dockerignore > "$OUT/.dockerignore"
echo '**/*.zip' >> "$OUT/.dockerignore"; echo 'resources/videos/*/extracted' >> "$OUT/.dockerignore"
printf ".git\n" > "$OUT/.gcloudignore"   # gcloud would otherwise skip clips/weights listed in .gitignore
# Hugging Face Space settings (ignored everywhere else): Docker Space, UI on 8501
{ printf -- '---\ntitle: AquaWatch\nemoji: 🐟\ncolorFrom: blue\ncolorTo: green\nsdk: docker\napp_port: 8501\npinned: false\n---\n\n'; cat "$OUT/README.md"; } > "$OUT/README.tmp" && mv "$OUT/README.tmp" "$OUT/README.md"
echo "staged $OUT: $(find "$OUT/resources/videos" -name '*.mp4' 2>/dev/null | wc -l | tr -d ' ') clips, model: $([ -f "$OUT/p4/weights/model.joblib" ] && echo yes || echo no)"
