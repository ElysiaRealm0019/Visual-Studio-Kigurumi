const { contextBridge, ipcRenderer } = require('electron');
contextBridge.exposeInMainWorld('vskGuides', {
  open: () => ipcRenderer.invoke('open-product-guides'),
});
window.addEventListener('click', event => {
  const link = event.target.closest?.('a[download]');
  if (!link?.href.startsWith('vsk://studio/api/')) return;
  event.preventDefault();
  ipcRenderer.send('save-attachment', link.href);
}, true);
ipcRenderer.on('navigate', (_, route) => {
  if (location.pathname !== route) {
    history.pushState(null, '', route);
    window.dispatchEvent(new PopStateEvent('popstate'));
  }
});
