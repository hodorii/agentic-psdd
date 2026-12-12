// Opens each diagram in the bpmn.io viewers (bpmn-js, dmn-js) inside headless Chrome and returns their import warnings.
import { existsSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const BROWSER_CANDIDATES = ['/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'];
const VIEWER_SCRIPTS = ['bpmn-js/dist/bpmn-viewer.production.min.js', 'dmn-js/dist/dmn-viewer.production.min.js'];

export function findBrowser() {
  return process.env.CHROME_PATH || BROWSER_CANDIDATES.find(existsSync) || null;
}

function browserPath() {
  const path = findBrowser();
  if (!path) throw new Error('no Chrome or Chromium found; set CHROME_PATH');
  return path;
}

async function importInViewer(page, kind, xml) {
  return page.evaluate(async (kind, xml) => {
    const container = document.getElementById('canvas');
    container.innerHTML = '';
    const viewer = kind === 'bpmn' ? new window.BpmnJS({ container }) : new window.DmnJS({ container });
    const messages = [];
    const collect = (label, result) => (result?.warnings ?? []).forEach((warning) => messages.push(`${label}: ${warning.message}`));
    try {
      collect('import', await viewer.importXML(xml));
      if (kind === 'bpmn') {
        for (const diagram of viewer.getDefinitions().diagrams.slice(1)) collect(`diagram ${diagram.id}`, await viewer.open(diagram));
      } else {
        const initialView = viewer.getActiveView();
        for (const view of viewer.getViews().filter((view) => view !== initialView)) collect(`${view.type} ${view.element.id}`, await viewer.open(view));
      }
    } catch (error) {
      messages.push(`import failed: ${error.message}`);
    } finally {
      viewer.destroy();
    }
    return messages;
  }, kind, xml);
}

export async function renderWarnings(files) {
  const puppeteer = (await import('puppeteer-core')).default;
  const browser = await puppeteer.launch({ executablePath: browserPath(), headless: true });
  const warnings = new Map();
  try {
    const page = await browser.newPage();
    await page.setContent('<div id="canvas" style="width:1600px;height:1000px"></div>');
    for (const script of VIEWER_SCRIPTS) await page.addScriptTag({ path: require.resolve(script) });
    for (const file of files) {
      const kind = file.endsWith('.dmn') ? 'dmn' : 'bpmn';
      warnings.set(file, (await importInViewer(page, kind, readFileSync(file, 'utf8'))).map((message) => ({ rule: `${kind}-render`, message })));
    }
  } finally {
    await browser.close();
  }
  return warnings;
}
