import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, mkdirSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseBillFile, parseBillAmount } from '../billing-parser.mjs';

const csv = (lines, options = {}) => parseBillFile({ bytes: Buffer.from(lines), filename: 'synthetic.csv', source: 'wechat', ...options });
const head = 'Date,Direction,Amount,Currency,TransactionId,Description';
const temp = mkdtempSync(join(tmpdir(), 'jingjing-bill-parser-'));
const built = spawnSync(process.env.JINGJING_PYTHON || (process.platform === 'win32' ? 'python' : 'python3'), [fileURLToPath(new URL('./billing-parser-fixtures.py', import.meta.url)), temp], { windowsHide: true, encoding: 'utf8' });
assert.equal(built.status, 0, built.stderr);
const file = name => parseBillFile({ bytes: readFileSync(join(temp, name)), filename: name, source: 'boc' });

test('amounts use exact integer minor units, never float rounding or locale guesses', () => {
  for (const [amount, currency, expected] of [['0.29', 'CNY', 29], ['1,234.56', 'USD', 123456], ['JPY 123', 'JPY', 123], ['100.000', 'CNY', 10000], ['90000000000', 'CNY', 9000000000000], ['(12.34)', 'CNY', 1234]]) {
    assert.equal(parseBillAmount(amount, currency).amount, expected);
  }
  for (const value of ['1.001', '1,23', '1e4', '=1+2', 'NaN', '90000000000.01', '0', '-0']) assert.equal(parseBillAmount(value, 'CNY').amount, null, value);
  assert.equal(parseBillAmount('1.01', 'JPY').amount, null);
});
test('100 golden source rows have explicit dates, exact amounts and independent transaction IDs', async () => {
  let checked = 0;
  for (const source of ['wechat', 'alipay', 'boc', 'cmb', 'jxrcb']) {
    const lines = [head];
    for (let i = 0; i < 20; i++) lines.push(`2026-12-${String(i + 1).padStart(2, '0')},${i % 2 ? 'in' : 'out'},${i + 1}.29,CNY,${source}-${i},synthetic-${i}`);
    const parsed = await csv(lines.join('\n'), { source });
    assert.equal(parsed.template_verified, false); assert.equal(parsed.rows.length, 20);
    for (let i = 0; i < 20; i++) {
      const row = parsed.rows[i]; assert.equal(row.amount_minor, (i + 1) * 100 + 29); assert.equal(row.occurred_on, `2026-12-${String(i + 1).padStart(2, '0')}`);
      assert.equal(row.transaction_id, `${source}-${i}`); assert.equal(row.kind_hint, i % 2 ? 'income' : 'expense'); assert.deepEqual(row.issues, []); checked++;
    }
  }
  assert.equal(checked, 100);
});
test('quoted commas, escaped quotes, CRLF and embedded newlines preserve source positions', async () => {
  const result = await csv(head + '\r\n2026-12-01,out,1.25,CNY,q-1,"coffee, \'ok\'"\r\n2026-12-02,out,2.50,CNY,q-2,"line1\nline2 ""quoted"""\r\n2026-12-03,in,3.00,CNY,q-3,end\r\n');
  assert.deepEqual(result.rows.map(r => r.line), [2, 3, 5]); assert.match(result.rows[1].description, /line1\nline2 "quoted"/); assert.match(result.rows[1].raw_text, /""quoted""/);
});
test('malformed quoting rejects the whole parse rather than dropping trailing transactions', async () => {
  await assert.rejects(csv(head + '\n2026-12-01,out,1.00,CNY,x,"unclosed'), { code: 'CSV_MALFORMED' });
  await assert.rejects(csv(head + '\n2026-12-01,out,1.00,CNY,x,"closed"garbage'), { code: 'CSV_MALFORMED' });
});
test('BOM/GB18030 Chinese headers and tab exports are recognized but never called bank-verified', async () => {
  const gbk = await file('gb18030.csv'); assert.equal(gbk.rows[0].description, '中文咖啡'); assert.equal(gbk.rows[0].amount_minor, 1234); assert(gbk.warnings.includes('TEXT_ENCODING_GB18030'));
  const tsv = await csv('\uFEFF交易时间\t收/支\t金额(元)\t币种\t交易单号\t商品\n2026/12/02 12:00:00\t支出\t12.34\t人民币\ttab-1\t午饭', { filename: 'synthetic.tsv' });
  assert.equal(tsv.rows[0].occurred_on, '2026-12-02'); assert.equal(tsv.rows[0].direction, 'out'); assert.equal(tsv.template_verified, false);
});
test('selected account currency only fills absence; explicit unsupported or conflicting currency stays reviewable', async () => {
  const missing = await csv(head + '\n2026-12-02,out,1.00,,x,missing', { default_currency: 'CNY' });
  assert.equal(missing.rows[0].currency, 'CNY'); assert(missing.warnings.includes('CURRENCY_FROM_SELECTED_ACCOUNT'));
  const unknown = await csv(head + '\n2026-12-02,out,1.00,GBP,x,unknown', { default_currency: 'CNY' });
  assert.equal(unknown.rows[0].currency, null); assert.equal(unknown.rows[0].amount_minor, null); assert(unknown.rows[0].issues.includes('UNSUPPORTED_CURRENCY'));
  const conflict = await csv(head + '\n2026-12-02,out,USD 1.00,CNY,x,conflict'); assert(conflict.rows[0].issues.includes('CURRENCY_CONFLICT'));
});
test('bank debit/credit columns preserve direction and reject ambiguous dual amounts', async () => {
  const result = await csv('交易日期,支出金额,收入金额,币种,交易流水号,摘要\n20261201,1.25,0,CNY,a,买书\n20261202,0,5.00,CNY,b,收入\n20261203,1.00,2.00,CNY,c,有歧义', { source: 'cmb' });
  assert.deepEqual(result.rows.slice(0, 2).map(r => [r.direction, r.amount_minor]), [['out', 125], ['in', 500]]); assert(result.rows[2].issues.includes('AMBIGUOUS_DEBIT_CREDIT'));
});
test('refund, internal-transfer and bank-funded channel evidence is not ordinary consumption', async () => {
  const result = await csv('交易时间,收支,金额,币种,交易单号,交易类型,支付方式,商品,原交易号\n2026-12-01,收入,12.00,CNY,r1,退款,零钱,商品退款,origin-1\n2026-12-02,支出,12.00,CNY,t1,转账,零钱,朋友转账,\n2026-12-03,支出,12.00,CNY,b1,消费,招商银行储蓄卡,午饭,');
  assert.equal(result.rows[0].kind_hint, 'refund'); assert.equal(result.rows[0].reference_id, 'origin-1'); assert.equal(result.rows[1].kind_hint, 'transfer'); assert(result.rows[2].issues.includes('BANK_FUNDED_CHANNEL'));
  const bank = await csv(head + '\n2026-12-03,out,12.00,CNY,b1,微信支付', { source: 'boc' }); assert.equal(bank.rows[0].payment_channel, 'wechat');
});
test('non-settled and refunded-status rows remain visible with review issues', async () => {
  const result = await csv(head + ',Status\n2026-12-01,out,1.00,CNY,a,coffee,交易失败\n2026-12-02,out,2.00,CNY,b,coffee,已退款');
  assert(result.rows[0].issues.includes('TRANSACTION_NOT_SETTLED')); assert.equal(result.rows[1].kind_hint, 'expense'); assert(result.rows[1].issues.includes('REFUND_STATUS_REQUIRES_REVIEW'));
});
test('unknown headers, unexpected column counts and bad dates/precision never silently produce valid rows', async () => {
  const unknown = await csv('opaque text\ntransaction 123'); assert.equal(unknown.rows.length, 2); assert(unknown.rows.every(r => r.issues.includes('HEADER_NOT_RECOGNIZED')));
  const invalid = await csv(head + '\n2026-02-30,out,1.001,CNY,x,invalid,extra'); assert.equal(invalid.rows[0].occurred_on, null); assert.equal(invalid.rows[0].amount_minor, null); assert(invalid.rows[0].issues.includes('COLUMN_COUNT_MISMATCH'));
  const year = await csv(head + '\n0000-01-01,out,1.00,CNY,x,invalid'); assert.equal(year.rows[0].occurred_on, null);
});
test('stable original row IDs, raw source and parser/template metadata survive repeated parsing', async () => {
  const input = head + '\n2026-12-01,out,0.29,CNY,opaque-123,source'; assert.deepEqual(await csv(input), await csv(input));
  const parsed = await csv(input); assert.equal(parsed.rows[0].row_id, 'r000001'); assert.equal(parsed.rows[0].raw_text, input.split('\n')[1]);
});
test('XLSX extracts actual cells and flags formulas without calculating them', async () => {
  const parsed = await file('synthetic.xlsx'); assert.equal(parsed.rows.length, 3); assert.equal(parsed.rows[0].amount_minor, 1234); assert.equal(parsed.rows[1].currency, 'USD'); assert.equal(parsed.rows[2].amount_minor, null); assert(parsed.rows[2].issues.includes('FORMULA_CELL_REQUIRES_REVIEW')); assert.match(parsed.rows[0].raw_text, /Synthetic/);
});
test('text PDF retains actual page/line provenance and exact table values', async () => {
  const parsed = await file('synthetic.pdf'); assert.equal(parsed.rows.length, 2); assert.equal(parsed.rows[0].page, 1); assert.equal(parsed.rows[0].amount_minor, 12345); assert.equal(parsed.rows[1].currency, 'USD'); assert(parsed.warnings.includes('PDF_LAYOUT_REQUIRES_REVIEW'));
});
test('legacy XLS reads actual cells, identifies cached values and reviews numeric identifiers', async () => {
  const parsed = await file('synthetic.xls'); assert.equal(parsed.rows.length, 2); assert.equal(parsed.rows[0].amount_minor, 1234); assert.equal(parsed.rows[0].transaction_id, 'xls-001');
  assert(parsed.warnings.includes('XLS_CACHED_VALUES_UNVERIFIED')); assert(parsed.rows[1].issues.includes('NUMERIC_IDENTIFIER_REQUIRES_REVIEW'));
  assert.equal(parsed.rows[1].transaction_id, null);
});
test('numeric precision collisions and formula identifiers never become strong keys; exact text IDs retain leading zeros', async () => {
  const parsed = await file('identifiers.xlsx'); assert.equal(parsed.rows.length, 5);
  for (const row of parsed.rows.slice(0, 2)) { assert.equal(row.transaction_id, null); assert.equal(row.reference_id, null); assert(row.issues.includes('NUMERIC_IDENTIFIER_REQUIRES_REVIEW')); assert.match(JSON.parse(row.raw_text).cells[4], /^\d+(?:\.\d+)?(?:e[+-]?\d+)?$/i); }
  assert.equal(JSON.parse(parsed.rows[0].raw_text).cells[4],JSON.parse(parsed.rows[1].raw_text).cells[4], 'fixture must actually demonstrate numeric precision collision');
  assert.notEqual(parsed.rows[0].row_id, parsed.rows[1].row_id);
  for (const [i, value] of ['000123456789012345678901','000123456789012345678902'].entries()) { assert.equal(parsed.rows[i+2].transaction_id,value); assert.equal(parsed.rows[i+2].reference_id,value); }
  assert.equal(parsed.rows[4].transaction_id,null); assert.equal(parsed.rows[4].reference_id,null); assert(parsed.rows[4].issues.includes('FORMULA_CELL_REQUIRES_REVIEW'));
});
test('nonzero exported service fees and refund totals require review rather than disappearing', async () => {
  const parsed = await csv('交易创建时间,收支,金额,币种,交易单号,商品,服务费（元）,成功退款（元）\n2026-12-02,支出,12.00,CNY,a,coffee,0.20,2.00\n2026-12-02,支出,12.00,CNY,b,coffee,0.00,0.00');
  assert(parsed.rows[0].issues.includes('EXTRA_FEE_REQUIRES_REVIEW')); assert(parsed.rows[0].issues.includes('REFUND_AMOUNT_REQUIRES_REVIEW')); assert.deepEqual(parsed.rows[1].issues, []);
});
test('scanned, mixed and encrypted PDFs are explicit failures with no partial ledger materialization', async () => {
  for (const name of ['scanned.pdf', 'mixed.pdf']) await assert.rejects(file(name), { code: 'OCR_REQUIRED' });
  await assert.rejects(file('encrypted.pdf'), { code: 'ENCRYPTED_STATEMENT' });
});
test('untrusted format/magic, size and source fail before extraction', async () => {
  await assert.rejects(csv('MZ\0', { filename: 'run.exe' }), { code: 'UNSUPPORTED_STATEMENT_FORMAT' });
  await assert.rejects(csv('a\0b'), { code: 'INVALID_TEXT_FILE' });
  await assert.rejects(csv(head, { source: 'guessed-bank' }), { code: 'UNSUPPORTED_BILL_SOURCE' });
  await assert.rejects(csv(''), { code: 'INVALID_STATEMENT_SIZE' });
  await assert.rejects(csv('x'.repeat(20 * 1024 * 1024 + 1)), { code: 'INVALID_STATEMENT_SIZE' });
  await assert.rejects(csv(head + '\n2026-12-01,out,1,CNY,x,' + 'x'.repeat(20001)), { code: 'ROW_TOO_LARGE' });
});
test('50,000 structured rows are exact, progress-visible and finish within 60 seconds', async () => {
  const lines = [head]; for (let i = 0; i < 50000; i++) lines.push(`2026-12-02,out,1.01,CNY,performance-${i},synthetic-${i}`);
  const started = performance.now(), progress = [];
  const result = await csv(lines.join('\n'), { onProgress: event => progress.push(event) });
  const elapsed = performance.now() - started; assert.equal(result.rows.length, 50000); assert(result.rows.every(r => r.amount_minor === 101 && r.issues.length === 0)); assert.equal(new Set(result.rows.map(r => r.transaction_id)).size, 50000); assert(elapsed <= 60000); assert(progress.length > 3);
  const directory = fileURLToPath(new URL('../evidence/' + JSON.parse(readFileSync(new URL('../package.json', import.meta.url), 'utf8')).version + '/', import.meta.url)); mkdirSync(directory, { recursive: true });
  writeFileSync(join(directory, 'parser-performance.json'), JSON.stringify({ passed: true, verified_at: new Date().toISOString(), rows: 50000, duration_ms: elapsed, format: 'UTF-8 CSV', parser_version: result.parser_version, exact_total_minor: result.rows.reduce((n, r) => n + r.amount_minor, 0), scope: 'Structured parsing only; excludes upload, OCR, ledger matching/confirmation and native UI', node: process.version, platform: process.platform }, null, 2));
});
test('row limit and cooperative cancellation reject rather than returning a partial success', async () => {
  const lines = [head]; for (let i = 0; i < 50001; i++) lines.push(`2026-12-02,out,1.01,CNY,limit-${i},synthetic`);
  await assert.rejects(csv(lines.join('\n')), { code: 'ROW_LIMIT_EXCEEDED' });
  const controller = new AbortController();
  await assert.rejects(csv(lines.slice(0, 50001).join('\n'), { signal: controller.signal, onProgress: e => { if (e.completed > 1000) controller.abort(); } }), { code: 'PARSING_CANCELLED' });
  const aborted = new AbortController(); aborted.abort(); await assert.rejects(csv(head, { signal: aborted.signal }), { code: 'PARSING_CANCELLED' });
});
