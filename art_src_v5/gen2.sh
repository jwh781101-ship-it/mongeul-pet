#!/bin/sh
cd /workspace || exit 1
BASE='character sprite sheet on a pure white background: exactly 16 drawings of the SAME character arranged in a clean 4 by 4 grid, 4 columns and 4 rows, equal spacing, no grid lines, no text, no labels, no drop shadows. Keep exactly the same character design: '
ROWS=' Each row: row 1 (top) side view facing right, 4-frame walking cycle with legs in different steps; row 2 back view seen from behind, 4-frame walking cycle; row 3 four frames of running and jumping with stretched body and wagging tail; row 4 front view sitting, 4 frames (happy open mouth, waving one paw, laughing with eyes closed, clapping paws). All 16 poses the same overall size, feet on one baseline, centered in their cell.'

gen() {
  echo "== $1"
  start=$(date +%s)
  images "Turn this single chibi character into a $BASE$2.$ROWS" --edit "projects/mongeul-pet/$3" --out "projects/mongeul-pet/art_src_v5/$1_sheet.png" | tail -1
  echo "$1 took $(( $(date +%s) - start ))s"
}

gen mong 'chibi toy poodle puppy with fluffy cream-apricot curly fur, round curly ears, big glossy dark eyes, rosy cheeks, thick soft brown outline, pastel watercolor shading' i_mong_happy.png
gen mochi 'tiny chibi baby rabbit with snow-white fur, very long upright ears with pink inner fur, big dark eyes, rosy cheeks, tiny paws, thick soft brown outline, pastel watercolor shading' i_mochi_happy.png
gen pong 'chibi baby penguin with round navy-blue head and back, white face and belly, small orange beak and orange webbed feet, big dark eyes, rosy cheeks, thick soft brown outline, pastel watercolor shading' i_pong_happy.png
