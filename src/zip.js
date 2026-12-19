// Flat, uncompressed ZIP32 archives for offline batch downloads.
(function (root) {
  'use strict';

  const utf8 = new TextEncoder();
  const unsafe = /[\\/:*?"<>|\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]/;
  const reserved = /^(con|prn|aux|nul|com[1-9]|lpt[1-9])(\.|$)/i;
  const crcTable = new Uint32Array(256);
  for (let i = 0; i < crcTable.length; i++) {
    let n = i;
    for (let k = 0; k < 8; k++) n = (n >>> 1) ^ ((n & 1) ? 0xedb88320 : 0);
    crcTable[i] = n;
  }

  function filename(index, id, source) {
    const ext = typeof source === 'string' && source.match(/\.(?:step|stp|stl)$/i);
    if (!ext || !Number.isSafeInteger(index) || index < 0 || index >= 65534) {
      throw Error('Expected a zero-based position and a STEP, STP or STL source.');
    }
    const prefix = String(index + 1).padStart(3, '0') + '_';
    const clean = String(id ?? '').normalize('NFC').replace(/^[. ]+|[. ]+$/g, '');
    // Keep the complete prefix and extension, and never cut a UTF-8 character.
    let stem = '', available = 255 - prefix.length - ext[0].length;
    for (const char of clean) {
      const safe = unsafe.test(char) ? '_' : char;
      available -= utf8.encode(safe).length;
      if (available < 0) break;
      stem += safe;
    }
    return prefix + (stem || 'part') + ext[0];
  }

  function header(name, size, crc, offset) {
    const central = offset !== undefined;
    const length = central ? 46 : 30;
    const bytes = new Uint8Array(length + name.length);
    const view = new DataView(bytes.buffer);
    view.setUint32(0, central ? 0x02014b50 : 0x04034b50, true);
    if (central) {
      view.setUint16(4, 20, true);      // Created by ZIP 2.0
      view.setUint32(42, offset, true); // Corresponding local header
    }
    const start = central ? 6 : 4;
    view.setUint16(start, 20, true);
    view.setUint16(start + 2, 0x0800, true); // UTF-8; zero method means stored
    view.setUint16(start + 8, 0x0021, true); // Fixed DOS date 1980-01-01
    view.setUint32(start + 10, crc, true);
    view.setUint32(start + 14, size, true);
    view.setUint32(start + 18, size, true);
    view.setUint16(start + 22, name.length, true);
    bytes.set(name, length);
    return bytes;
  }

  async function build(entries) {
    if (!Array.isArray(entries) || entries.length >= 65535) {
      throw Error('Expected an array of up to 65,534 ZIP entries.');
    }
    const names = new Set(), local = [], directory = [];
    let offset = 0, directorySize = 0, processed = 0;
    for (const { name, data } of entries) {
      if (typeof name !== 'string' || !name || unsafe.test(name) || reserved.test(name) ||
          /^[. ]|[. ]$/.test(name)) throw Error('Expected a safe, flat ZIP filename.');
      const key = name.normalize('NFC').toLowerCase();
      if (names.has(key)) throw Error('Duplicate ZIP filename: ' + name);
      names.add(key);
      const encoded = utf8.encode(name);
      if (encoded.length > 255) throw Error('ZIP filenames cannot exceed 255 UTF-8 bytes.');
      if (!(data instanceof Uint8Array)) throw Error('ZIP data must be a Uint8Array.');
      const size = data.byteLength;
      directorySize += 46 + encoded.length;
      const next = offset + 30 + encoded.length + size;
      if (next + directorySize + 22 >= 0xffffffff) throw Error('Archive exceeds the ZIP32 size limit.');

      let crc = 0xffffffff;
      for (let i = 0; i < size; i++) crc = (crc >>> 8) ^ crcTable[(crc ^ data[i]) & 255];
      crc = (crc ^ 0xffffffff) >>> 0;
      local.push(header(encoded, size, crc), data);
      directory.push(header(encoded, size, crc, offset));
      offset = next;
      // Allow the browser to paint progress during large downloads.
      processed += size;
      if (processed >= 8 * 1024 * 1024) {
        await new Promise(resolve => setTimeout(resolve, 0));
        processed = 0;
      }
    }
    const end = new DataView(new ArrayBuffer(22));
    end.setUint32(0, 0x06054b50, true);
    end.setUint16(8, entries.length, true);
    end.setUint16(10, entries.length, true);
    end.setUint32(12, directorySize, true);
    end.setUint32(16, offset, true);
    return new Blob([...local, ...directory, end.buffer], { type: 'application/zip' });
  }

  root.SequenceZip = { build, filename };
  if (typeof module !== 'undefined') module.exports = root.SequenceZip;
})(globalThis);
