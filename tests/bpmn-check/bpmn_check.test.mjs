import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const FIXTURES = join(HERE, 'fixtures');
const TOOL_DIRECTORY = join(HERE, '..', '..', 'skills', 'kiro-biz-process', 'scripts', 'bpmn-check');
const TOOL = join(TOOL_DIRECTORY, 'bpmn_check.mjs');

function runCheck(...args) {
  const result = spawnSync(process.execPath, [TOOL, ...args], { encoding: 'utf8', timeout: 120000 });
  return { code: result.status, lines: result.stdout.trim().split('\n'), stderr: result.stderr };
}

function rulesOf(lines) {
  return lines.slice(0, -1).map((line) => line.match(/\[([^\]]+)\]/)[1]);
}

function renderUnavailableReason() {
  const require = createRequire(join(TOOL_DIRECTORY, 'package.json'));
  for (const name of ['puppeteer-core', 'bpmn-js', 'dmn-js']) {
    try { require.resolve(name); } catch { return `${name} not installed`; }
  }
  const browser = process.env.CHROME_PATH || ['/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser'].find(existsSync);
  return browser ? null : 'no Chrome or Chromium (set CHROME_PATH)';
}

test('valid diagrams pass every static check', () => {
  const { code, lines } = runCheck(join(FIXTURES, 'valid.bpmn'), join(FIXTURES, 'valid.dmn'));
  assert.equal(code, 0, lines.join('\n'));
  assert.deepEqual(lines, ['0 errors, 0 warnings']);
});

test('moddle warnings and bpmnlint recommended findings are reported per file', () => {
  const { code, lines } = runCheck(join(FIXTURES, 'flawed.bpmn'));
  assert.equal(code, 1);
  const rules = rulesOf(lines);
  assert.ok(rules.includes('bpmn-xml'), lines.join('\n'));
  for (const rule of ['bpmnlint/start-event-required', 'bpmnlint/end-event-required']) assert.ok(rules.includes(rule), `${rule}: ${lines.join('\n')}`);
  assert.ok(lines.every((line, index) => index === lines.length - 1 || line.startsWith(join(FIXTURES, 'flawed.bpmn'))), lines.join('\n'));
});

test('unparsable DMN is an error', () => {
  const { code, lines } = runCheck(join(FIXTURES, 'broken.dmn'));
  assert.equal(code, 1);
  assert.deepEqual(rulesOf(lines), ['dmn-xml']);
});

test('a directory is searched for .bpmn and .dmn files', () => {
  const { lines } = runCheck(FIXTURES);
  const files = new Set(lines.slice(0, -1).map((line) => line.split(':')[0]));
  assert.deepEqual([...files].sort(), ['broken.dmn', 'flawed.bpmn'].map((name) => join(FIXTURES, name)));
});

test('no input is a usage error', () => {
  assert.equal(runCheck().code, 2);
});

test('render check reports viewer import warnings', { skip: renderUnavailableReason() ?? false }, () => {
  const clean = runCheck('--render', join(FIXTURES, 'valid.bpmn'), join(FIXTURES, 'valid.dmn'));
  assert.equal(clean.code, 0, clean.lines.join('\n') + clean.stderr);
  const duplicate = runCheck('--render', join(FIXTURES, 'duplicate-di.dmn'));
  assert.equal(duplicate.code, 0, 'viewer warnings do not fail the run');
  assert.deepEqual([...new Set(rulesOf(duplicate.lines))], ['dmn-render'], duplicate.lines.join('\n') + duplicate.stderr);
  assert.equal(runCheck('--render', '--strict', join(FIXTURES, 'duplicate-di.dmn')).code, 1, '--strict fails on warnings');
});
