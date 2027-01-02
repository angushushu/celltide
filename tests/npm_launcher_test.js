/* The npm command (bin/celltide.js): finding Python, preparing it once, matching versions. */
const assert = require('assert');
const fs = require('fs');
const os = require('os');
const path = require('path');

const root = path.join(__dirname, '..');
const launcher = require(path.join(root, 'bin', 'celltide.js'));
const read = name => fs.readFileSync(path.join(root, name), 'utf8');

const version = /__version__ = "([^"]+)"/.exec(read('celltide/__init__.py'))[1];
assert.strictEqual(JSON.parse(read('package.json')).version, version, 'npm and Python versions differ');

assert.strictEqual(launcher.findPython({}, 'linux', command => command[0] === 'python3')[0], 'python3');
assert.strictEqual(launcher.findPython({}, 'linux', command => command[0] === 'python')[0], 'python');
assert.deepStrictEqual(launcher.findPython({}, 'win32', () => true), ['py', '-3']);
assert.deepStrictEqual(launcher.findPython({CELLTIDE_PYTHON: '/opt/py'}, 'linux', () => true), ['/opt/py']);
assert.strictEqual(launcher.findPython({CELLTIDE_PYTHON: '/opt/py'}, 'linux', command => command[0] === 'python3'), null,
  'a Python that was named and does not work is not replaced');
assert.strictEqual(launcher.findPython({}, 'linux', () => false), null);

assert.strictEqual(launcher.home({CELLTIDE_HOME: '/data/ct'}), path.resolve('/data/ct'));
assert.strictEqual(launcher.home({}), path.join(os.homedir(), '.celltide'));
assert.strictEqual(launcher.venvPython('v', 'win32'), path.join('v', 'Scripts', 'python.exe'));
assert.strictEqual(launcher.venvPython('v', 'linux'), path.join('v', 'bin', 'python'));

/* Preparing: once, again when the requirements change, and again after a failure. */
const folder = fs.mkdtempSync(path.join(os.tmpdir(), 'celltide-npm-'));
try {
  const calls = [];
  let fail = false;
  const run = command => {
    calls.push(command.slice(1).join(' '));
    if (command.includes('venv')) {
      const made = launcher.venvPython(command[command.length - 1]);
      fs.mkdirSync(path.dirname(made), {recursive: true});
      fs.writeFileSync(made, '');
      const site = path.join(command[command.length - 1], 'lib', 'python3.12', 'site-packages');
      fs.mkdirSync(site, {recursive: true});
    }
    return !(fail && command.includes('pip'));
  };
  const options = {folder, python: ['python3'], requirements: 'numpy\n', run, say: () => {}};
  fail = true;
  assert.throws(() => launcher.prepare(options), /依赖/);
  fail = false;
  const python = launcher.prepare(options);
  assert.ok(python.startsWith(folder), python);
  const pth = path.join(folder, 'venv', 'lib', 'python3.12', 'site-packages', 'celltide.pth');
  assert.strictEqual(fs.readFileSync(pth, 'utf8').trim(), root, 'celltide.pth should point to package root');
  const done = calls.length;
  assert.strictEqual(launcher.prepare(options), python);
  assert.strictEqual(calls.length, done, 'prepared twice');
  launcher.prepare({...options, requirements: 'numpy\nwebsockets\n'});
  assert.ok(calls.length > done && /pip install/.test(calls[calls.length - 1]));
  assert.throws(() => launcher.prepare({...options, folder: path.join(folder, 'other'), python: null}), /Python 3\.10/);
} finally {
  fs.rmSync(folder, {recursive: true, force: true});
}
console.log('NPM LAUNCHER TEST PASSED');
