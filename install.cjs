#!/usr/bin/env node
'use strict';
const { spawnSync } = require('node:child_process');
const { createHash } = require('node:crypto');
const fs = require('node:fs');
const os = require('node:os');
const { join } = require('node:path');
const win = process.platform === 'win32';
const home = join(os.homedir(), '.mira-paw');
const runtime = join(home, 'runtime', win ? 'Scripts/python.exe' : 'bin/python3');

// Official PyPI wheels, only fetched when there is no usable interpreter.
const wheels = {
  'win32-x64': ['f2/a8/e8761c8414a880d70223723946576069e042765475f73b4436d78b865dba', 'win_amd64', '88a2190810684830a1ba4bb1cf8fb06b0308988a1589559404259d295260891c'],
  'win32-arm64': ['49/e8/6f2ebab941ec559f97110bbbae1279cd0333d6bc352b55f6fa3fefb020d9', 'win_arm64', '7fde83a5b5ea027315223c33c30a1ab2f2186910b933d091a1b7652da879e230'],
  'darwin-x64': ['0f/fd/8070b5423a77d4058d14e48a970aa075762bbff4c812dda3bb3171543e44', 'macosx_10_12_x86_64', '6ec38ae29aa83a37c6e50331707eac8ecc90cf2b356d60ea6382a94de14973be'],
  'darwin-arm64': ['42/5f/3ccc9415ef62969ed01829572338ea7bdf4c5cf1ffb9edc1f8cb91b571f3', 'macosx_11_0_arm64', '777ecd117cf1d8d6bb07de8c9b7f6c5f3e802415b926cf059d3423699732eb8c']
};

function run(exe, args, options = {}) {
  const result = spawnSync(exe, args, { stdio: 'inherit', ...options });
  if (result.error) throw result.error;
  if (result.status !== 0) throw new Error(exe + ' failed. See output above.');
  return result.stdout;
}

function bootstrap() {
  const wheel = wheels[process.platform + '-' + process.arch];
  if (!wheel) throw new Error('Install 64-bit Python 3.12 first.');
  const [prefix, platform, hash] = wheel;
  const tmp = fs.mkdtempSync(join(os.tmpdir(), 'mira-'));
  try {
    console.log('Preparing private Python 3.12 for Mira (PyPI and GitHub)...');
    const url = 'https://files.pythonhosted.org/packages/' + prefix + '/uv-0.9.30-py3-none-' + platform + '.whl';
    const zip = join(tmp, 'uv.zip');
    const system = win ? join(process.env.SystemRoot, 'System32') : '/usr/bin';
    run(join(system, win ? 'curl.exe' : 'curl'), ['-q', '-fS', '--retry', '2', '-o', zip, url]);
    if (createHash('sha256').update(fs.readFileSync(zip)).digest('hex') !== hash)
      throw new Error('uv checksum mismatch. Download rejected.');
    run(join(system, win ? 'tar.exe' : 'tar'), ['-xf', zip, '-C', tmp]);
    const uv = join(tmp, 'uv-0.9.30.data', 'scripts', win ? 'uv.exe' : 'uv');
    if (!win) fs.chmodSync(uv, 0o700);
    const env = { ...process.env, UV_PYTHON_INSTALL_DIR: join(home, 'python') };
    run(uv, ['--no-config', '--native-tls', 'python', 'install', '3.12', '--no-bin', ...(win ? ['--no-registry'] : [])], { env });
    return run(uv, ['--no-config', 'python', 'find', '--managed-python', '--no-project', '--system', '3.12'],
      { env, encoding: 'utf8', stdio: ['ignore', 'pipe', 'inherit'] }).trim();
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
}

function python() {
  const versions = ['3.12', '3.13', '3.11', '3.14', '3.10'];
  const candidates = win
    ? [...versions.map(v => ['py', '-' + v]), ...versions.map(v => [join(os.homedir(), 'AppData/Local/Programs/Python/Python' + v.replace('.', ''), 'python.exe')])]
    : [...versions.map(v => ['python' + v]), ['python3']];
  const managed = join(home, 'python');
  if (fs.existsSync(managed)) {
    for (const entry of fs.readdirSync(managed, { withFileTypes: true })) {
      if (entry.isDirectory() && /^cpython-3\.12\.\d+-/.test(entry.name))
        candidates.unshift([join(managed, entry.name, win ? 'python.exe' : 'bin/python3')]);
    }
  }
  if (fs.existsSync(runtime)) candidates.unshift([runtime]);
  // Skip Windows Store aliases, which launch an interactive installer.
  if (win) for (const dir of process.env.PATH.split(';')) {
    if (dir && !/WindowsApps/i.test(dir)) candidates.push([join(dir, 'python.exe')]);
  }
  const probe = 'import sys,venv,ensurepip; sys.exit(0 if sys.maxsize > 2**32 and (3,10) <= sys.version_info[:2] < (3,15) else 1)';
  for (const [exe, ...args] of candidates) {
    if (spawnSync(exe, [...args, '-I', '-c', probe], { stdio: 'ignore' }).status === 0)
      return [exe, ...args];
  }
  return [bootstrap()];
}

function main(args) {
  if (args.length > 1 || (args.length && !['--help', '--no-open', '--preview'].includes(args[0])))
    throw new Error('Expected --help, --no-open or --preview.');
  if (args[0] === '--help') {
    console.log('Install and open Mira. --no-open installs only. --preview plays without installing.');
    return;
  }
  if (!win && process.platform !== 'darwin') throw new Error('Mira supports Windows and macOS.');
  for (const dir of [home, join(home, 'runtime'), join(home, 'python')]) {
    if (fs.lstatSync(dir, { throwIfNoEntry: false })?.isSymbolicLink())
      throw new Error('Unexpected linked runtime path.');
  }
  // Restrict the Windows Python manager to installed versions for this process.
  if (win) {
    // PySide6 also reads PATH during import, even when python.exe is absolute.
    process.env.PATH ||= join(process.env.SystemRoot, 'System32');
    process.env.PYTHON_MANAGER_AUTOMATIC_INSTALL = 'false';
    delete process.env.PYLAUNCHER_ALLOW_INSTALL;
    delete process.env.PYLAUNCHER_ALWAYS_INSTALL;
  }
  const [exe, ...flags] = python();
  const mode = args[0] === '--no-open' ? [] : [args[0] || '--open'];
  run(exe, [...flags, '-I', '-B', join(__dirname, 'setup_pet.py'), ...mode]);
}

try { main(process.argv.slice(2)); }
catch (error) { console.error('Mira:', error.message); process.exitCode = 1; }
