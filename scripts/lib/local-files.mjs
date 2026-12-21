import fs from 'node:fs';
import path from 'node:path';

// Canonicalize the parent directory once (supporting symlinked parent dirs such
// as ~/Dropbox, ~/Google Drive, symlinked ~/Reports, or APFS case variants)
// while keeping file-level O_NOFOLLOW / lstat checks on the final component.
export function checkDirectory(file) {
  const resolved = path.resolve(file);
  const realDir = fs.realpathSync.native(path.dirname(resolved));
  return path.join(realDir, path.basename(resolved));
}

// Never follow a link at the file boundary,
// block on a pipe, or let Chrome open a caller-controlled output path.
export function readRegular(file, encoding) {
  const target = checkDirectory(file);
  const { O_RDONLY, O_NOFOLLOW, O_NONBLOCK } = fs.constants;
  if (!fs.lstatSync(target).isFile()) throw Error('Expected a regular file');
  const fd = fs.openSync(target, O_RDONLY | O_NOFOLLOW | O_NONBLOCK);
  try {
    if (!fs.fstatSync(fd).isFile()) throw Error('Expected a regular file');
    return fs.readFileSync(fd, encoding);
  } finally {
    fs.closeSync(fd);
  }
}

export function outputStat(file, png = false) {
  const target = checkDirectory(file);
  if (png && !/\.png$/i.test(target)) throw Error('Expected a .png output');
  const st = fs.lstatSync(target, { throwIfNoEntry: false });
  if (st && (!st.isFile() || st.nlink !== 1)) throw Error('Expected a regular output file with one link');
  return st;
}

export function verifyUnchanged(file, prior) {
  const current = outputStat(file);
  if (!prior || !current || current.ino !== prior.ino || current.dev !== prior.dev ||
      current.ctimeMs !== prior.ctimeMs || current.size !== prior.size)
    throw Error('Output changed during render');
}

export function install(file, bytes, prior) {
  const target = checkDirectory(file);
  const dir = fs.mkdtempSync(path.join(path.dirname(target), '.render-'));
  const tmp = path.join(dir, 'candidate');
  const mode = prior ? prior.mode & 0o777 : 0o644;
  try {
    fs.writeFileSync(tmp, bytes, { flag: 'wx', mode });
    if (prior) {
      verifyUnchanged(target, prior);
      fs.renameSync(tmp, target);
    } else {
      // Exclusive publication. Fail closed on filesystems without hard links.
      fs.linkSync(tmp, target);
    }
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
}

const CRC32_TABLE = (() => {
  const table = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1);
    table[n] = c >>> 0;
  }
  return table;
})();

function crc32(buf, start, end) {
  let c = 0xffffffff;
  for (let i = start; i < end; i++) c = CRC32_TABLE[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

// Check chunk boundaries and every chunk's IEEE CRC32 before replacing a good
// screenshot. A signature alone also matches a truncated or corrupt write.
export function completePng(png) {
  if (png.toString('hex', 0, 8) !== '89504e470d0a1a0a') return false;
  let data = false;
  for (let pos = 8; pos + 12 <= png.length;) {
    const length = png.readUInt32BE(pos);
    const end = pos + 12 + length;
    if (end > png.length) return false;
    if (crc32(png, pos + 4, pos + 8 + length) !== png.readUInt32BE(pos + 8 + length)) return false;
    const type = png.toString('latin1', pos + 4, pos + 8);
    if (pos === 8) {
      if (type !== 'IHDR' || length !== 13 || !png.readUInt32BE(pos + 8) || !png.readUInt32BE(pos + 12))
        return false;
    } else if (type === 'IHDR') return false;
    if (type === 'IDAT' && length) data = true;
    if (type === 'IEND') return data && length === 0 && end === png.length;
    pos = end;
  }
  return false;
}

export function installScreenshot(tmp, file, prior) {
  const png = readRegular(tmp);
  if (!completePng(png)) throw Error('Chrome produced no complete PNG output');
  install(file, png, prior);
}
