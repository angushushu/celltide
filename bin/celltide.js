#!/usr/bin/env node
/* `celltide` installed through npm.
 *
 * The game is written in Python. The first run makes a private Python
 * environment in ~/.celltide and installs what the game needs; after that this
 * only hands the command to Python.
 *
 *   CELLTIDE_PYTHON  the Python 3.10+ to build that environment with
 *   CELLTIDE_HOME    where to keep it, instead of ~/.celltide
 */
'use strict';

const {spawn, spawnSync} = require('child_process');
const crypto = require('crypto');
const fs = require('fs');
const os = require('os');
const path = require('path');

const ROOT = path.join(__dirname, '..');
const USABLE = 'import sys, venv, ensurepip; sys.exit(sys.version_info < (3, 10))';

function works(command) {
  return spawnSync(command[0], [...command.slice(1), '-c', USABLE], {stdio: 'ignore'}).status === 0;
}

/* The command that starts a suitable Python, or null. */
function findPython(env = process.env, platform = process.platform, usable = works) {
  const candidates = env.CELLTIDE_PYTHON ? [[env.CELLTIDE_PYTHON]]
    : platform === 'win32' ? [['py', '-3'], ['python'], ['python3']]
      : [['python3'], ['python']];
  return candidates.find(command => usable(command)) || null;
}

function home(env = process.env) {
  return env.CELLTIDE_HOME ? path.resolve(env.CELLTIDE_HOME) : path.join(os.homedir(), '.celltide');
}

function venvPython(venv, platform = process.platform) {
  return platform === 'win32' ? path.join(venv, 'Scripts', 'python.exe') : path.join(venv, 'bin', 'python');
}

/* pip's own output goes to stderr, so it never mixes into what a command prints. */
function runSetup(command) {
  return spawnSync(command[0], command.slice(1), {stdio: ['ignore', 2, 2]}).status === 0;
}

/* Register the npm package root in the venv via a .pth file so child processes
 * (`python -m celltide server` from `celltide game` / `celltide service`) can import celltide. */
function linkPackage(venv, packageRoot) {
  const candidates = [path.join(venv, 'Lib', 'site-packages')];
  const libDir = path.join(venv, 'lib');
  if (fs.existsSync(libDir)) {
    for (const entry of fs.readdirSync(libDir)) {
      if (entry.startsWith('python')) candidates.push(path.join(libDir, entry, 'site-packages'));
    }
  }
  for (const site of candidates) {
    if (fs.existsSync(site)) {
      fs.writeFileSync(path.join(site, 'celltide.pth'), `${packageRoot}\n`, 'utf8');
      return true;
    }
  }
  return false;
}

/* The environment's Python, making or updating the environment first if needed. */
function prepare({folder, python, requirements, run = runSetup, say, packageRoot = ROOT}) {
  const venv = path.join(folder, 'venv');
  const interpreter = venvPython(venv);
  const stamp = path.join(venv, 'celltide-requirements');
  const wanted = crypto.createHash('sha256').update(requirements).digest('hex');
  if (fs.existsSync(interpreter) && fs.existsSync(stamp) && fs.readFileSync(stamp, 'utf8') === wanted) {
    linkPackage(venv, packageRoot);
    return interpreter;
  }
  if (!fs.existsSync(interpreter)) {
    const base = python || null;
    if (!base) {
      throw new Error('需要 Python 3.10 或更高版本（含 venv）。安装后再运行一次；'
        + 'Debian / Ubuntu 上是 sudo apt install python3 python3-venv。');
    }
    say('第一次运行：正在准备 Python 环境……');
    if (!run([...base, '-m', 'venv', '--clear', venv])) throw new Error(`无法在 ${venv} 创建 Python 环境`);
  }
  say('正在安装依赖（numpy、websockets），可能要几分钟……');
  const list = path.join(venv, 'requirements.txt');
  fs.writeFileSync(list, requirements);
  if (!run([interpreter, '-m', 'pip', 'install', '--disable-pip-version-check', '-r', list])) {
    throw new Error('依赖安装失败。检查网络，或设置 PIP_INDEX_URL 换一个 pip 源后再试。');
  }
  linkPackage(venv, packageRoot);
  fs.writeFileSync(stamp, wanted);
  return interpreter;
}

function play(interpreter, args) {
  const child = spawn(interpreter, [path.join(__dirname, 'run.py'), ...args], {stdio: 'inherit'});
  // Ctrl+C reaches the game as well; wait for it to shut down instead of leaving first.
  process.on('SIGINT', () => {});
  for (const signal of ['SIGTERM', 'SIGHUP']) process.on(signal, () => child.kill(signal));
  child.on('error', error => {
    console.error(`[celltide] 无法启动 Python：${error.message}`);
    process.exit(1);
  });
  child.on('exit', (code, signal) => process.exit(signal ? 1 : code));
}

function main(args) {
  if (args[0] === '-V' || args[0] === '--version') {
    process.stdout.write(`${require(path.join(ROOT, 'package.json')).version}\n`);
    return;
  }
  const folder = home();
  let interpreter;
  try {
    const ready = fs.existsSync(venvPython(path.join(folder, 'venv')));
    interpreter = prepare({
      folder,
      python: ready ? null : findPython(),
      requirements: fs.readFileSync(path.join(ROOT, 'requirements.txt'), 'utf8'),
      say: text => process.stderr.write(`[celltide] ${text}\n`),
    });
  } catch (error) {
    console.error(`[celltide] ${error.message}`);
    process.exitCode = 1;
    return;
  }
  play(interpreter, args);
}

module.exports = {findPython, home, linkPackage, prepare, venvPython};
if (require.main === module) main(process.argv.slice(2));
