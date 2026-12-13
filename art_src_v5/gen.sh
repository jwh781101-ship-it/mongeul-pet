#!/bin/sh
# generate 4x4 sprite sheets for the remaining pets
cd /workspace || exit 1
BASE='character sprite sheet on a pure white background: exactly 16 drawings of the SAME character arranged in a clean 4 by 4 grid, 4 columns and 4 rows, equal spacing, no grid lines, no text, no labels, no drop shadows. Keep exactly the same character design: '
ROWS=' Each row: row 1 (top) side view facing right, 4-frame walking cycle with legs in different steps; row 2 back view seen from behind, 4-frame walking cycle; row 3 four frames of running and jumping with stretched body and wagging tail; row 4 front view sitting, 4 frames (happy open mouth, waving one paw, laughing with eyes closed, clapping paws). All 16 poses the same overall size, feet on one baseline, centered in their cell.'

gen() {
  echo "== $1"
  start=$(date +%s)
  images "Turn this single chibi character into a $BASE$2.$ROWS" --edit "projects/mongeul-pet/$3" --out "projects/mongeul-pet/art_src_v5/$1_sheet.png" | tail -1
  echo "$1 took $(( $(date +%s) - start ))s"
}

gen lulu 'chibi fox cub with bright orange fur, cream-white muzzle, chest and tail tip, huge fluffy tail, pointed ears with white inner fur, big dark shiny eyes, rosy cheeks, thick soft brown outline, pastel watercolor shading' i_lulu_happy.png
gen hodu 'chibi baby squirrel with warm brown fur, lighter cream face and belly, big fluffy curled tail, small tufted ears, tiny front paws, big dark shiny eyes, rosy cheeks, thick soft brown outline, pastel watercolor shading' i_hodu_happy.png
gen byeol 'chibi magical star cat with soft white-lavender fur, violet-blue eyes, a golden crescent moon mark on the forehead, a purple star collar with a gold star charm, fluffy tail, pointed ears, rosy cheeks, thick soft brown outline, pastel watercolor shading' i_byeol_happy.png

# ---- v7: 2행(대각선 위 3/4 뒷모습) · 5행(정면 걷기)/6행(정면 3/4 걷기) 재생성 프롬프트 ----
# 뒤통수만 그려져 좌우 반전으로 구분이 안 되던 구름이·보리·몽실·모찌·퐁·별이의 2행:
# PRE='...same character design: <desc> All four drawings show the pet from BEHIND at a THREE-QUARTER angle,
#      walking away toward the upper right of the image: back of the head slightly turned to its right,
#      tail trailing toward the left side, one hind leg stepping forward. Four-frame walking cycle...'
#   images "$PRE" --edit spr_<pet>.png --out downloads/.../gen_<pet>_r1.png
#   python3 tools/patch_row1.py <pet...>          # 2행 교체
#   python3 tools/patch_row1.py --flip lulu hodu  # 기존 2행이 왼쪽 위를 보고 그려진 펫은 반전만
# 아래(정면 걷기)·아래 대각선(정면 3/4 걷기) 9종 전부:
#   images "…2 row by 4 column grid… TOP ROW: 4 frames walking toward the viewer, both eyes visible.
#           BOTTOM ROW: 4 frames at a three-quarter angle walking toward the viewer and to the right,
#           face turned right, tail trailing on the left. …" --edit spr_<pet>.png --out gen_<pet>_down.png
#   python3 tools/patch_row1.py --down <pet...>   # 5행·6행 추가
