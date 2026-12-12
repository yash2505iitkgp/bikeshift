const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
const { resolve } = require('node:path');
const { chromium } = require('playwright');
(async () => {
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH || '/usr/bin/chromium', args:['--no-sandbox']});
 try {
  const page=await browser.newPage({viewport:{width:375,height:800}});
  const errors=[]; page.on('pageerror', e=>errors.push(e.message));
  await page.goto(pathToFileURL(resolve('site/index.html')).href);
  assert.equal(await page.locator('#station option').count(),12);
  assert.equal(await page.locator('#day option').count(),9);
  assert.equal(await page.locator('#chart polyline').count(),2);
  assert.equal(await page.locator('#reviews tr').count(),5);
  assert.ok((await page.locator('#coverage').textContent()).includes('2,592'));
  await page.selectOption('#station',{index:2});
  await page.selectOption('#day','2025-01-31');
  await page.selectOption('#hour','17');
  await page.selectOption('#model','zero');
  assert.match(await page.locator('#summary').textContent(),/^17:00 local:.*forecast 0\.$/);
  assert.match(await page.locator('#chart-title').textContent(),/2025-01-31/);
  assert.equal(await page.locator('#values tr').count(),24);
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth === window.innerWidth));
  assert.deepEqual(errors,[]);
  console.log('Chromium: controls, chart, data rows, ranking, small-screen width, no runtime errors.');
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
