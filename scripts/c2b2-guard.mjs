import assert from 'node:assert/strict';
import { randomUUID, createHash } from 'node:crypto';
import { existsSync, lstatSync, mkdirSync, readFileSync, realpathSync, writeFileSync, openSync, readSync, closeSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { execFile, spawn } from 'node:child_process';
import { promisify } from 'node:util';

export const PROJECT_ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
export const RUNS_ROOT = path.join(PROJECT_ROOT, 'ops/evidence/0.8C2B2/runs');
export const FIXED_WORKER = path.join(PROJECT_ROOT, 'scripts/c2b2-worker.mjs');
const MARKER = '.jingjing-synthetic-run.json';
const identifier = /^[a-zA-Z0-9][a-zA-Z0-9_-]{0,95}$/;
const readJson = name => JSON.parse(readFileSync(name, 'utf8').replace(/^\uFEFF/, ''));
// All hashes are synchronous: reuse one bounded buffer across the entire preflight,
// rather than retaining package-sized buffers until a later garbage collection.
const HASH_BUFFER = Buffer.allocUnsafe(1024 * 1024);
export function digest(name, onRead) {
  const hash = createHash('sha256');
  const fd = openSync(name, 'r');
  try {
    for (;;) {
      const count = readSync(fd, HASH_BUFFER, 0, HASH_BUFFER.length, null);
      if (count === 0) break;
      hash.update(HASH_BUFFER.subarray(0, count));
      onRead?.({ bytesRead: count, bufferBytes: HASH_BUFFER.length });
    }
    return hash.digest('hex');
  } finally {
    closeSync(fd);
  }
}
const same = (a, b) => process.platform === 'win32' ? a.toLowerCase() === b.toLowerCase() : a === b;

// No target outside the repository, nor any link/junction below it, is accepted.
// This is a trusted test harness guard, not a sandbox against concurrent hostile edits.
function noLinks(target) {
  const absolute = path.resolve(target);
  const relative = path.relative(PROJECT_ROOT, absolute);
  assert(relative !== '..' && !relative.startsWith(`..${path.sep}`) && !path.isAbsolute(relative), 'path escapes workspace');
  let cursor = PROJECT_ROOT;
  assert(!lstatSync(cursor).isSymbolicLink(), 'workspace cannot be a symlink/junction');
  for (const part of relative.split(path.sep).filter(Boolean)) {
    cursor = path.join(cursor, part);
    const stat = lstatSync(cursor, { throwIfNoEntry: false });
    if (!stat) break;
    assert(!stat.isSymbolicLink(), 'symlink/junction is not permitted');
    assert(same(realpathSync(cursor), cursor), 'resolved path does not match isolated path');
  }
  return absolute;
}

export function createIsolatedRun({ runId = `b2-${randomUUID()}` } = {}) {
  assert(identifier.test(runId), 'invalid run ID');
  const root = noLinks(path.join(RUNS_ROOT, runId));
  mkdirSync(RUNS_ROOT, { recursive: true });
  // Existing runs are never reused or emptied by create; resume is explicit.
  mkdirSync(root);
  const marker = { schema: 1, phase: '0.8C2B2', runId, root,
    syntheticOnly: true, externalServices: false, createdAtUtc: new Date().toISOString(), nonce: randomUUID() };
  const markerPath = path.join(root, MARKER);
  writeFileSync(markerPath, JSON.stringify(marker, null, 2), { flag: 'wx' });
  return { root, runId, markerPath };
}

export function assertIsolatedRun(root) {
  assert(typeof root === 'string' && path.isAbsolute(root), 'absolute run root required');
  const absolute = noLinks(root);
  assert(same(path.dirname(absolute), RUNS_ROOT), 'run root must be a direct isolated runs child');
  assert(identifier.test(path.basename(absolute)), 'invalid run ID');
  assert(lstatSync(absolute).isDirectory(), 'run root must be a directory');
  const markerPath = noLinks(path.join(absolute, MARKER));
  const marker = readJson(markerPath);
  assert(marker.schema === 1 && marker.phase === '0.8C2B2' && marker.syntheticOnly === true && marker.externalServices === false,
    'run marker does not authorize synthetic-only work');
  assert(marker.runId === path.basename(absolute) && same(marker.root, absolute) && identifier.test(marker.nonce), 'run marker identity mismatch');
  return marker;
}

export function guardedPath(root, ...parts) {
  assertIsolatedRun(root);
  const candidate = path.resolve(root, ...parts);
  const relative = path.relative(root, candidate);
  assert(relative !== '..' && !relative.startsWith(`..${path.sep}`) && !path.isAbsolute(relative), 'path escapes synthetic run');
  return noLinks(candidate);
}

export function assertLoopbackUrl(value) {
  const url = new URL(value);
  assert(url.protocol === 'http:' && ['127.0.0.1', '[::1]'].includes(url.hostname), 'only literal loopback HTTP is allowed');
  assert(!url.username && !url.password && url.port, 'loopback endpoint must have explicit port and no credentials');
  return url;
}

export function workerLaunchSpec({ root, args }) {
  assertIsolatedRun(root);
  assert(Array.isArray(args) && args.length === 4 && args[0] === '--root' && same(args[1], root) &&
    args[2] === '--segment' && identifier.test(args[3]), 'worker accepts only fixed root and segment arguments');
  assert(path.basename(process.execPath).toLowerCase() === (process.platform === 'win32' ? 'node.exe' : 'node'), 'worker requires Node runtime');
  noLinks(FIXED_WORKER);
  const env = {};
  for (const key of ['SystemRoot', 'WINDIR', 'TEMP', 'TMP', 'PATH', 'Path']) {
    if (process.env[key] !== undefined) env[key] = process.env[key];
  }
  env.JINGJING_SYNTHETIC_ONLY = '1';
  env.JINGJING_NO_GUI = '1';
  return { executable: process.execPath, args: ['--max-old-space-size=256', FIXED_WORKER, ...args],
    options: { cwd: root, shell: false, windowsHide: true, detached: false,
      stdio: ['ignore', 'pipe', 'pipe', 'ipc'], env } };
}

export function spawnHeadlessWorker(options) {
  const spec = workerLaunchSpec(options);
  assert(existsSync(FIXED_WORKER), 'fixed worker missing');
  return spawn(spec.executable, spec.args, spec.options);
}

export async function auditEnvironment({ root, pids = [] }) {
  assertIsolatedRun(root);
  assert(pids.length <= 16 && pids.every(pid => Number.isSafeInteger(pid) && pid > 0), 'invalid monitored PIDs');
  if (process.platform !== 'win32') return { observedAtUtc: new Date().toISOString(), supported: false,
    verifiedWindowsIsolation: false, reason: 'Windows window observer unavailable on this platform' };
  const systemRoot = process.env.SystemRoot || 'C:\\Windows';
  const executable = path.join(systemRoot, 'System32/WindowsPowerShell/v1.0/powershell.exe');
  const script = path.join(PROJECT_ROOT, 'scripts/c2b1-observe.ps1');
  const result = await promisify(execFile)(executable,
    ['-NoLogo', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', script, '-PidList', pids.join(',') || '0'],
    { windowsHide: true, shell: false, timeout: 15000, maxBuffer: 256 * 1024,
      env: { SystemRoot: systemRoot, WINDIR: systemRoot, TEMP: process.env.TEMP || root, TMP: process.env.TMP || root } });
  const data = JSON.parse(result.stdout.replace(/^\uFEFF/, ''));
  return { ...data, supported: true, noTargetVisibleWindow: data.targetVisibleWindows.length === 0,
    noTargetForeground: !pids.includes(data.foregroundPid), verifiedWindowsIsolation: false,
    limitation: 'Read-only snapshots of the current desktop; not proof against transient windows between polls. No isolated GUI session was verified or created.' };
}

export function verifyRepairSource(name, expected) {
  const relative=path.relative(PROJECT_ROOT,name).replaceAll('\\','/');
  const revision=readJson(path.join(PROJECT_ROOT,'scripts/c2b2-repair-source.json')).files[relative];
  if(revision){assert.equal(expected,revision.before,'repair base mismatch'); assert.equal(digest(name),revision.after,'repair source mismatch');}
  else assert.equal(digest(name),expected,`source changed: ${relative}`);
}

export function verifyA7Preflight() {
  const win = path.join(PROJECT_ROOT, 'apps/windows');
  const android = path.join(PROJECT_ROOT, 'apps/android');
  const ae = path.join(android, 'evidence/0.8C2A7');
  const we = path.join(win, 'evidence/0.8C2A7');
  const delivery = readJson(path.join(we, 'delivery.json'));
  const performance = readJson(path.join(we, 'performance.json'));
  const build = readJson(path.join(ae, 'build.json'));
  const benchmark = readJson(path.join(ae, 'benchmark-build.json'));
  assert(delivery.version === '0.8.1-alpha.8' && delivery.phase === '0.8C2A7');
  for (const field of ['source_sha256', 'build_input_sha256']) {
    assert.deepEqual(build[field], benchmark[field], 'production inputs differ from measured APK');
    for (const [name, sha] of Object.entries(build[field])) assert.equal(digest(path.join(android, name)), sha, `Android input changed: ${name}`);
  }
  for (const [name, sha] of Object.entries(build.test_source_sha256)) assert.equal(digest(path.join(android, name)), sha, `Android test input changed: ${name}`);
  const packages = delivery.packages.map(item => {
    const actual = digest(path.join(PROJECT_ROOT, item.path));
    assert.equal(actual, item.sha256, `package changed: ${item.path}`);
    return { path: item.path, sha256: actual, bytes: lstatSync(path.join(PROJECT_ROOT, item.path)).size };
  });
  assert.equal(build.sha256, benchmark.sha256);
  assert.equal(digest(path.join(ae, 'installed-main.apk')), build.sha256);
  assert.equal(packages.find(item => item.path.endsWith('.apk')).sha256, build.sha256);
  const freeze = readJson(path.join(win, 'evidence/0.8.1-alpha.8/source-freeze.json'));
  let sourceFiles = 0;
  for (const file of freeze.files) {
    assert.equal(digest(path.join(win, 'dist/WhaleWorkbench-win32-x64/resources/app', file.path)), file.sha256, `Windows stage changed: ${file.path}`);
    const source = file.path.startsWith('vendor/foundation/') ? path.join(PROJECT_ROOT, file.path.slice('vendor/'.length)) : path.join(win, file.path);
    if (existsSync(source)) { verifyRepairSource(source, file.sha256); sourceFiles++; }
  }
  assert.equal(freeze.aggregateSha256, delivery.windows_runtime_aggregate);
  const cold = performance.android_cold_exclusive.cold_process_to_ledger_ready;
  assert(cold.n === 20 && cold.p95_ms <= 2000);
  for (const name of ['bill_open', 'bill_next', 'bill_previous']) assert(performance.android[name].n === 20 && performance.android[name].p95_ms <= 1000, `Android interaction gate: ${name}`);
  assert(performance.android_rich_strict.full_input_to_saved.n === 20 && performance.android_rich_strict.full_input_to_saved.max_ms <= 1000);
  assert(performance.android_life_scene.passed === true && performance.android_life_scene.duration_ms >= 60000 && performance.android_life_scene.frame_p95_ms <= 33.3);
  assert(performance.android_performance_passed === true && delivery.android_performance_passed === true);
  assert(delivery.android_production_identical_to_benchmark === true && delivery.android_checks === 159 && delivery.scale_cache_records === 51001);
  for (const name of ['scale_ui', 'scale_lifecycle', 'scale_mixed', 'billing_pagination']) {
    const suite = delivery.android_suites.find(item => item.suite === name);
    assert(suite, `required suite absent: ${name}`);
    const log = readFileSync(suite.log, 'utf8');
    assert(log.includes('INSTRUMENTATION_CODE: -1') && log.includes('PASS ') && !log.includes('FAIL after'), `suite log invalid: ${name}`);
  }
  assert(delivery.windows_installation_tested === false && delivery.windows_native_performance_tested === false);
  return { checkedAtUtc: new Date().toISOString(), passed: true, candidate: delivery.version,
    scope: 'Read-only A7 evidence/source/package revalidation; no application or emulator launched.',
    androidSourceFiles: Object.keys(build.source_sha256).length, androidChecks: delivery.android_checks,
    androidColdP95Ms: cold.p95_ms, androidColdRounds: cold.n, fullPayloadRecords: 51001,
    windowsSourceFiles: sourceFiles, windowsRuntimeFiles: freeze.files.length, windowsRuntimeSha256: freeze.aggregateSha256,
    packages, windowsNativePerformanceTested: false, windowsInstallationTested: false,
    overallReleaseGatePassed: false, historicalFailedAttemptsRetained: delivery.android_attempts.filter(item => !item.passed).length,
    limitation: 'Android evidence remains emulator-only; Windows native/installation, S23 and real external services remain pending.' };
}
