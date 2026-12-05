# SentinelOps Frontend

React 18 + TypeScript (strict) + Vite + Tailwind CSS v3. Design tokens: bg #090B0F, card #151A23, accent emerald #10B981.

## Run
```bash
cd ~/workspace/sentinelops/frontend
npm install
npm run dev        # http://localhost:5173, proxies /api -> http://localhost:8000
npm run build
npm test
npm run lint
npx playwright test
```
Auth token is stored in localStorage (MVP per API contract note) — access token only, never passwords. Backend must run at http://localhost:8000.
