import { writeFileSync } from 'node:fs';
import path from 'node:path';
import { createIsolatedRun, guardedPath, verifyA7Preflight, auditEnvironment, PROJECT_ROOT } from './c2b1-guard.mjs';

const run = createIsolatedRun();
const preflight = verifyA7Preflight();
const environment = await auditEnvironment({ root: run.root, pids: [process.pid] });
const report = { phase: '0.8C2B1', checkedAtUtc: new Date().toISOString(), root: run.root,
  passed: preflight.passed && environment.noTargetVisibleWindow === true && environment.noTargetForeground === true,
  preflight, environment, nativeUiLaunched: false, emulatorLaunched: false };
writeFileSync(guardedPath(run.root, 'guard-report.json'), JSON.stringify(report, null, 2));
writeFileSync(path.join(PROJECT_ROOT, 'ops/evidence/0.8C2B1/guard.json'), JSON.stringify(report, null, 2));
console.log(JSON.stringify(report, null, 2));
if (!report.passed) process.exitCode = 1;
