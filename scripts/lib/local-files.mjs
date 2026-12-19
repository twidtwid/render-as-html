import fs from 'node:fs';
import path from 'node:path';

// Resolve the caller's directory once. Reject redirection via child directories,
// except for macOS's system /tmp and /var aliases.
export function checkDirectory(file) {
  let dir = path.dirname(path.resolve(file));
  if (process.platform === 'darwin') dir = dir.replace(/^\/(tmp|var)(?=\/|$)/, '/private/$1');
  if (fs.realpathSync.native(path.dirname(file)).normalize('NFC') !== dir.normalize('NFC')) throw Error('Expected regular input/output paths without directory links');
}

// Never follow a link at the file boundary,
// block on a pipe, or let Chrome open a caller-controlled output path.
export function readRegular(file, encoding) {
  checkDirectory(file);
  const { O_RDONLY, O_NOFOLLOW, O_NONBLOCK } = fs.constants;
  if (!fs.lstatSync(file).isFile()) throw Error('Expected a regular file');
  const fd = fs.openSync(file, O_RDONLY | O_NOFOLLOW | O_NONBLOCK);
  try {
    if (!fs.fstatSync(fd).isFile()) throw Error('Expected a regular file');
    return fs.readFileSync(fd, encoding);
  } finally {
    fs.closeSync(fd);
  }
}

export function outputStat(file, png = false) {
  checkDirectory(file);
  if (png && !/\.png$/i.test(file)) throw Error('Expected a .png output');
  const st = fs.lstatSync(file, { throwIfNoEntry: false });
  if (st && (!st.isFile() || st.nlink !== 1)) throw Error('Expected a regular output file with one link');
  return st;
}

export function install(file, bytes, prior) {
  checkDirectory(file);
  const dir = fs.mkdtempSync(path.join(path.dirname(file), '.render-'));
  const tmp = path.join(dir, 'candidate');
  try {
    fs.writeFileSync(tmp, bytes, { flag: 'wx', mode: prior ? prior.mode & 0o777 : 0o644 });
    if (prior) {
      const current = outputStat(file);
      if (!current || current.ino !== prior.ino || current.dev !== prior.dev || current.ctimeMs !== prior.ctimeMs)
        throw Error('Output changed during render');
      fs.renameSync(tmp, file);
    } else fs.linkSync(tmp, file);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
}

export function installScreenshot(tmp, file, prior) {
  const png = readRegular(tmp);
  if (png.toString('hex', 0, 8) !== '89504e470d0a1a0a') throw Error('Chrome produced no PNG output');
  install(file, png, prior);
}
