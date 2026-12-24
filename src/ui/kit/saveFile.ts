// Gives the player a text file: a browser download, or in the Android app the system's "save as" picker. The app's WebView has no
// downloads, so a link click there does nothing at all (SaveFilePlugin.java does the work instead).

import { h } from './dom';

interface NativeBridge {
  getPlatform?(): string;
  nativePromise?(plugin: string, method: string, options: object): Promise<{ saved?: boolean }>;
}

/** Offers `text` as a JSON file. Resolves false when the player closed the picker; throws when the file could not be written. */
export async function saveTextFile(name: string, text: string): Promise<boolean> {
  const bridge = (window as { Capacitor?: NativeBridge }).Capacitor;
  if (bridge?.nativePromise && bridge.getPlatform?.() === 'android') {
    return !!(await bridge.nativePromise('SaveFile', 'saveText', { name, text })).saved;
  }
  const url = URL.createObjectURL(new Blob([text], { type: 'application/json' }));
  const a = h('a', { attrs: { href: url, download: name }, style: { display: 'none' } });
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
  return true;
}
