// Renders every <section class="slide"> of src/carousel.html to slides/NN.png (1080x1350)
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1200, height: 1400 }, deviceScaleFactor: 1 });
  await p.goto('file://' + path.join(__dirname, 'src/carousel.html'));
  await p.evaluate(() => document.fonts.ready);
  await p.waitForTimeout(400);
  const slides = p.locator('section.slide');
  const n = await slides.count();
  for (let i = 0; i < n; i++) {
    await slides.nth(i).screenshot({ path: path.join(__dirname, `slides/${String(i + 1).padStart(2, '0')}.png`) });
  }
  await b.close();
  console.log(n + ' slides');
})();
