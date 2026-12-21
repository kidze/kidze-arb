# usage: get_hlperp2.sh <scratch> <year> : all first-of-month files of one year, five at a time (a leftover .part file is simply overwritten)
L="$1"; Y="$2"; D="$L/tardis/hlperp"; mkdir -p "$D"
one() { f="$1/$2-$3-01.csv.gz"; [ -s "$f" ] || { curl -s -L -f -m 900 --retry 3 -A "Mozilla/5.0" "https://datasets.tardis.dev/v1/hyperliquid/trades/$2/$3/01/PERPETUALS.csv.gz" -o "$f.part" && mv "$f.part" "$f"; }; }
export -f one; seq -w 1 12 | xargs -P 5 -I{} bash -c "one '$D' $Y {}"; echo "$(date +%H:%M:%S) $Y files $(ls "$D"/$Y-*.gz | wc -l) $(du -cm "$D"/$Y-*.gz | tail -1 | cut -f1) MB"
