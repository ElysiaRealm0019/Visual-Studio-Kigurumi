const { app, BrowserWindow, dialog, ipcMain, Menu, nativeTheme, net, protocol, shell } = require('electron');
const { pipeline } = require('node:stream/promises');
const { randomUUID } = require('node:crypto');
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const http = require('node:http');
const os = require('node:os');
const path = require('node:path');
const { Readable } = require('node:stream');
const { pathToFileURL } = require('node:url');
const { createInterface } = require('node:readline');

const home = 'vsk://studio';
const frontend = path.join(process.resourcesPath, 'frontend');
let win, service, socketDir, quitting = false, ready = false;
protocol.registerSchemesAsPrivileged([{ scheme: 'vsk', privileges: {
  standard: true, secure: true, supportFetchAPI: true, corsEnabled: true, stream: true
} }]);

// Preserve streamed assistant events and multipart uploads without binding a TCP port.
function api(request, url) {
  return new Promise((resolve, reject) => {
    const headers = {};
    for (const key of ['content-type', 'accept', 'authorization', 'range']) {
      if (request.headers.has(key)) headers[key] = request.headers.get(key);
    }
    const upstream = http.request({
      socketPath: path.join(socketDir, 'api'), path: url.pathname + url.search,
      method: request.method, headers, signal: request.signal, agent: false
    }, response => {
      const headers = new Headers();
      for (const key of ['content-type', 'content-disposition', 'cache-control', 'content-range']) {
        if (response.headers[key]) headers.set(key, response.headers[key]);
      }
      const status = response.statusCode;
      const empty = request.method === 'HEAD' || [204, 205, 304].includes(status);
      if (empty) response.resume();
      resolve(new Response(empty ? null : Readable.toWeb(response), { status, headers }));
    });
    upstream.on('error', reject);
    if (request.body) Readable.fromWeb(request.body).on('error', e => upstream.destroy(e)).pipe(upstream);
    else upstream.end();
  });
}

async function saveAttachment(event, href) {
  if (event.senderFrame !== win.webContents.mainFrame || !href.startsWith(home + '/api/')) return;
  try {
    const url = new URL(href);
    const response = await api(new Request(url), url);
    if (!response.ok) throw new Error(`导出失败 (${response.status})`);
    const disposition = response.headers.get('content-disposition') || '';
    const name = disposition.match(/filename="([^"]+)"/)?.[1] || decodeURIComponent(url.pathname);
    const { canceled, filePath } = await dialog.showSaveDialog(win, { defaultPath: path.basename(name) });
    if (canceled || !filePath) return response.body.cancel();
    const tmp = path.join(path.dirname(filePath), `.vsk-${randomUUID()}`);
    try {
      await pipeline(Readable.fromWeb(response.body), fs.createWriteStream(tmp, { flags: 'wx' }));
      await fs.promises.rename(tmp, filePath);
    } finally {
      await fs.promises.rm(tmp, { force: true });
    }
  } catch (error) {
    dialog.showErrorBox('无法保存文件', error.message);
  }
}

async function handle(request) {
  const url = new URL(request.url);
  if (url.host !== 'studio') return new Response(null, { status: 404 });
  if (url.pathname.startsWith('/api/')) return api(request, url);
  if (url.pathname === '/launch') return net.fetch(pathToFileURL(path.join(__dirname, 'splash.html')).href);
  const file = path.resolve(frontend, '.' + decodeURIComponent(url.pathname));
  if (!file.startsWith(frontend + path.sep) && file !== frontend) return new Response(null, { status: 404 });
  const asset = fs.statSync(file, { throwIfNoEntry: false })?.isFile() ? file : path.join(frontend, 'index.html');
  return net.fetch(pathToFileURL(asset).href);
}

function startService(data) {
  fs.mkdirSync(path.join(data, 'ref'), { recursive: true });
  socketDir = fs.mkdtempSync(path.join(os.tmpdir(), 'vsk-'));
  const bin = path.join(process.resourcesPath, 'service', 'vsk-service');
  service = spawn(bin, [path.join(socketDir, 'api')], {
    cwd: data, stdio: ['pipe', 'pipe', 'inherit'],
    env: { ...process.env, PATH: `${process.env.PATH}:/opt/homebrew/bin:/usr/local/bin:${os.homedir()}/.local/bin:/Applications/Blender.app/Contents/MacOS` }
  });
  return new Promise((resolve, reject) => {
    const timeout = setTimeout(() => reject(new Error('VSK 本地服务启动超时')), 30000);
    service.once('error', reject);
    service.once('exit', code => {
      clearTimeout(timeout);
      if (quitting) return;
      if (ready) fail(new Error(`VSK 本地服务已停止 (${code})`));
      else reject(new Error(`VSK 本地服务启动失败 (${code})`));
    });
    createInterface({ input: service.stdout }).on('line', line => {
      if (line !== 'VSK_READY') return;
      clearTimeout(timeout);
      ready = true;
      resolve();
    });
  });
}

function show() {
  if (win.isMinimized()) win.restore();
  win.show();
  win.focus();
}

function navigate(route) {
  if (!ready) return;
  show();
  win.webContents.send('navigate', route);
}

async function bootstrap() {
  const data = path.join(app.getPath('userData'), 'Studio');
  protocol.handle('vsk', handle);
  ipcMain.on('save-attachment', saveAttachment);
  ipcMain.handle('open-product-guides', async event => {
    if (event.senderFrame !== win.webContents.mainFrame || !event.senderFrame.url.startsWith(home + '/')) return false;
    const folder = path.join(data, 'ref', 'guides');
    await fs.promises.mkdir(folder, { recursive: true });
    return !(await shell.openPath(folder));
  });
  win = new BrowserWindow({
    width: 1420, height: 910, minWidth: 1024, minHeight: 650, show: false,
    titleBarStyle: 'hiddenInset', trafficLightPosition: { x: 14, y: 15 },
    backgroundColor: nativeTheme.shouldUseDarkColors ? '#0a1426' : '#f4f7fc',
    webPreferences: { sandbox: true, contextIsolation: true, preload: path.join(__dirname, 'preload.cjs') }
  });
  win.webContents.setWindowOpenHandler(({url}) => {
    if (url.startsWith('https://')) void shell.openExternal(url);
    return {action: 'deny'};
  });
  win.webContents.on('will-navigate', (event, url) => {
    if (!url.startsWith(home + '/')) event.preventDefault();
  });
  win.on('close', event => {
    if (!quitting) { event.preventDefault(); win.hide(); }
  });
  win.once('ready-to-show', show);
  Menu.setApplicationMenu(Menu.buildFromTemplate([
    {label: app.name, submenu: [ {role:'about'}, {type:'separator'},
      {label:'设置…', accelerator:'Cmd+,', click:()=>navigate('/settings')},
      {type:'separator'}, {role:'hide'}, {role:'hideOthers'}, {role:'unhide'}, {role:'quit'} ]},
    {label:'项目', submenu: [
      {label:'项目列表', accelerator:'Cmd+Shift+P', click:()=>navigate('/')},
      {label:'在 Finder 中显示数据目录', click:()=>shell.openPath(data)},
      {type:'separator'}, {role:'close'} ]},
    {role:'editMenu'}, {label:'显示', submenu:[{role:'resetZoom'}, {role:'zoomIn'}, {role:'zoomOut'}, {role:'togglefullscreen'}]},
    {role:'windowMenu'}
  ]));
  await Promise.all([win.loadURL(home + '/launch'), startService(data)]);
  await win.loadURL(home + '/');
}

function fail(error) {
  if (!quitting) dialog.showErrorBox('Visual Studio Kigurumi', error.message);
  app.quit();
}

if (!app.requestSingleInstanceLock()) app.quit();
else {
  app.on('activate', () => win && show());
  app.on('second-instance', () => win && show());
  app.on('before-quit', () => {
    quitting = true;
    service?.stdin.end();
    if (socketDir) fs.rmSync(socketDir, { recursive: true, force: true });
  });
  app.whenReady().then(bootstrap).catch(fail);
}
