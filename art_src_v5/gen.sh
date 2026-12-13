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
