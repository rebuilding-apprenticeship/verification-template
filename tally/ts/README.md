# tally (TypeScript)

Fastify + pg + ioredis, run directly with `node --experimental-strip-types` (Node 22+). See ../README.md for what tally does.

```
npm ci                       # or: python run.py setup at the top of the repository
node --experimental-strip-types src/main.ts serve --port 8080
npm test                     # needs Postgres and Redis: see the track README
```
