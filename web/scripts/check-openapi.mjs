import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const dir = mkdtempSync(join(tmpdir(), 'scipal-openapi-'));
const out = join(dir, 'generated.ts');
try {
  execFileSync(process.execPath, ['node_modules/openapi-typescript/bin/cli.js', 'openapi.yaml', '-o', out], { stdio: 'inherit' });
  const actual = readFileSync('src/api/generated.ts', 'utf8');
  const expected = readFileSync(out, 'utf8');
  if (actual !== expected) {
    console.error('openapi: generated.ts is stale; run npm run generate:api');
    process.exit(1);
  }
  console.log('OPENAPI_OK');
} finally {
  rmSync(dir, { recursive: true, force: true });
}
