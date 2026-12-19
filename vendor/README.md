# vendor/ — 오픈소스 모션 엔진

## motion.min.js
- 패키지: **Motion** (motion.dev, 구 Framer Motion) `motion@14.9.0`
- 라이선스: **MIT** (`LICENSE-motion.txt`) — 무료, 상업적 사용 가능
- 용도: 몽글펫 v12의 물리 스프링 리그. `Motion.spring()` 생성기만 사용하도록 트리셰이킹해
  IIFE 전역 `Motion`으로 묶었다(71KB, gzip 약 27KB). CDN 장애·오프라인에서도 동작하도록 로컬 번들.
- 다시 만들 때:
  ```
  npm i motion@14.9.0 esbuild
  echo 'export { spring } from "motion";' > entry.js
  npx esbuild entry.js --bundle --format=iife --global-name=Motion --minify --target=es2019 --outfile=vendor/motion.min.js
  ```
  (현재 번들은 `spring, animate, stagger`를 포함하도록 빌드함)
