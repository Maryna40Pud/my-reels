// Renders each <section class="slide"> of src/carousel.html to slides/NN.png (1080x1350)
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1200, height: 1400 }, deviceScaleFactor: 1 });
  await p.goto('file://' + path.join(__dirname, 'src/carousel.html'));
  await p.evaluate(() => document.fonts.ready);
  await p.waitForTimeout(400);
  for (let i = 1; i <= 5; i++) {
    await p.locator('#s' + i).screenshot({ path: path.join(__dirname, `slides/0${i}.png`) });
  }
  await b.close();
})();
