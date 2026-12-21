// 1038 期权日线取数：在 Lin 的 Chrome 里、页面开在 http://44.219.45.87:8081/ 上跑（云端连不上这台服务器）。
// Key 不在这里：跑之前在页面里设 window.OK = '<key>'；window.PX = 每只标的每月最高最低收盘价（cloud 生成）。
// 做法：每只标的 × 每个到期月份 → 列出当月到期的全部合约（含已到期）→ 行权价落在「到期前 120~7 天那几个月
// 最低收盘 ×0.7 ～ 最高收盘 ×1.3」以内的留下 → 每张合约取到期前 121 天到到期日的日线（不复权）
// → 这一个月的行压成 gzip 存进浏览器本地库（IndexedDB），断了重开会跳过已存的月份。
(() => {
  const ULS = [['SPY', ['SPY']], ['QQQ', ['QQQ']], ['AAPL', ['AAPL']], ['MSFT', ['MSFT']], ['NVDA', ['NVDA']],
               ['TSLA', ['TSLA']], ['AMZN', ['AMZN']], ['META', ['META', 'FB']], ['AMD', ['AMD']], ['JPM', ['JPM']]];
  const M_FROM = 201406, M_TO = 202704, CONC = 40;  // 1221 实测：这家期权日线 2014-06-02 才开始有；并发 40 和 70 都是每秒约 13 次（服务器上限）
  const S = window.ST = window.ST || { log: [], done: 0, todo: 0, calls: 0, err: 0, rows: 0, cur: '', running: false, stop: false };
  const log = m => { S.log.push(new Date().toISOString().slice(11, 19) + ' ' + m); if (S.log.length > 300) S.log.shift(); };
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  // ---- IndexedDB ----
  const idb = () => new Promise((res, rej) => { const q = indexedDB.open('opt1038', 1); q.onupgradeneeded = () => { q.result.createObjectStore('chunk'); q.result.createObjectStore('meta'); }; q.onsuccess = () => res(q.result); q.onerror = () => rej(q.error); });
  const put = async (st, k, v) => { const db = await idb(); return new Promise((res, rej) => { const t = db.transaction(st, 'readwrite'); t.objectStore(st).put(v, k); t.oncomplete = () => res(); t.onerror = () => rej(t.error); }); };
  const keys = async st => { const db = await idb(); return new Promise((res, rej) => { const q = db.transaction(st).objectStore(st).getAllKeys(); q.onsuccess = () => res(q.result); q.onerror = () => rej(q.error); }); };
  const get = async (st, k) => { const db = await idb(); return new Promise((res, rej) => { const q = db.transaction(st).objectStore(st).get(k); q.onsuccess = () => res(q.result); q.onerror = () => rej(q.error); }); };
  window.IDB = { put, keys, get };
  // ---- HTTP ----
  async function G(path) {
    for (let i = 0; i < 8; i++) {
      try {
        S.calls++;
        const r = await fetch(path, { headers: { 'X-API-Key': window.OK } });
        if (r.status === 200) return await r.json();
        if (r.status === 404) return { results: [] };
        if (r.status === 401 || r.status === 403) throw new Error('KEY ' + r.status + ' ' + (await r.text()).slice(0, 100));
      } catch (e) { if (String(e).includes('KEY')) throw e; }
      S.err++; await sleep(1000 * (i + 1) * (i + 1));
    }
    throw new Error('8 次都失败 ' + path.slice(0, 120));
  }
  const local = u => u.replace(/^https?:\/\/[^/]+/, '');
  async function listMonth(alias, ym) {
    const y = Math.floor(ym / 100), m = ym % 100, last = new Date(Date.UTC(y, m, 0)).getUTCDate();
    const a = `${y}-${String(m).padStart(2, '0')}-01`, b = `${y}-${String(m).padStart(2, '0')}-${last}`;
    const out = [];
    for (const exp of ['true', 'false']) {
      let url = `/v3/reference/options/contracts?underlying_ticker=${alias}&expired=${exp}&expiration_date.gte=${a}&expiration_date.lte=${b}&limit=1000`;
      while (url) { const j = await G(url); out.push(...(j.results || [])); url = j.next_url ? local(j.next_url) : null; }
    }
    return out;
  }
  function band(ul, expStr) {
    const P = window.PX[ul], e = new Date(expStr + 'T00:00:00Z');
    const d0 = new Date(e - 120 * 864e5), d1 = new Date(e - 7 * 864e5);
    const idx = d => (d.getUTCFullYear() - Math.floor(P.m0 / 100)) * 12 + d.getUTCMonth() + 1 - P.m0 % 100;
    let i0 = Math.max(0, idx(d0)), i1 = Math.min(P.lo.length - 1, idx(d1));
    if (i0 > P.lo.length - 1) i0 = P.lo.length - 1;
    if (i1 < i0) i1 = i0;
    return [Math.min(...P.lo.slice(i0, i1 + 1)) * 0.7, Math.max(...P.hi.slice(i0, i1 + 1)) * 1.3];
  }
  const ds = t => new Date(t).toISOString().slice(0, 10);
  async function doMonth(ul, aliases, ym) {
    let cs = [];
    for (const al of aliases) cs.push(...await listMonth(al, ym));
    const seen = new Set(); cs = cs.filter(c => !seen.has(c.ticker) && seen.add(c.ticker));
    const keep = cs.filter(c => { const [lo, hi] = band(ul, c.expiration_date); return c.strike_price >= lo && c.strike_price <= hi; });
    const lines = []; let k = 0, nrow = 0;
    async function worker() {
      while (k < keep.length) {
        const c = keep[k++];
        const e = new Date(c.expiration_date + 'T00:00:00Z'), f = ds(e - 121 * 864e5);
        const j = await G(`/v2/aggs/ticker/${c.ticker}/range/1/day/${f}/${c.expiration_date}?adjusted=false&limit=50000`);
        for (const r of (j.results || [])) {
          lines.push(`${ds(r.t + 12 * 36e5)},${c.ticker},${ul},${c.underlying_ticker},${c.expiration_date},${c.strike_price},${c.contract_type === 'call' ? 'C' : 'P'},${c.shares_per_contract},${r.o},${r.h},${r.l},${r.c},${r.v},${r.vw ?? ''},${r.n ?? ''}\n`);
          nrow++;
        }
      }
    }
    await Promise.all(Array.from({ length: CONC }, worker));
    const gz = await new Response(new Blob(lines).stream().pipeThrough(new CompressionStream('gzip'))).blob();
    await put('chunk', `${ul}|${ym}`, gz);
    await put('meta', `${ul}|${ym}`, { listed: cs.length, kept: keep.length, rows: nrow, gz: gz.size, at: new Date().toISOString() });
    S.rows += nrow;
    return [cs.length, keep.length, nrow, gz.size];
  }
  window.RUN = async function () {
    if (S.running) return 'already running';
    S.running = true; S.stop = false;
    try {
      const have = new Set(await keys('meta'));
      const jobs = [];
      // 先把 10 只票 2014-2021 取完（1038 要的），再取 2022 以后
      for (const [a, b] of [[M_FROM, 202112], [202201, M_TO]]) for (const [ul, al] of ULS) for (let ym = a; ym <= b; ym = ym % 100 === 12 ? ym + 89 : ym + 1) if (!have.has(`${ul}|${ym}`)) jobs.push([ul, al, ym]);
      S.todo = jobs.length; S.done = 0; log(`开跑：还剩 ${jobs.length} 个「标的×月份」`);
      for (const [ul, al, ym] of jobs) {
        if (S.stop) { log('停了'); break; }
        S.cur = `${ul} ${ym}`;
        try { const r = await doMonth(ul, al, ym); S.done++; log(`${ul} ${ym}: 列出 ${r[0]} 留 ${r[1]} 行 ${r[2]} gz ${(r[3] / 1e6).toFixed(1)}MB`); }
        catch (e) { log(`${ul} ${ym} 出错 ${e}`); if (String(e).includes('KEY')) { S.stop = true; break; } }
      }
      log('==== 这一轮跑完 ====');
    } finally { S.running = false; S.cur = ''; }
  };
  window.STATUS = () => ({ cur: S.cur, done: S.done, todo: S.todo, rows: S.rows, calls: S.calls, err: S.err, running: S.running, last: S.log.slice(-6) });
  return 'loaded';
})();
