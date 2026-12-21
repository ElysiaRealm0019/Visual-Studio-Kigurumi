const { _electron } = require('playwright-core');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const assert = require('node:assert/strict');

const executablePath = process.platform === 'win32'
  ? path.resolve('release/win-unpacked/Visual Studio Kigurumi.exe')
  : path.resolve('release', process.arch === 'arm64' ? 'mac-arm64' : 'mac',
    'Visual Studio Kigurumi.app/Contents/MacOS/Visual Studio Kigurumi');
const data = fs.mkdtempSync(path.join(os.tmpdir(), 'vsk-test-'));

async function run(reopen) {
  const app = await _electron.launch({ executablePath, args: [`--user-data-dir=${data}`], timeout: 15000 });
  app.process().stderr.on('data', data => process.stderr.write(data));
  try {
    const page = await app.firstWindow({ timeout: 12000 });
    page.setDefaultTimeout(9000);
    page.on('pageerror', e => console.error(e.message));
    page.on('console', msg => { if (msg.type() === 'error') console.error(msg.text()); });
    await page.locator('.ide-home-main').waitFor();
    const guides = await page.evaluate(() => fetch('/api/settings/product-guides').then(r => r.json()));
    assert.equal(guides.total, 0, 'Clean installs must have no bundled product guides');
    if (!reopen) {
      const settings = await page.evaluate(() => fetch('/api/settings').then(r => r.json()));
      assert.equal(settings.library.profiles.length, 0);
      assert.deepEqual(settings.overridden, []);
    }
    if (reopen) {
      await page.locator('.ide-project-card').filter({ hasText: 'VSK smoke' }).waitFor();
      await page.locator('.ide-project-menu button').click();
      await app.evaluate(({ dialog }, filePath) => {
        dialog.showSaveDialog = async () => ({ canceled: false, filePath });
      }, path.join(data, 'export.vkp'));
      const saved = new Promise((resolve, reject) => {
        const watcher = fs.watch(data, (_, file) => {
          if (file === 'export.vkp') { clearTimeout(timer); watcher.close(); resolve(); }
        });
        const timer = setTimeout(() => { watcher.close(); reject(new Error('Export timed out')); }, 8000);
      });
      await Promise.all([saved, page.locator('a[download]').click()]);
      await page.locator('input[accept=".vkp"]').setInputFiles(path.join(data, 'export.vkp'));
      await page.locator('.ide-agent').waitFor();
      await page.waitForFunction(() => document.querySelector('.ide-ref-thumb img')?.naturalWidth > 0);
      console.log('Project persisted across restart');
      return;
    }
    await page.locator('.ide-welcome button').click();
    const dialog = page.locator('.ide-dialog');
    await dialog.locator('input').fill('VSK smoke');
    assert.equal(await dialog.evaluate(el => getComputedStyle(el).animationName), 'vsk-pop');
    await dialog.locator('[type=submit]').click();
    await page.locator('.ide-agent').waitFor();
    const preferences = page.locator('.chat-options');
    await preferences.locator('button').last().click();
    await page.getByRole('menuitem').last().click();
    const effort = await preferences.locator('button').last().textContent();
    await page.locator('.ide-sidebar input[type=file]').setInputFiles(path.resolve('../frontend/public/logo.png'));
    await page.waitForFunction(() => document.querySelector('.ide-ref-thumb img')?.naturalWidth > 0);
    console.log('Reference upload and rendering passed');
    const toggle = page.locator('.ide-titlebar button[data-active]');
    await toggle.click();
    await page.locator('.ide-agent').waitFor({ state: 'detached' });
    await toggle.click();
    await page.locator('.ide-agent').waitFor();
    assert.equal(await preferences.locator('button').last().textContent(), effort);
    await page.locator('a[href="/settings"]').click();
    await page.locator('.ide-home-main section').first().waitFor();
    await page.locator('#agent_llm_provider .catalog-bar button').first().click();
    const catalogSearch = page.locator('#agent_llm_provider .catalog-search input');
    await catalogSearch.fill('vsk-test-model');
    await catalogSearch.press('Enter');
    await page.locator('.settings-footer .ide-button-primary').click();
    await page.locator('.settings-footer .settings-ready').waitFor();
    assert.ok(fs.existsSync(path.join(data, 'Studio/runtime/settings-overrides.json')));
    await page.locator('.ide-titlebar a[href="/"]').click();
    await page.locator('.ide-project-card > button').first().click();
    await preferences.locator('button').first().click();
    await page.getByRole('menuitem').filter({ hasText: 'vsk-test-model' }).click();
    assert.equal(await preferences.locator('button').first().textContent(), 'vsk-test-model');
    assert.equal(await preferences.locator('button').last().textContent(), effort);
    await page.locator('a[href="/settings"]').click();
    await page.locator('.ide-home-main section').first().waitFor();
    await page.emulateMedia({ reducedMotion: 'reduce' });
    assert.equal(await page.locator('.ide-home-main').evaluate(el => getComputedStyle(el).animationName), 'none');
    console.log('Project creation, workspace, panels, settings and motion passed');
  } finally {
    await app.close();
  }
}
run(false).then(() => run(true)).finally(() => fs.rmSync(data, { recursive: true, force: true }))
  .catch(error => { console.error(error); process.exitCode = 1; });
