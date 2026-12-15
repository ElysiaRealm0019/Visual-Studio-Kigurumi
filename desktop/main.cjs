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
const windows = process.platform === 'win32';
if (windows && process.env.LOCALAPPDATA && !app.commandLine.hasSwitch('user-data-dir')) {
  const local = path.join(process.env.LOCALAPPDATA, app.name);
  fs.mkdirSync(local, { recursive: true });
  app.setPath('userData', local);
}
let endpoint, serviceToken;
let win, service, socketDir, quitting = false, ready = false;
protocol.registerSchemesAsPrivileged([{ scheme: 'vsk', privileges: {
  standard: true, secure: true, supportFetchAPI: true, corsEnabled: true, stream: true
} }]);

// Stream events and multipart uploads through the main process on both platforms.
function api(request, url) {
  if (!ready) return Promise.resolve(new Response(null, { status: 503 }));
  return new Promise((resolve, reject) => {
    const headers = {};
    for (const key of ['content-type', 'accept', 'authorization', 'range']) {
      if (request.headers.has(key)) headers[key] = request.headers.get(key);
    }
    if (windows) headers['x-vsk-desktop'] = serviceToken;
    const upstream = http.request({
      ...endpoint, path: url.pathname + url.search,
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
  const env = { ...process.env };
  if (!windows) {
    socketDir = fs.mkdtempSync(path.join(os.tmpdir(), 'vsk-'));
    endpoint = { socketPath: path.join(socketDir, 'api') };
    env.PATH = `${env.PATH}:/opt/homebrew/bin:/usr/local/bin:${os.homedir()}/.local/bin:/Applications/Blender.app/Contents/MacOS`;
  }
  const bin = path.join(process.resourcesPath, 'service', windows ? 'vsk-service.exe' : 'vsk-service');
  service = spawn(bin, windows ? [] : [endpoint.socketPath], {
    cwd: data, stdio: ['pipe', 'pipe', 'inherit'], windowsHide: true, env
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
      if (ready) return;
      if (windows) {
        const match = /^VSK_READY (\d+) ([a-f0-9]{64})$/.exec(line);
        if (!match) return;
        endpoint = { host: '127.0.0.1', port: Number(match[1]) };
        serviceToken = match[2];
      } else if (line !== 'VSK_READY') return;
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
    ...(!windows && { titleBarStyle: 'hiddenInset', trafficLightPosition: { x: 14, y: 15 } }),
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
    if (!windows && !quitting) { event.preventDefault(); win.hide(); }
  });
  win.once('ready-to-show', show);
  Menu.setApplicationMenu(Menu.buildFromTemplate([
    {label: app.name, submenu: [ {role:'about'}, {type:'separator'},
      {label:'设置…', accelerator:'CmdOrCtrl+,', click:()=>navigate('/settings')},
      {type:'separator'}, ...(!windows ? [{role:'hide'}, {role:'hideOthers'}, {role:'unhide'}] : []), {role:'quit'} ]},
    {label:'项目', submenu: [
      {label:'项目列表', accelerator:'CmdOrCtrl+Shift+P', click:()=>navigate('/')},
      {label:windows ? '打开数据目录' : '在 Finder 中显示数据目录', click:()=>shell.openPath(data)},
      {type:'separator'}, {role:'close'} ]},
    {role:'editMenu'}, {label:'显示', submenu:[{role:'resetZoom'}, {role:'zoomIn'}, {role:'zoomOut'}, {role:'togglefullscreen'}]},
    ...(!windows ? [{role:'windowMenu'}] : [])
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
  if (windows) app.on('window-all-closed', () => app.quit());
  app.on('activate', () => win && show());
  app.on('second-instance', () => win && show());
  app.on('before-quit', () => {
    quitting = true;
    service?.stdin.end();
    if (socketDir) fs.rmSync(socketDir, { recursive: true, force: true });
  });
  app.whenReady().then(bootstrap).catch(fail);
}
