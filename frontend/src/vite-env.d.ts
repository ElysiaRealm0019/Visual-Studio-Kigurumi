/// <reference types="vite/client" />

declare const __KIGCRAFT_BUILD_DATE__: string;

interface Window {
  vskGuides?: { open: () => Promise<boolean> };
}
