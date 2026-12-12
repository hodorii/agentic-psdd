#!/usr/bin/env node
// Standard conformance of BPMN and DMN files: moddle parse warnings, bpmnlint, and with --render the bpmn.io viewer import warnings.
// Usage: node bpmn_check.mjs [--render] [--strict] [--max-flow-nodes <n>] [--config <bpmnlintrc>] <file or directory>...
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { BpmnModdle } from 'bpmn-moddle';
import { DmnModdle } from 'dmn-moddle';
import { Linter } from 'bpmnlint';
import NodeResolver from 'bpmnlint/lib/resolver/node-resolver.js';

const USAGE = 'usage: bpmn_check.mjs [--render] [--strict] [--max-flow-nodes <n>] [--config <bpmnlintrc>] <file or directory>...';
const DEFAULT_LINT_CONFIG = { extends: 'bpmnlint:recommended' };
const LEVELS = { error: 'error', warn: 'warning', info: 'warning' };

function parseArguments(argv) {
  const options = { shouldRender: false, isStrict: false, maxFlowNodes: null, lintConfig: DEFAULT_LINT_CONFIG, paths: [] };
  for (let index = 0; index < argv.length; index++) {
    if (argv[index] === '--render') options.shouldRender = true;
    else if (argv[index] === '--strict') options.isStrict = true;
    else if (argv[index] === '--max-flow-nodes') options.maxFlowNodes = /^[1-9]\d*$/.test(argv[index + 1] ?? '') ? Number(argv[++index]) : NaN;
    else if (argv[index] === '--config') options.lintConfig = JSON.parse(readFileSync(argv[++index], 'utf8'));
    else options.paths.push(argv[index]);
  }
  return options;
}

function diagramFiles(path) {
  if (!statSync(path).isDirectory()) return [path];
  return readdirSync(path, { withFileTypes: true })
    .filter((entry) => entry.name !== 'node_modules')
    .sort((left, right) => left.name.localeCompare(right.name))
    .flatMap((entry) => (entry.isDirectory() ? diagramFiles(join(path, entry.name)) : /\.(bpmn|dmn)$/.test(entry.name) ? [join(path, entry.name)] : []));
}

function lineOf(xml, elementId) {
  const index = elementId ? xml.indexOf(`id="${elementId}"`) : -1;
  return index < 0 ? 1 : xml.slice(0, index).split('\n').length;
}

async function parseFindings(moddle, rule, xml) {
  try {
    const { rootElement, warnings } = await moddle.fromXML(xml);
    return { rootElement, findings: warnings.map((warning) => ({ level: 'error', rule, line: lineOf(xml, warning.element?.id), message: warning.message })) };
  } catch (error) {
    return { rootElement: null, findings: [{ level: 'error', rule, line: 1, message: error.message }] };
  }
}

async function lintFindings(rootElement, xml, lintConfig) {
  const reports = await new Linter({ config: lintConfig, resolver: new NodeResolver() }).lint(rootElement);
  return Object.entries(reports).flatMap(([rule, entries]) =>
    entries.map((entry) => ({ level: LEVELS[entry.category] ?? 'error', rule: `bpmnlint/${rule}`, line: lineOf(xml, entry.id), message: `${entry.id}: ${entry.message}` })));
}

function countFlowNodes(flowElements = []) {
  return flowElements.reduce((total, element) => total + (element.$instanceOf('bpmn:FlowNode') ? 1 : 0) + countFlowNodes(element.flowElements), 0);
}

function sizeFindings(rootElement, maxFlowNodes) {
  if (maxFlowNodes === null) return [];
  const count = rootElement.rootElements.filter((element) => element.$instanceOf('bpmn:Process')).reduce((total, process) => total + countFlowNodes(process.flowElements), 0);
  return count > maxFlowNodes ? [{ level: 'error', rule: 'overview-size', line: 1, message: `${count} flow nodes, more than the ${maxFlowNodes} an overview diagram may hold` }] : [];
}

async function staticFindings(file, options) {
  const xml = readFileSync(file, 'utf8');
  if (file.endsWith('.dmn')) return (await parseFindings(new DmnModdle(), 'dmn-xml', xml)).findings;
  const { rootElement, findings } = await parseFindings(new BpmnModdle(), 'bpmn-xml', xml);
  return rootElement ? findings.concat(await lintFindings(rootElement, xml, options.lintConfig), sizeFindings(rootElement, options.maxFlowNodes)) : findings;
}

async function main(argv) {
  const options = parseArguments(argv);
  if (options.paths.length === 0) {
    console.error(USAGE);
    return 2;
  }
  if (options.maxFlowNodes !== null && !(Number.isInteger(options.maxFlowNodes) && options.maxFlowNodes > 0)) {
    console.error(`--max-flow-nodes needs a positive integer\n${USAGE}`);
    return 2;
  }
  const missing = options.paths.filter((path) => !existsSync(path));
  if (missing.length > 0) {
    console.error(`no such file or directory: ${missing.join(', ')}\n${USAGE}`);
    return 2;
  }
  const files = options.paths.flatMap(diagramFiles);
  const findingsByFile = new Map();
  for (const file of files) findingsByFile.set(file, await staticFindings(file, options));
  if (options.shouldRender) {
    const { renderWarnings } = await import('./render_check.mjs');
    for (const [file, warnings] of await renderWarnings(files)) {
      findingsByFile.get(file).push(...warnings.map((warning) => ({ level: 'warning', line: 1, ...warning })));
    }
  }
  let errors = 0, warnings = 0;
  for (const [file, findings] of findingsByFile) {
    for (const finding of findings) {
      console.log(`${file}:${finding.line}: ${finding.level} [${finding.rule}] ${finding.message.replace(/\s+/g, ' ').trim()}`);
      finding.level === 'error' ? errors++ : warnings++;
    }
  }
  console.log(`${errors} errors, ${warnings} warnings`);
  return errors > 0 || (options.isStrict && warnings > 0) ? 1 : 0;
}

process.exitCode = await main(process.argv.slice(2));
