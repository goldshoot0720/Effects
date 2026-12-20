#!/usr/bin/env node
'use strict';
const { spawnSync } = require('node:child_process');
const path = require('node:path');
const windows = process.platform === 'win32';
const candidates = windows ? [['py', '-3'], ['python']] : [['python3']];
for (const [command, ...flags] of candidates) {
  const result = spawnSync(command, [...flags, '-X', 'utf8', path.join(__dirname, 'effects.py'),
    ...process.argv.slice(2)], { stdio: 'inherit' });
  if (result.error?.code === 'ENOENT') continue;
  if (result.error) console.error(result.error.message);
  process.exitCode = result.status ?? 1;
  return;
}
console.error('請先安裝 Python 3.9 或更新版本。');
process.exitCode = 1;
