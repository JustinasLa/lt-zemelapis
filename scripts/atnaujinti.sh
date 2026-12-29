#!/usr/bin/env bash
# Automatinis duomenų atnaujinimas (paleidžia GitHub Actions: .github/workflows/atnaujinimas.yml).
# Naudojimas: scripts/atnaujinti.sh <dalis>...   dalys: stat, rc, tem, tinklai, sklypai
#   stat     – VDA statistika (visi rodikliai), savivaldybių biudžetai, amžiaus piramidės
#   rc       – administracinės ribos, gyvenvietės, gatvės (govlt/national-boundaries, RC)
#   tem      – saugomos teritorijos, Natura 2000, paveldas, potvyniai, maudyklos, įvykiai, gyventojų gardelė, įstaigos
#   tinklai  – elektros linijos, vamzdynai, atliekos (INSPIRE)
#   sklypai  – žemės sklypai (govlt, RC) → Cloudflare R2; reikia AWS_* (R2) aplinkos kintamųjų; po to kadastro vietovės (kv)
#   kv       – tik kadastro vietovės iš jau įkeltų sklypų
# Kiekviena dalis daroma atskirai: jei viena nepavyksta, kitos vis tiek atnaujinamos.
# Apsauga: jei naujas failas daugiau nei 30 % mažesnis už seną, pakeitimas atmetamas (šaltinis grąžino ne viską).
# Atnaujintų dalių datos įrašomos į data/atnaujinta.json (rodomos svetainėje).
set -uo pipefail
cd "$(dirname "$0")/.."
TMP=${TMP_DIR:-/tmp/ltz-atn}; mkdir -p "$TMP"
TODAY=$(date +%F)
OK=(); FAIL=()
REL=https://github.com/govlt/national-boundaries/releases/latest/download

# Grąžina 0, jei visi pakeisti failai kelyje(-iuose) ne per daug sumažėjo; kitaip atstato senus.
guard() {
  local bad=0 f old new
  while read -r f; do
    [ -n "$f" ] || continue
    old=$(git cat-file -s "HEAD:$f" 2>/dev/null || echo 0); new=$(stat -c %s "$f" 2>/dev/null || echo 0)
    if [ "$old" -gt 2000 ] && [ "$new" -lt $((old * 7 / 10)) ]; then echo "  ! $f sumažėjo $old → $new B"; bad=1; fi
  done < <(git diff --name-only -- "$@")
  if [ $bad = 1 ]; then git checkout -- "$@"; return 1; fi
}

stamp() { python3 - "$1" "$TODAY" <<'E'
import json, sys, os
p = 'data/atnaujinta.json'
d = json.load(open(p)) if os.path.exists(p) else {}
d[sys.argv[1]] = sys.argv[2]
json.dump(d, open(p, 'w'), ensure_ascii=False, indent=1, sort_keys=True)
E
}

# Svetainėje duomenų failai laikomi kaip *.gz.json (atsisiuntimų programos gaudo .gz), skriptai rašo/skaito *.json.gz:
# prieš dalį pervadinama į .json.gz, po jos – atgal į .gz.json.
gzv() { find data -type f -name "*.$1" -print0 | while IFS= read -r -d '' f; do mv -f "$f" "${f%.$1}.$2"; done; }
run() {  # run <dalis> <kelias(-iai) guard'ui> -- <komandos...>
  local name=$1; shift; local paths=(); while [ "$1" != "--" ]; do paths+=("$1"); shift; done; shift
  echo "::group::$name"
  gzv gz.json json.gz
  local rc=0; ( set -e; "$@"; ) || rc=1
  gzv json.gz gz.json
  if [ $rc = 0 ] && guard "${paths[@]}"; then OK+=("$name"); stamp "$name"; else FAIL+=("$name"); git checkout -- "${paths[@]}" 2>/dev/null; fi
  echo "::endgroup::"
}

do_stat() {
  python3 scripts/stat-update.py
  python3 scripts/finansai.py data/finansai.json
  python3 scripts/piramides.py
}

do_rc() {
  for f in counties municipalities elderships residential-areas streets; do
    curl -fsSL --retry 3 -o "$TMP/$f.pmtiles" "$REL/$f.pmtiles"
    [ "$(head -c 7 "$TMP/$f.pmtiles")" = PMTiles ]
  done
  for f in counties municipalities elderships residential-areas streets; do cp "$TMP/$f.pmtiles" data/rc/; done
}

do_tem() {
  local W="$TMP/wfs"; mkdir -p "$W"
  for L in ps:PS.ProtectedSitesNatureConservation ps:PS.ProtectedSitesSpecialAreaOfConservation \
           ps:PS.ProtectedSitesSpecialProtectionArea ps:PS.ProtectedSitesUNESCOWorldHeritage ps:PS.ProtectedSitesCultural \
           nz:NZ.Flood pds_22_01:AM.BathingWaters hh:HH.Event pd:PD.StatisticalDistribution.GRID us:US.GovernmentalService; do
    curl -fsSL --retry 3 --max-time 1800 -o "$W/${L//:/_}.json" \
      "https://www.inspire-geoportal.lt/geoserver/ows?service=WFS&version=2.0.0&request=GetFeature&typeNames=$L&outputFormat=application/json&srsName=EPSG:4326"
    python3 -c "import json,sys; assert json.load(open(sys.argv[1]))['features']" "$W/${L//:/_}.json"
  done
  python3 scripts/teminiai.py "$W" data/tem
}

do_tinklai() { python3 scripts/tinklai-duomenys.py "$TMP/tinklai"; }

do_sklypai() {
  [ -n "${AWS_ACCESS_KEY_ID:-}" ] || { echo "Nėra R2 rakto (GitHub Secrets) – sklypai praleidžiami"; return 1; }
  local S="$TMP/sklypai"; rm -rf "$S"; mkdir -p "$S"
  curl -fsSL --retry 3 -o "$TMP/parcels.pmtiles" "$REL/parcels.pmtiles"
  python3 scripts/sklypai-dalinti.py "$TMP/parcels.pmtiles" "$S"
  python3 scripts/sklypai-apzvalga.py "$S"
  ls "$S"/sklypai-[0-9].pmtiles "$S"/sklypai-apz-*.pmtiles "$S/meta.json" >/dev/null
  # pirmiausia plytelių failai, meta.json – paskutinis (kad naršyklės negautų naujo sąrašo su senais failais)
  for f in "$S"/*.pmtiles; do aws s3 cp --only-show-errors "$f" "s3://lt-zemelapis/sklypai/$(basename "$f")" --endpoint-url "$R2_ENDPOINT"; done
  aws s3 cp --only-show-errors "$S/meta.json" s3://lt-zemelapis/sklypai/meta.json --endpoint-url "$R2_ENDPOINT" --content-type application/json
  cp "$S/meta.json" data/sklypai/meta.json
}

# kadastro vietovės skaičiuojamos iš sklypų plytelių (laikinai data/sklypai/, į git nekeliamos)
do_kv() {
  local S="$TMP/sklypai"
  if ! ls "$S"/sklypai-[0-9].pmtiles >/dev/null 2>&1; then
    mkdir -p "$S"
    for f in $(python3 -c "import json;print(' '.join(p['file'] for p in json.load(open('data/sklypai/meta.json'))['parts']))"); do
      curl -fsSL --retry 3 -o "$S/$f" "https://duomenys.lt-zemelapis.lt/sklypai/$f"
    done
  fi
  cp "$S"/sklypai-[0-9].pmtiles data/sklypai/
  python3 scripts/kadastro-vietoves.py; local rc=$?
  rm -f data/sklypai/*.pmtiles
  return $rc
}

for part in "$@"; do
  case $part in
    stat)    run stat data/stat data/finansai.json data/demografija -- do_stat ;;
    rc)      run rc data/rc -- do_rc ;;
    tem)     run tem data/tem -- do_tem ;;
    tinklai) run tinklai data/tinklai -- do_tinklai ;;
    sklypai) run sklypai data/sklypai -- do_sklypai && run kv data/tem/kadastro-vietoves.gz.json -- do_kv ;;
    kv)      run kv data/tem/kadastro-vietoves.gz.json -- do_kv ;;
    *) echo "Nežinoma dalis: $part"; FAIL+=("$part") ;;
  esac
done

{ echo "## Duomenų atnaujinimas $TODAY"; echo "- Pavyko: ${OK[*]:-–}"; echo "- Nepavyko: ${FAIL[*]:-–}"; } | tee "$TMP/ataskaita.md"
[ ${#FAIL[@]} -eq 0 ]
