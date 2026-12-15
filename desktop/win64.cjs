// Reuse the macOS resource allowlist. Keep the Windows service in a separate
// staging directory so a local cross-platform checkout cannot mix binaries.
const { build } = require('./package.json');

module.exports = {
  ...build,
  electronDist: 'node_modules/electron/dist',
  extraResources: build.extraResources.map(resource => resource.to === 'service'
    ? { ...resource, from: 'build/win64/dist/vsk-service' }
    : resource),
  win: {
    icon: 'build/win64/icon.ico',
    target: [{ target: 'nsis', arch: ['x64'] }],
    artifactName: 'VSK-${version}-win-${arch}-setup.${ext}',
  },
  nsis: {
    oneClick: false,
    perMachine: false,
    allowToChangeInstallationDirectory: true,
    deleteAppDataOnUninstall: false,
  },
};
