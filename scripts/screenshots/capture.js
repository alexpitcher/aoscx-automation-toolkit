// Drives CXEdit like a person would and photographs it. Started by run.sh.
const { chromium, devices } = require('playwright');
const path = require('path');
const out = process.argv[2], APP = 'http://127.0.0.1:5001';
const SWITCHES = [['192.0.2.10', 'Example switch 1'], ['192.0.2.11', 'Example switch 2']];

(async () => {
  const browser = await chromium.launch();
  const phone = await (await browser.newContext({ ...devices['iPhone 13'], defaultBrowserType: undefined })).newPage();
  phone.setDefaultTimeout(20000);
  const shot = (page, name, options) => page.screenshot({ path: path.join(out, `${name}.png`), ...options });

  // Each pictured edit must really be accepted by the switch.
  const saved = async click => {
    const [reply] = await Promise.all([phone.waitForResponse(r => r.request().method() === 'PATCH'), click()]);
    if (!reply.ok()) throw new Error(`saving failed: ${reply.status()}`);
  };

  for (const [ip_address, name] of SWITCHES) {
    const added = await phone.request.post(`${APP}/api/switches`, { data: { ip_address, name } });
    if (!added.ok()) throw new Error(`adding ${ip_address} failed: ${added.status()}`);
  }
  await phone.goto(`${APP}/mobile`, { waitUntil: 'networkidle' });
  await phone.click('.nav-tab[data-tab="manage"]');
  await phone.selectOption('#manage-switch-selector', SWITCHES[0][0]);
  await phone.waitForFunction(() => document.getElementById('device-model').textContent.includes('6300'));
  await phone.waitForTimeout(1500); // the "loaded" messages fade out
  await shot(phone, 'phone-overview');

  await phone.click('.subnav-btn[data-section="interfaces"]');
  await phone.waitForSelector('.interface-item');
  await phone.click('.interface-item:has-text("Desk 3") .edit-btn');
  await phone.fill('#interface-description', 'Desk 3, standing desk');
  await phone.waitForTimeout(500);
  await shot(phone, 'phone-edit-interface');
  await saved(() => phone.click('#interface-edit-save'));

  await phone.click('.subnav-btn[data-section="vlans"]');
  await phone.waitForSelector('.vlan-item:has-text("Guests")');
  await phone.click('.vlan-item:has-text("Guests") .edit-btn');
  await phone.fill('#vlan-edit-name', 'Visitors');
  await phone.waitForTimeout(500);
  await shot(phone, 'phone-edit-vlan');
  await saved(() => phone.click('#vlan-edit-save'));
  await phone.waitForSelector('.vlan-item:has-text("Visitors")');

  const desktop = await (await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 })).newPage();
  desktop.setDefaultTimeout(20000);
  await desktop.goto(`${APP}/?desktop=true`, { waitUntil: 'networkidle' });
  await desktop.selectOption('#switch-selector', SWITCHES[0][0]);
  await desktop.click('#list-vlans-btn');
  await desktop.waitForSelector('#vlans-container :text("Visitors")');
  await desktop.waitForTimeout(6000); // the messages in the corner go away
  await shot(desktop, 'desktop', { fullPage: true });
  await browser.close();
})().catch(e => { console.error(e.message); process.exit(1); });
