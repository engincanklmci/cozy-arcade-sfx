/* Real captures of the Cozy Arcade SFX preview page for the itch kit.
   The page draws its waveforms from the actual WAV bytes, so a screenshot of it is a genuine
   capture of the product, not a mock-up. Same headless-Chrome-over-CDP approach as the other
   projects' tools/shots-*.cjs.

     node tools/sfx-shots.cjs
     OUT=/tmp/where node tools/sfx-shots.cjs
*/
const fs = require('fs');
const path = require('path');
const os = require('os');
const { spawn } = require('child_process');

const PORT = 9421;
const UDD = path.join(os.tmpdir(), 'sfx-kit-chrome');
const OUT = process.env.OUT || path.join(os.tmpdir(), 'upstate', 'sfx-shots');
const FILE = 'file://' + path.join(__dirname, '..', 'index.html');
const wait = ms => new Promise(r => setTimeout(r, ms));

fs.rmSync(UDD, { recursive: true, force: true });
fs.mkdirSync(OUT, { recursive: true });

const CANDIDATES = [
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/Applications/Chromium.app/Contents/MacOS/Chromium',
  '/usr/bin/google-chrome', '/usr/bin/chromium',
];
const CHROME = process.env.CHROME || CANDIDATES.find(p => fs.existsSync(p)) || 'chrome';
const chrome = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${PORT}`,
  `--user-data-dir=${UDD}`, '--no-first-run', '--disable-gpu', '--mute-audio', 'about:blank'],
  { stdio: 'ignore' });

function wsConnect(url) {
  return new Promise((res, rej) => {
    const ws = new WebSocket(url);
    ws.onopen = () => res(ws);
    ws.onerror = e => rej(new Error('ws ' + e.message));
  });
}

(async () => {
  let target = null;
  for (let i = 0; i < 80 && !target; i++) {
    await wait(300);
    try {
      const r = await fetch(`http://127.0.0.1:${PORT}/json/list`).then(x => x.json());
      target = r.find(t => t.type === 'page');
    } catch (e) { /* chrome still booting */ }
  }
  if (!target) throw new Error('no chrome target');

  const ws = await wsConnect(target.webSocketDebuggerUrl);
  let id = 0;
  const pending = new Map();
  ws.onmessage = m => {
    const d = JSON.parse(m.data);
    if (d.id && pending.has(d.id)) { pending.get(d.id)(d); pending.delete(d.id); }
  };
  const send = (method, params) => new Promise(res => {
    const n = ++id;
    pending.set(n, res);
    ws.send(JSON.stringify({ id: n, method, params }));
  });
  const ev = async (method, params) => {
    const r = await send(method, params);
    if (r.error) throw new Error(method + ': ' + JSON.stringify(r.error));
    return r.result;
  };
  const js = async expression => {
    const r = await ev('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    return r.result && r.result.value;
  };

  await ev('Page.enable');
  await ev('Runtime.enable');

  // [name, width, height, dpr, scrollY]
  const SHOTS = [
    ['hero', 1440, 900, 1, 0],
    ['grid', 1440, 900, 1, 900],          // the waveform grid, scrolled
    ['cover', 1260, 1000, 1, 0],          // 5:4, the itch cover ratio
    ['cover-grid', 1260, 1000, 1, 640],   // 5:4 on the grid itself
    ['wide', 1750, 760, 1, 0],            // itch header ratio
    ['wide-grid', 1750, 760, 1, 820],
    ['detail', 1440, 900, 2, 620],        // 2x so a single tile can be cropped without softening
    ['transport', 1440, 900, 2, 150],
  ];

  await ev('Emulation.setDeviceMetricsOverride',
    { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
  await ev('Page.navigate', { url: FILE });
  await wait(2600);

  const doc = await js('JSON.stringify({h: document.body.scrollHeight, w: document.body.scrollWidth})');
  console.log('document', doc);

  for (const [name, w, h, dpr, sy] of SHOTS) {
    await ev('Emulation.setDeviceMetricsOverride',
      { width: w, height: h, deviceScaleFactor: dpr, mobile: false });
    await ev('Page.navigate', { url: FILE });
    await wait(2200);
    await js(`window.scrollTo(0, Math.min(${sy}, document.body.scrollHeight - ${h}))`);
    await wait(900);
    const shot = await ev('Page.captureScreenshot', { format: 'png', captureBeyondViewport: false });
    const file = path.join(OUT, name + '.png');
    fs.writeFileSync(file, Buffer.from(shot.data, 'base64'));
    console.log('wrote', file, fs.statSync(file).size);
  }

  ws.close();
  chrome.kill();
  process.exit(0);
})().catch(e => { console.error(e); chrome.kill(); process.exit(1); });
