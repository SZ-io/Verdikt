// The snow choice (#99), kept in the browser's storage. Pure: the storage is passed in, so Node
// tests every case. The snow is on unless "off" was stored; storage that is missing or throws means
// on, and a failed save is ignored (the page still switches, it just is not remembered).

export const STORAGE_KEY = "verdikt-snow";
const OFF = "off";
const ON = "on";

export function readSnow(storage) {
  if (!storage) return true;
  try {
    return storage.getItem(STORAGE_KEY) !== OFF;
  } catch {
    return true;
  }
}

export function saveSnow(storage, on) {
  if (!storage) return;
  try {
    storage.setItem(STORAGE_KEY, on ? ON : OFF);
  } catch {
    // Storage full or blocked: the choice lasts for this page only.
  }
}
