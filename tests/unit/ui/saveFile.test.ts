import { afterEach, describe, expect, it, vi } from 'vitest';
import { saveTextFile } from '../../../src/ui/kit/saveFile';

afterEach(() => vi.unstubAllGlobals());

const android = (nativePromise: (...a: unknown[]) => Promise<unknown>) =>
  vi.stubGlobal('window', { Capacitor: { getPlatform: () => 'android', nativePromise } });

describe('saveTextFile in the Android app', () => {
  it('hands the file to the system picker instead of clicking a link the WebView ignores', async () => {
    const native = vi.fn(async () => ({ saved: true }));
    android(native);
    expect(await saveTextFile('Åberg.json', '{"a":1}')).toBe(true);
    expect(native).toHaveBeenCalledWith('SaveFile', 'saveText', { name: 'Åberg.json', text: '{"a":1}' });
  });

  it('is not a success when the player closes the picker', async () => {
    android(async () => ({ saved: false }));
    expect(await saveTextFile('a.json', '{}')).toBe(false);
  });

  it('passes a write error on, so the dialog can show it', async () => {
    android(async () => { throw new Error('The file could not be written: no space'); });
    await expect(saveTextFile('a.json', '{}')).rejects.toThrow('no space');
  });
});
