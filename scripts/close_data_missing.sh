#!/bin/bash
# 平日有資料要補抓時，印出更新範圍和缺少的來源；沒缺或不在時段內就什麼都不印。
# 台灣時間 13:50 起補收盤指數，15:35 到 19:00 前也檢查其他盤後資料，22:00 起另檢查融資。
# 違約公告在成交日後第 2 個營業日公布，不在檢查範圍。測試用：NOW_U（1–7）、NOW_HM（例如 1540）、TODAY（YYYY-MM-DD）。
export TZ=Asia/Taipei
D="${1:-data}"
U="${NOW_U:-$(date +%u)}"; HM="${NOW_HM:-$(date +%H%M)}"; T="${TODAY:-$(date +%F)}"
time_hm=$((10#$HM))
[ "$U" -le 5 ] || exit 0

last_date() {
  tail -n 1 "$D/$1.csv" 2>/dev/null | cut -d, -f1
}

if [ "$time_hm" -ge 2200 ]; then
  # 以當日加權收盤確認有交易。融資燈號需要金額，只有張數時照樣補抓。
  [ "$(last_date taiex)" = "$T" ] || exit 0
  if ! awk -F, -v day="$T" '$1 == day && $3 + 0 > 0 { found = 1 } END { exit !found }' "$D/margin.csv" 2>/dev/null; then
    echo "margin margin"
  fi
  exit 0
fi

[ "$time_hm" -ge 1350 ] && [ "$time_hm" -lt 1900 ] || exit 0

mode=indices
sources=(taiex tpex)
if [ "$time_hm" -ge 1535 ]; then
  mode=all
  sources+=(taifex_pc foreign_inst turnover futures_foreign)
fi
missing=()
for source in "${sources[@]}"; do
  if [ "$(last_date "$source")" != "$T" ]; then
    missing+=("$source")
  fi
done
if [ "${#missing[@]}" -gt 0 ]; then
  echo "$mode ${missing[*]}"
fi
