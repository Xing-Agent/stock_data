const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch();
  for (const n of ['stock', 'strategy']) {
    const p = await b.newPage({ viewport: { width: 1080, height: 800 }, deviceScaleFactor: 2 });
    await p.goto('file://' + process.cwd() + '/' + n + '.html');
    await p.screenshot({ path: n + '.png', fullPage: true });
    await p.close();
  }
  await b.close();
})();
