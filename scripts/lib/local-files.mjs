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

export function install(file, bytes, prior) {
  const target = checkDirectory(file);
  const dir = fs.mkdtempSync(path.join(path.dirname(target), '.render-'));
  const tmp = path.join(dir, 'candidate');
  const mode = prior ? prior.mode & 0o777 : 0o644;
  try {
    fs.writeFileSync(tmp, bytes, { flag: 'wx', mode });
    if (prior) {
      const current = outputStat(target);
      if (!current || current.ino !== prior.ino || current.dev !== prior.dev || current.ctimeMs !== prior.ctimeMs)
        throw Error('Output changed during render');
      fs.renameSync(tmp, target);
    } else {
      try {
        fs.linkSync(tmp, target);
      } catch (err) {
        if (err && (err.code === 'EPERM' || err.code === 'ENOTSUP' || err.code === 'EXDEV')) {
          fs.writeFileSync(target, bytes, { flag: 'wx', mode });
        } else {
          throw err;
        }
      }
    }
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
}

export function installScreenshot(tmp, file, prior) {
  const png = readRegular(tmp);
  if (png.toString('hex', 0, 8) !== '89504e470d0a1a0a') throw Error('Chrome produced no PNG output');
  install(file, png, prior);
}
