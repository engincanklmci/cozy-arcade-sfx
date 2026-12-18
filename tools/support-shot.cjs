/* Evidence for the Cozy Arcade SFX support affordance: the button sits in the transport bar
   above the fold, DOM-clicking it opens the panel, the itch.io link is a real anchor with the
   right href/target/rel, the EN and TR asks are both painted, there is no horizontal overflow
   at four viewports, touch targets are >=44px on dpr>1, ids are unique, and the page still
   never touches the network. Headless Chrome + CDP, same shape as keyring/tools/support-shot.cjs.

     node tools/support-shot.cjs
     OUT=/tmp/where node tools/support-shot.cjs
*/
const fs = require('fs');
const path = require('path');
const os = require('os');
const cp = require('child_process');

const FILE = 'file://' + path.join(__dirname, '..', 'index.html');
const SRC = path.join(__dirname, '..', 'index.html');
const PORT = +(process.env.PORT || 9475);            /* 9471-9474 are busy elsewhere */
const OUT = process.env.OUT || path.join(os.tmpdir(), 'upstate', 'sfx-support');
const UDD = path.join(os.tmpdir(), 'sfx-support-chrome');
const PACK_URL = 'https://engincanklmci.itch.io/cozy-arcade-sfx';

fs.rmSync(UDD, { recursive: true, force: true });
fs.mkdirSync(OUT, { recursive: true });

const CHROME = process.env.CHROME ||
  ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
   '/Applications/Chromium.app/Contents/MacOS/Chromium'].find(p => fs.existsSync(p));
if (!CHROME) { console.error('Chrome not found'); process.exit(2); }

const chrome = cp.spawn(CHROME, ['--headless=new', `--remote-debugging-port=${PORT}`,
  `--user-data-dir=${UDD}`, '--no-first-run', '--mute-audio', 'about:blank'],
  { stdio: 'ignore' });

const wait = ms => new Promise(r => setTimeout(r, ms));
const F = [];
const ok = (c, label, extra) => { if (!c) F.push(label + (extra !== undefined ? ' → ' + JSON.stringify(extra) : '')); };

(async () => {
  let url = null;
  for (let i = 0; i < 120; i++) {
    try {
      /* the PAGE target; /json/version is the browser endpoint and has no Page/Runtime domains */
      const r = await fetch(`http://127.0.0.1:${PORT}/json/new?about:blank`, { method: 'PUT' });
      const t = await r.json();
      url = t.webSocketDebuggerUrl;
      if (url) break;
    } catch (e) {}
    await wait(250);
  }
  if (!url) throw new Error('chrome never came up');
  const ws = new WebSocket(url);
  await new Promise(res => ws.addEventListener('open', res));

  let id = 0;
  const pending = new Map();
  const external = [];
  ws.addEventListener('message', e => {
    const m = JSON.parse(e.data);
    if (m.method === 'Network.requestWillBeSent') {
      const u = m.params.request.url;
      if (!/^(file|data|devtools):/.test(u)) external.push(u);
    }
    if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
  });
  const send = (method, params = {}, ms = 20000) => new Promise(res => {
    const i = ++id;
    const to = setTimeout(() => { if (pending.has(i)) { pending.delete(i); res({ __timeout: true }); } }, ms);
    pending.set(i, m => { clearTimeout(to); if (m.error) console.log('CDP', method, JSON.stringify(m.error)); res(m); });
    ws.send(JSON.stringify({ id: i, method, params }));
  });
  const ev = async expr => {
    const r = await send('Runtime.evaluate', {
      expression: '(function(){try{' + expr + '}catch(e){return JSON.stringify({__err:String(e.message||e)})}})()',
      returnByValue: true, awaitPromise: true });
    if (r.__timeout) return { __err: 'evaluate timed out' };
    const inner = r.result || {};
    if (inner.exceptionDetails) return { __err: String((inner.exceptionDetails.exception || {}).description || '').split('\n')[0] };
    const v = inner.result ? inner.result.value : null;
    try { return JSON.parse(v); } catch (e) { return v; }
  };
  const shot = async name => {
    const r = await send('Page.captureScreenshot', { format: 'png' });
    if (r.result && r.result.data) fs.writeFileSync(path.join(OUT, name + '.png'), Buffer.from(r.result.data, 'base64'));
  };
  await send('Page.enable'); await send('Runtime.enable'); await send('Network.enable');

  const VPS = {
    'phone-360': [360, 640, 2], 'phone-390': [390, 844, 3],
    'phone-land': [844, 390, 3], 'desktop': [1440, 900, 1],
  };
  const rows = [];

  for (const name of Object.keys(VPS)) {
    const [w, h, dpr] = VPS[name];
    const touch = dpr > 1;
    await send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: dpr, mobile: touch });
    await send('Emulation.setTouchEmulationEnabled', { enabled: touch, maxTouchPoints: touch ? 5 : 1 });
    await send('Page.navigate', { url: FILE });
    await send('Page.bringToFront');
    await wait(2400);

    const closed = await ev(`
      var b=document.getElementById('supportBtn');
      if(!b) return JSON.stringify({btn:false});
      var r=b.getBoundingClientRect();
      return JSON.stringify({btn:true,label:b.textContent.trim(),w:Math.round(r.width),h:Math.round(r.height),
        inBar:!!b.closest('.bar'),
        inFold:r.top>=-1&&r.bottom<=window.innerHeight+1&&window.scrollY===0,
        top:Math.round(r.top),bottom:Math.round(r.bottom),
        panelHidden:document.getElementById('support').hidden,
        expanded:b.getAttribute('aria-expanded'),
        ovfX:document.documentElement.scrollWidth-window.innerWidth,
        coarse:matchMedia('(pointer:coarse)').matches});`);
    ok(closed && closed.btn, name + ': #supportBtn yok', closed);
    ok(closed && closed.inBar, name + ': Support butonu aksiyon satırının (.bar) dışında', closed);
    ok(closed && closed.inFold, name + ': Support butonu ilk ekranın altında', closed && [closed.top, closed.bottom, h]);
    ok(closed && closed.panelHidden && closed.expanded === 'false', name + ': panel kapanış durumunda değil', closed);
    ok(closed && closed.ovfX === 0, name + ': kapalıyken yatay taşma', closed && closed.ovfX);
    if (!closed || closed.__err || !closed.btn) { rows.push({ vp: name, error: closed }); continue; }

    /* drive the UI the way the task demands: a real DOM .click(), not Input.dispatchTouchEvent */
    const open = await ev(`
      document.getElementById('supportBtn').click();
      var p=document.getElementById('support'), a=document.getElementById('supLink');
      var de=document.documentElement, pr=p.getBoundingClientRect();
      var els=document.querySelectorAll('.bar button,.bar input,.pacts a,.pacts button,.grid .play,.grid .dl');
      var min=1e9, worst='', minBtn=1e9;
      for(var i=0;i<els.length;i++){ var el=els[i];
        if(el.closest('[hidden]')) continue;
        var r=el.getBoundingClientRect(); if(!r.width||!r.height) continue;
        var m=Math.round(Math.min(r.width,r.height));
        if(el.tagName!=='INPUT') minBtn=Math.min(minBtn,m);
        if(m<min){min=m;worst=el.tagName+'.'+el.className;} }
      var bodyEn=p.querySelector('.pbody').textContent.trim();
      var bodyTr=p.querySelector('.ptr').textContent.trim();
      return JSON.stringify({
        visible:!p.hidden, expanded:document.getElementById('supportBtn').getAttribute('aria-expanded'),
        isAnchor:a.tagName==='A', href:a.getAttribute('href'), target:a.getAttribute('target'), rel:a.getAttribute('rel'),
        linkText:a.textContent.trim(), title:p.querySelector('.ptitle').textContent.trim(),
        bodyEn:bodyEn, bodyTr:bodyTr, note:p.querySelector('.pnote').textContent.trim(),
        panelTop:Math.round(pr.top),
        ovfX:de.scrollWidth-window.innerWidth,
        minTap:min===1e9?0:min, minBtn:minBtn===1e9?0:minBtn, worst:worst,
        linkH:Math.round(a.getBoundingClientRect().height),
        closeH:Math.round(document.getElementById('supClose').getBoundingClientRect().height),
        coarse:matchMedia('(pointer:coarse)').matches});`);
    ok(open && !open.__err, name + ': panel okunamadı', open);
    if (!open || open.__err) { rows.push({ vp: name, error: open }); continue; }

    ok(open.visible && open.expanded === 'true', name + ': Support paneli açılmıyor', [open.visible, open.expanded]);
    ok(open.isAnchor, name + ': bağış bağlantısı <a> değil', open.linkText);
    ok(open.href === PACK_URL, name + ': href yanlış', open.href);
    ok(open.target === '_blank', name + ': target=_blank değil', open.target);
    ok(/noopener/.test(open.rel || '') && /noreferrer/.test(open.rel || ''), name + ': rel noopener noreferrer eksik', open.rel);
    ok(/itch\.io/.test(open.linkText), name + ': bağlantı metninde itch.io geçmiyor', open.linkText);
    ok(!!open.title && open.bodyEn.length > 60 && !!open.note, name + ': başlık/gövde/altnot boş', [open.title, open.bodyEn.length, open.note]);
    ok(open.bodyTr.length > 40 && open.bodyTr !== open.bodyEn, name + ': TR metni yok veya EN ile aynı', open.bodyTr.slice(0, 40));
    ok(open.ovfX === 0, name + ': açık panelde yatay taşma', open.ovfX);
    ok(touch ? open.minTap >= 44 : true, name + ': dokunma hedefi 44px altı (dpr>1)', [open.minTap, open.worst, 'coarse=' + open.coarse]);
    ok(open.minBtn >= (touch ? 44 : 15), name + ': buton/bağlantı dokunma hedefi aşırı küçük', [open.minBtn, 'coarse=' + open.coarse]);
    ok(open.linkH >= (touch ? 44 : 28), name + ': itch.io bağlantısı 44px altı', [open.linkH, 'coarse=' + open.coarse]);
    ok(open.closeH >= (touch ? 44 : 28), name + ': Hide butonu 44px altı', open.closeH);

    await shot(name + '-support-open');

    /* closing paths: Hide button, re-open, Escape. Dispatch on body (bubbles to the page's
       document listener) — a bare dispatchEvent() targets window, which document listeners
       never see, and that silently faked a broken Escape once already. */
    const closeCycle = await ev(`
      document.getElementById('supClose').click();
      var h1=document.getElementById('support').hidden;
      document.getElementById('supportBtn').click();
      var shown=!document.getElementById('support').hidden;
      document.body.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',bubbles:true,cancelable:true}));
      return JSON.stringify({hide:h1, reopens:shown, escCloses:document.getElementById('support').hidden});`);
    ok(closeCycle && closeCycle.hide && closeCycle.reopens && closeCycle.escCloses, name + ': aç/kapa döngüsü bozuk', closeCycle);

    /* a real mouse pointer on the button, not just a synthetic DOM click (touch dispatch is
       unreliable in headless, per the keyring harness notes — mouse is not) */
    await ev("window.scrollTo(0,0)");
    const bb = await ev(`var r=document.getElementById('supportBtn').getBoundingClientRect();
      return JSON.stringify({x:r.left+r.width/2,y:r.top+r.height/2});`);
    let realTap = 'no-rect';
    if (bb && typeof bb.x === 'number') {
      await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: bb.x, y: bb.y });
      await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: bb.x, y: bb.y, button: 'left', buttons: 1, clickCount: 1 });
      await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: bb.x, y: bb.y, button: 'left', buttons: 0, clickCount: 1 });
      await wait(200);
      realTap = await ev('return !document.getElementById("support").hidden;');
      await ev('document.getElementById("supClose").click();');
    }
    ok(realTap === true, name + ': gerçek fare dokunuşu paneli açmadı', realTap);

    /* live-DOM duplicate ids (cards are built at runtime) */
    const domDup = await ev(`
      var seen={},dup=[];var n=document.querySelectorAll('[id]');
      for(var i=0;i<n.length;i++){var v=n[i].id;if(seen[v]&&dup.indexOf(v)<0)dup.push(v);seen[v]=1;}
      return JSON.stringify(dup);`);
    ok(Array.isArray(domDup) && domDup.length === 0, name + ': DOM id tekrarı', domDup);

    rows.push({ vp: name, label: closed.label, top: closed.top, bottom: closed.bottom,
      minTap: open.minTap, linkH: open.linkH, coarse: open.coarse,
      ovfX: [closed.ovfX, open.ovfX], href: open.href, realMouseTap: realTap });
  }

  /* static-source guarantees, independent of any viewport */
  const src = fs.readFileSync(SRC, 'utf8');
  ok(src.includes(PACK_URL), 'href kaynakta yok');
  const occurrences = src.split(PACK_URL).length - 1;
  const inHref = (src.match(new RegExp('href="' + PACK_URL.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '"', 'g')) || []).length;
  ok(occurrences === inHref, 'itch paket bağlantısı href dışında bir yerde duruyor', { occurrences, inHref });
  const inSrcAttr = (src.match(/(?:^|[\s(])(?:src|srcset|poster)\s*=\s*["'][^"']*itch\.io/gm) || []);
  ok(inSrcAttr.length === 0, 'bağlantı bir kaynak niteliğinde (ağ isteği açar)', inSrcAttr.slice(0, 3));
  const ids = (src.match(/\bid="([A-Za-z0-9_-]+)"/g) || []).map(s => s.split('"')[1]);
  const dup = Array.from(new Set(ids.filter((v, i) => ids.indexOf(v) !== i)));
  ok(dup.length === 0, 'kaynakta tekrarlanan DOM id', dup);
  ok(external.length === 0, 'sayfa dışarı istek attı (zero-network iddiası kırıldı)', external.slice(0, 4));

  console.log(JSON.stringify(rows, null, 1));
  console.log('external requests:', external.length ? external.slice(0, 5) : 'none');
  console.log('screenshots:');
  for (const f of fs.readdirSync(OUT)) console.log('  ' + path.join(OUT, f));
  console.log('\nFAILURES:', F.length ? F.join(' ;; ') : 'none');
  ws.close(); chrome.kill();
  process.exit(F.length ? 1 : 0);
})().catch(e => { console.error('FAIL', e.message); chrome.kill(); process.exit(1); });
