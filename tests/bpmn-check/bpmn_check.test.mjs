import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const FIXTURES = join(HERE, 'fixtures');
const TOOL_DIRECTORY = join(HERE, '..', '..', 'skills', 'kiro-biz-process', 'scripts', 'bpmn-check');
const TOOL = join(TOOL_DIRECTORY, 'bpmn_check.mjs');

const require = createRequire(join(TOOL_DIRECTORY, 'package.json'));
const missingPackage = (names) => names.find((name) => { try { require.resolve(name); return false; } catch { return true; } });
const STATIC_SKIP = missingPackage(['bpmn-moddle', 'dmn-moddle', 'bpmnlint']) && `dependencies missing: run npm ci in ${TOOL_DIRECTORY}`;

function runCheck(...args) {
  const result = spawnSync(process.execPath, [TOOL, ...args], { encoding: 'utf8', timeout: 120000 });
  return { code: result.status, lines: result.stdout.trim().split('\n'), stderr: result.stderr };
}

function rulesOf(lines) {
  return lines.slice(0, -1).map((line) => line.match(/\[([^\]]+)\]/)[1]);
}

async function renderUnavailableReason() {
  if (STATIC_SKIP) return STATIC_SKIP;
  const missing = missingPackage(['puppeteer-core', 'bpmn-js', 'dmn-js']);
  if (missing) return `${missing} not installed (optional, needed by --render)`;
  const { findBrowser } = await import(join(TOOL_DIRECTORY, 'render_check.mjs'));
  return findBrowser() ? null : 'no Chrome or Chromium (set CHROME_PATH)';
}

test('valid diagrams pass every static check', { skip: STATIC_SKIP }, () => {
  const { code, lines } = runCheck(join(FIXTURES, 'valid.bpmn'), join(FIXTURES, 'valid.dmn'));
  assert.equal(code, 0, lines.join('\n'));
  assert.deepEqual(lines, ['0 errors, 0 warnings']);
});

test('moddle warnings and bpmnlint recommended findings are reported per file', { skip: STATIC_SKIP }, () => {
  const { code, lines } = runCheck(join(FIXTURES, 'flawed.bpmn'));
  assert.equal(code, 1);
  const rules = rulesOf(lines);
  assert.ok(rules.includes('bpmn-xml'), lines.join('\n'));
  for (const rule of ['bpmnlint/start-event-required', 'bpmnlint/end-event-required']) assert.ok(rules.includes(rule), `${rule}: ${lines.join('\n')}`);
  assert.ok(lines.every((line, index) => index === lines.length - 1 || line.startsWith(join(FIXTURES, 'flawed.bpmn'))), lines.join('\n'));
});

test('a diagram above --max-flow-nodes is an overview-size error', { skip: STATIC_SKIP }, () => {
  const { code, lines } = runCheck('--max-flow-nodes', '1', join(FIXTURES, 'valid.bpmn'));
  assert.equal(code, 1);
  assert.deepEqual(rulesOf(lines), ['overview-size']);
});

test('a diagram within --max-flow-nodes passes and the option needs a positive integer', { skip: STATIC_SKIP }, () => {
  assert.equal(runCheck('--max-flow-nodes', '30', join(FIXTURES, 'valid.bpmn')).code, 0);
  assert.equal(runCheck('--max-flow-nodes', 'many', join(FIXTURES, 'valid.bpmn')).code, 2);
});

test('flow nodes count subprocess content, call activities and boundary events, and the cap is inclusive', { skip: STATIC_SKIP }, () => {
  const nested = join(FIXTURES, 'nested-no-di.bpmn');
  const FLOW_NODES = 9;
  const sizeLines = (cap) => runCheck('--max-flow-nodes', String(cap), nested).lines.filter((line) => line.includes('[overview-size]'));
  assert.deepEqual(sizeLines(FLOW_NODES), []);
  const reported = sizeLines(FLOW_NODES - 1);
  assert.equal(reported.length, 1);
  assert.match(reported[0], new RegExp(`${FLOW_NODES} flow nodes`));
});

test('--max-flow-nodes without a value or with a flag as value is a usage error', { skip: STATIC_SKIP }, () => {
  assert.equal(runCheck(join(FIXTURES, 'valid.bpmn'), '--max-flow-nodes').code, 2);
  assert.equal(runCheck('--max-flow-nodes', '--strict', join(FIXTURES, 'valid.bpmn')).code, 2);
  assert.equal(runCheck('--max-flow-nodes', '0x1e', join(FIXTURES, 'valid.bpmn')).code, 2);
});

test('unparsable DMN is an error', { skip: STATIC_SKIP }, () => {
  const { code, lines } = runCheck(join(FIXTURES, 'broken.dmn'));
  assert.equal(code, 1);
  assert.deepEqual(rulesOf(lines), ['dmn-xml']);
});

test('a directory is searched for .bpmn and .dmn files', { skip: STATIC_SKIP }, () => {
  const { lines } = runCheck(FIXTURES);
  const files = new Set(lines.slice(0, -1).map((line) => line.split(':')[0]));
  assert.deepEqual([...files].sort(), ['broken.dmn', 'flawed.bpmn', 'nested-no-di.bpmn'].map((name) => join(FIXTURES, name)));
});

test('no input or a missing path is a usage error', { skip: STATIC_SKIP }, () => {
  assert.equal(runCheck().code, 2);
  const missing = runCheck(join(FIXTURES, 'no-such-file.bpmn'));
  assert.equal(missing.code, 2);
  assert.match(missing.stderr, /no-such-file\.bpmn/);
});

test('render check reports viewer import warnings', { skip: (await renderUnavailableReason()) ?? false }, () => {
  const clean = runCheck('--render', join(FIXTURES, 'valid.bpmn'), join(FIXTURES, 'valid.dmn'));
  assert.equal(clean.code, 0, clean.lines.join('\n') + clean.stderr);
  const duplicate = runCheck('--render', join(FIXTURES, 'duplicate-di.dmn'));
  assert.equal(duplicate.code, 0, 'viewer warnings do not fail the run');
  assert.deepEqual([...new Set(rulesOf(duplicate.lines))], ['dmn-render'], duplicate.lines.join('\n') + duplicate.stderr);
  assert.equal(runCheck('--render', '--strict', join(FIXTURES, 'duplicate-di.dmn')).code, 1, '--strict fails on warnings');
});
