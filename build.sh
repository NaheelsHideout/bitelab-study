#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
npm install --no-audit --no-fund
npx esbuild main.tsx --bundle --platform=browser --format=esm --jsx=automatic --minify --define:process.env.NODE_ENV='"production"' --legal-comments=eof --outfile=bundle.js
