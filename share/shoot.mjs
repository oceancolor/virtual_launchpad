// CDP 截图脚本：在线上页面点击「播放」后截取完整页面（桌面 + 手机）
import { writeFileSync } from 'node:fs';

const URL_LIVE = 'https://christmas-live-grid.app.workbuddy.host/?sharecode=GSHWFH64MC';
const OUT = 'C:/Users/Administrator/WorkBuddy/2026-12-07-02-55-31/share/';
const sleep = ms => new Promise(r => setTimeout(r, ms));

async function getWs() {
  for (let i = 0; i < 40; i++) {
    try {
      const r = await fetch('http://127.0.0.1:9333/json/list');
      const list = await r.json();
      const p = list.find(t => t.type === 'page');
      if (p) return p.webSocketDebuggerUrl;
    } catch (e) {}
    await sleep(250);
  }
  throw new Error('no debug target');
}

const ws = new WebSocket(await getWs());
await new Promise(r => ws.addEventListener('open', r));
let id = 0;
const pend = new Map();
ws.addEventListener('message', ev => {
  const m = JSON.parse(ev.data);
  if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); }
});
function send(method, params = {}) {
  return new Promise(res => { const i = ++id; pend.set(i, res); ws.send(JSON.stringify({ id: i, method, params })); });
}

await send('Page.enable');
await send('Runtime.enable');

async function shoot(name, width, height, dsf, mobile) {
  await send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: dsf, mobile });
  await send('Page.navigate', { url: URL_LIVE });
  await sleep(3500);
  const r = await send('Runtime.evaluate', { expression: `(()=>{document.getElementById('play').click(); return 'clicked';})()`, awaitPromise: true, userGesture: true });
  await sleep(3100);
  const st = await send('Runtime.evaluate', { expression: `JSON.stringify({playing:document.body.classList.contains('playing'),bar:document.getElementById('bar').textContent,chd:document.getElementById('chd').textContent,sw:document.documentElement.scrollWidth,cw:document.documentElement.clientWidth,sh:document.documentElement.scrollHeight})` });
  const info = JSON.parse(st.result.result.value);
  console.log(name, JSON.stringify(info));
  const clipH = info.sh;
  const shot = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true, clip: { x: 0, y: 0, width: info.cw, height: clipH, scale: 1 } });
  writeFileSync(OUT + name, Buffer.from(shot.result.data, 'base64'));
  // 手机再加一张首屏（844 高）
  if (mobile) {
    const first = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: false });
    writeFileSync(OUT + name.replace('.png', '-fold.png'), Buffer.from(first.result.data, 'base64'));
  }
}

await shoot('live-desktop-playing.png', 1440, 1000, 1, false);
await shoot('live-mobile-playing.png', 390, 844, 3, true);
ws.close();
console.log('done');
process.exit(0);
