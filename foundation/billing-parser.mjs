/** Untrusted statement files -> reviewable rows. Never creates ledger entries. */
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { extname } from 'node:path';
import { createHash } from 'node:crypto';
import { setImmediate as yieldNow } from 'node:timers/promises';

export const BILL_PARSER_VERSION = '0.5.0-parser.2';
const MAX_BYTES = 20 * 1024 * 1024, MAX_ROWS = 50000, MAX_RAW = 20000;
const CURRENCIES = new Set(['CNY', 'USD', 'EUR', 'HKD', 'JPY']);
const SOURCES = new Set(['wechat', 'alipay', 'boc', 'cmb', 'jxrcb']);
export class BillParseError extends Error {
  constructor(code) { super(code); this.code = code; }
}
const fail = code => { throw new BillParseError(code); };
const checkAbort = signal => { if (signal?.aborted) fail('PARSING_CANCELLED'); };
const text = value => String(value ?? '').trim();
const headerKey = value => text(value).replace(/^\uFEFF/, '').replace(/[\s\u3000()（）\[\]【】/／:_：-]/g, '').toLowerCase();
const alias = {
  date: ['交易时间', '交易日期', '交易日', '交易创建时间', '付款时间', '记账日期', '入账日期', '入账时间', '时间', '日期', 'date', 'transactiondate', 'datetime'],
  amount: ['金额', '金额元', '交易金额', '支付金额', '发生金额', 'amount'],
  debit: ['支出金额', '支出', '借方发生额', '借方金额', '转出金额', '付款金额', 'debit', 'withdrawal'],
  credit: ['收入金额', '收入', '贷方发生额', '贷方金额', '转入金额', '收款金额', 'credit', 'deposit'],
  direction: ['收支', '收支类型', '资金流向', '资金方向', '借贷标志', '借贷方向', 'direction'],
  currency: ['币种', '货币', '货币种类', 'currency'],
  transaction: ['交易单号', '交易号', '交易流水号', '流水号', '订单号', '银行流水号', 'transactionid', 'transaction_id'],
  reference: ['原交易号', '原交易单号', '原订单号', '关联交易号', 'referenceid', 'reference_id'],
  counterparty: ['交易对方', '对方名称', '对方户名', '收付款方', 'counterparty'],
  description: ['商品', '商品说明', '商品名称', '交易说明', '摘要', '备注', 'description'],
  kind: ['交易类型', '业务类型', '交易分类', 'kind', 'type'],
  status: ['当前状态', '交易状态', '状态', 'status'],
  method: ['支付方式', '收付款方式', '付款方式', '资金渠道', '支付渠道', 'paymentmethod'],
  extra_fee: ['服务费元', '手续费元', '服务费', '手续费'],
  refunded_amount: ['成功退款元', '成功退款', '已退款金额', '退款金额'],
};
for (const key of Object.keys(alias)) alias[key] = new Set(alias[key].map(headerKey));

export function parseBillAmount(input, currency) {
  if (!CURRENCIES.has(currency)) return { amount: null, negative: false, issue: 'CURRENCY_MISSING' };
  let value = text(input).replace(/[\u00a0\u3000]/g, ' ');
  const bracket = /^\(.*\)$/.test(value); if (bracket) value = value.slice(1, -1).trim();
  value = value.replace(/^(?:CNY|RMB|USD|EUR|HKD|JPY|US\$|HK\$|人民币|日元|[¥￥$€])\s*/i, '')
    .replace(/\s*(?:CNY|RMB|USD|EUR|HKD|JPY|人民币|日元|元)$/i, '').trim();
  if (!/^[+-]?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?$/.test(value)) return { amount: null, negative: false, issue: 'INVALID_AMOUNT' };
  const negative = value.startsWith('-') || bracket;
  value = value.replace(/^[+-]/, '').replaceAll(',', '');
  const [whole, fraction = ''] = value.split('.'), scale = currency === 'JPY' ? 0 : 2;
  if (fraction.length > scale && /[1-9]/.test(fraction.slice(scale))) return { amount: null, negative, issue: 'AMOUNT_PRECISION' };
  const minor = BigInt(whole) * 10n ** BigInt(scale) + BigInt(fraction.slice(0, scale).padEnd(scale, '0') || '0');
  if (minor <= 0n || minor > 9000000000000n) return { amount: null, negative, issue: minor === 0n ? 'ZERO_AMOUNT' : 'AMOUNT_RANGE' };
  return { amount: Number(minor), negative, issue: null };
}

function calendar(input) {
  const value = text(input);
  const match = /^(\d{4})[-/.年](\d{1,2})[-/.月](\d{1,2})(?:日|\b)/.exec(value) ?? /^(\d{4})(\d{2})(\d{2})(?:\D|$)/.exec(value);
  if (!match) return null;
  const result = `${match[1]}-${match[2].padStart(2, '0')}-${match[3].padStart(2, '0')}`;
  const time = Date.parse(result + 'T00:00:00Z');
  return result >= '0001-01-01' && Number.isFinite(time) && new Date(time).toISOString().slice(0, 10) === result ? result : null;
}
function currencyCode(input) {
  const value = text(input).toUpperCase();
  return ({ RMB: 'CNY', '人民币': 'CNY', '人民币元': 'CNY', '美元': 'USD', '美金': 'USD', '欧元': 'EUR', '港币': 'HKD', '港元': 'HKD', '日元': 'JPY' })[value] ?? (CURRENCIES.has(value) ? value : null);
}
function currencyFromAmount(input) {
  const v = text(input), explicit = /(?:^|\s)(CNY|RMB|USD|EUR|HKD|JPY)(?:\s|$|[+-]?\d)/i.exec(v) ?? /(CNY|RMB|USD|EUR|HKD|JPY)$/i.exec(v);
  if (explicit) return currencyCode(explicit[1]);
  if (/人民币|￥/.test(v)) return 'CNY';
  if (/日元/.test(v)) return 'JPY';
  if (/HK\$/.test(v)) return 'HKD';
  if (/US\$/.test(v)) return 'USD';
  if (/€/.test(v)) return 'EUR';
  return null;
}
function direction(input) {
  const value = text(input).toLowerCase();
  if (['支出', '付款', '借', '借方', 'out', 'debit', 'd', '转出'].includes(value)) return 'out';
  if (['收入', '收款', '贷', '贷方', 'in', 'credit', 'c', '转入'].includes(value)) return 'in';
  return 'unknown';
}
function header(cells) {
  const keys = cells.map(headerKey), map = {}, duplicate = [];
  for (const [name, names] of Object.entries(alias)) {
    const indexes = keys.flatMap((key, index) => names.has(key) ? [index] : []);
    if (indexes.length) map[name] = indexes[0];
    if (indexes.length > 1 && !['description', 'date', 'transaction'].includes(name)) duplicate.push('AMBIGUOUS_COLUMN_' + name.toUpperCase());
    // Multiple transaction-number columns are not interchangeable namespaces.
    if (name === 'transaction' && indexes.length > 1) duplicate.push('AMBIGUOUS_TRANSACTION_ID');
  }
  return { map, duplicate, recognized: map.date !== undefined && (map.amount !== undefined || map.debit !== undefined || map.credit !== undefined), keys };
}

async function delimited(value, delimiter, signal) {
  const records = []; let cells = [], cell = '', quoted = false, closed = false, start = 0, line = 1, startLine = 1;
  function finish(end) {
    cells.push(cell); const raw = value.slice(start, end);
    if (cells.some(s => s.trim())) records.push({ line: startLine, cells, raw_text: raw });
    if (records.length > MAX_ROWS + 1024) fail('ROW_LIMIT_EXCEEDED');
    cells = []; cell = ''; closed = false; start = end + 1; startLine = line + 1;
  }
  for (let i = 0; i < value.length; i++) {
    if (!(i % 65536)) { checkAbort(signal); await yieldNow(); }
    const c = value[i];
    if (quoted) {
      if (c === '"') { if (value[i + 1] === '"') { cell += '"'; i++; } else { quoted = false; closed = true; } }
      else { cell += c; if (c === '\n') line++; }
    } else if (c === delimiter) { cells.push(cell); cell = ''; closed = false; }
    else if (c === '\n' || c === '\r') {
      finish(i); if (c === '\r' && value[i + 1] === '\n') { i++; start++; } line++; startLine = line;
    } else if (c === '"') {
      if (cell.length || closed) fail('CSV_MALFORMED'); quoted = true;
    } else {
      if (closed && !/[ \t]/.test(c)) fail('CSV_MALFORMED');
      if (!closed) cell += c;
    }
    if (cells.length > 256 || cell.length > MAX_RAW) fail('ROW_TOO_LARGE');
  }
  if (quoted) fail('CSV_MALFORMED'); if (cell.length || cells.length || closed) finish(value.length);
  return records;
}
function decode(bytes) {
  let label = 'utf-8';
  if (bytes[0] === 255 && bytes[1] === 254) label = 'utf-16le';
  else if (bytes[0] === 254 && bytes[1] === 255) label = 'utf-16be';
  let value;
  try { value = new TextDecoder(label, { fatal: true }).decode(bytes); }
  catch { label = 'gb18030'; try { value = new TextDecoder(label, { fatal: true }).decode(bytes); } catch { fail('UNSUPPORTED_TEXT_ENCODING'); } }
  if (value.includes('\0')) fail('INVALID_TEXT_FILE'); return { value, encoding: label };
}

function extractBinary(bytes, format, signal, onProgress) {
  return new Promise((resolve, reject) => {
    checkAbort(signal);
    const python = process.env.JINGJING_PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
    const child = spawn(python, [fileURLToPath(new URL('./billing-parser-helper.py', import.meta.url)), format], {
      windowsHide: true, stdio: ['pipe', 'pipe', 'pipe'], env: { ...process.env, PYTHONUTF8: '1', PYTHONIOENCODING: 'utf-8' },
    });
    const parts = []; let size = 0, settled = false;
    const finish = (error, result) => { if (settled) return; settled = true; clearTimeout(timer); signal?.removeEventListener('abort', abort); if (error) { child.kill(); reject(error); } else resolve(result); };
    const abort = () => finish(new BillParseError('PARSING_CANCELLED'));
    const timer = setTimeout(() => finish(new BillParseError('PARSER_TIMEOUT')), 60000);
    signal?.addEventListener('abort', abort, { once: true });
    child.on('error', () => finish(new BillParseError('PARSER_RUNTIME_UNAVAILABLE')));
    child.stdin.on('error', () => {}); child.stderr.on('data', () => {}); // Never log document text from an extractor.
    child.stdout.on('data', part => { size += part.length; if (size > 128 * 1024 * 1024) finish(new BillParseError('EXTRACTED_CONTENT_TOO_LARGE')); else parts.push(part); });
    child.on('close', code => {
      if (settled) return;
      try { const result = JSON.parse(Buffer.concat(parts).toString('utf8')); if (result.error || code !== 0) finish(new BillParseError(result.error || 'EXTRACTION_FAILED')); else finish(null, result); }
      catch { finish(new BillParseError('EXTRACTION_FAILED')); }
    });
    onProgress?.({ phase: 'extracting', completed: 0, total: null }); child.stdin.end(bytes);
  });
}

function canonical(record, mapping, index, options, warnings) {
  const cells = record.cells ?? [], map = mapping?.map ?? {}, get = name => text(cells[map[name]]);
  const raw = record.raw_text ?? JSON.stringify({ sheet: record.sheet ?? null, cells });
  if (raw.length > MAX_RAW) fail('ROW_TOO_LARGE');
  const issues = [...(record.issues ?? []), ...(mapping?.duplicate ?? [])];
  if (!mapping?.recognized) issues.push('HEADER_NOT_RECOGNIZED');
  else if (cells.length !== mapping.keys.length) issues.push('COLUMN_COUNT_MISMATCH');
  const result = { row_id: 'r' + String(index + 1).padStart(6, '0'), line: record.line, page: record.page ?? null,
    raw_text: raw, occurred_on: calendar(get('date')), amount_minor: null, currency: null, direction: direction(get('direction')),
    transaction_id: get('transaction') || null, kind_hint: 'unknown', counterparty: get('counterparty'), description: get('description'),
    reference_id: get('reference') || null, payment_channel: null, issues };
  for (const [field, target] of [['transaction', 'transaction_id'], ['reference', 'reference_id']]) {
    if (record.numeric_columns?.includes(map[field])) {
      // Numeric cells may already have lost leading zeros or significant digits.
      // Their displayed value must never become a cross-file identity key.
      result[target] = null; issues.push('NUMERIC_IDENTIFIER_REQUIRES_REVIEW');
    }
    if (record.formula_columns?.includes(map[field])) result[target] = null;
  }
  if (!result.occurred_on) issues.push('DATE_MISSING_OR_INVALID');
  let amountText = get('amount');
  if (map.amount === undefined) {
    const debit = get('debit'), credit = get('credit');
    const isNonzero = s => s && !/^[+-]?0+(?:\.0+)?$/.test(s.replaceAll(',', '')) && !['-', '—'].includes(s);
    if (isNonzero(debit) && isNonzero(credit)) issues.push('AMBIGUOUS_DEBIT_CREDIT');
    else if (isNonzero(debit)) { amountText = debit; result.direction = 'out'; }
    else if (isNonzero(credit)) { amountText = credit; result.direction = 'in'; }
  }
  const explicitCurrency = get('currency'), amountCurrency = currencyFromAmount(amountText);
  if (explicitCurrency) { result.currency = currencyCode(explicitCurrency); if (!result.currency) issues.push('UNSUPPORTED_CURRENCY'); }
  else if (amountCurrency) result.currency = amountCurrency;
  else if (options.default_currency) { result.currency = options.default_currency; warnings.add('CURRENCY_FROM_SELECTED_ACCOUNT'); }
  if (amountCurrency && result.currency && amountCurrency !== result.currency) issues.push('CURRENCY_CONFLICT');
  if (!result.currency) issues.push('CURRENCY_MISSING');
  const amount = parseBillAmount(amountText, result.currency); result.amount_minor = amount.amount;
  if (amount.issue) issues.push(amount.issue);
  if (amount.negative) { if (result.direction === 'in') issues.push('AMOUNT_DIRECTION_CONFLICT'); else if (result.direction === 'unknown') result.direction = 'out'; }
  const typeText = get('kind'), hint = `${typeText} ${result.description}`;
  if (/退款|退货|refund/i.test(hint)) result.kind_hint = 'refund';
  else if (/手续费|服务费|commission|\bfee\b/i.test(hint)) result.kind_hint = 'fee';
  else if (/转账|转入|转出|划转|transfer/i.test(hint)) result.kind_hint = 'transfer';
  else result.kind_hint = result.direction === 'out' ? 'expense' : result.direction === 'in' ? 'income' : 'unknown';
  if (result.direction === 'unknown') issues.push('DIRECTION_UNCLEAR');
  const method = get('method'), channelText = `${method} ${result.counterparty} ${result.description}`;
  if (!['wechat', 'alipay'].includes(options.source)) {
    if (/微信|财付通|wechat|tenpay/i.test(channelText)) result.payment_channel = 'wechat';
    if (/支付宝|alipay/i.test(channelText)) { if (result.payment_channel) issues.push('PAYMENT_CHANNEL_AMBIGUOUS'); else result.payment_channel = 'alipay'; }
  } else if (/银行|储蓄卡|信用卡|银行卡|debit card|credit card/i.test(method)) issues.push('BANK_FUNDED_CHANNEL');
  const status = get('status');
  if (/交易失败|支付失败|交易关闭|已关闭|已撤销|已取消|未支付|待支付|pending|failed|cancelled/i.test(status)) issues.push('TRANSACTION_NOT_SETTLED');
  else if (/已退款|部分退款/.test(status)) issues.push('REFUND_STATUS_REQUIRES_REVIEW');
  for (const [field, issue] of [['extra_fee', 'EXTRA_FEE_REQUIRES_REVIEW'], ['refunded_amount', 'REFUND_AMOUNT_REQUIRES_REVIEW']]) {
    const extra = get(field);
    if (extra && !/^(?:[-—]|[+]?0+(?:\.0+)?)$/.test(extra.replaceAll(',', ''))) issues.push(issue);
  }
  for (const [key, limit] of [['counterparty', 500], ['description', 2000], ['transaction_id', 200], ['reference_id', 200]]) {
    if (result[key]?.length > limit) { result[key] = key.endsWith('_id') ? null : ''; issues.push(key.toUpperCase() + '_TOO_LONG_SEE_RAW'); }
  }
  result.issues = [...new Set(issues)]; return result;
}

export async function parseBillFile({ bytes, filename, mime, source, default_currency = null, signal, onProgress } = {}) {
  checkAbort(signal);
  if (!(bytes instanceof Uint8Array) || !bytes.length || bytes.length > MAX_BYTES) fail('INVALID_STATEMENT_SIZE');
  if (!SOURCES.has(source)) fail('UNSUPPORTED_BILL_SOURCE');
  if (default_currency !== null && !CURRENCIES.has(default_currency)) fail('INVALID_DEFAULT_CURRENCY');
  if (typeof filename !== 'string' || filename.length > 255) fail('INVALID_FILENAME');
  bytes = Buffer.from(bytes); const extension = extname(filename).toLowerCase();
  let extracted, format, encoding = null;
  if (bytes.subarray(0, 5).toString() === '%PDF-') format = 'pdf';
  else if (bytes.subarray(0, 4).toString('hex') === '504b0304') format = 'xlsx';
  else if (bytes.subarray(0, 8).toString('hex') === 'd0cf11e0a1b11ae1') format = 'xls';
  else if (['.csv', '.tsv'].includes(extension)) format = extension.slice(1);
  else fail('UNSUPPORTED_STATEMENT_FORMAT');
  const warnings = new Set(['TEMPLATE_NOT_VERIFIED']);
  if (format === 'csv' || format === 'tsv') {
    const decoded = decode(bytes); encoding = decoded.encoding;
    if (encoding !== 'utf-8') warnings.add('TEXT_ENCODING_' + encoding.toUpperCase());
    let separator = format === 'tsv' ? '\t' : ',';
    if (format === 'csv') {
      const candidates = [',', '\t', ';'].map(delimiter => ({ delimiter, score: decoded.value.split(/\r?\n/).slice(0, 60).reduce((max, line) => Math.max(max, line.split(delimiter).length), 0) }));
      separator = candidates.sort((a, b) => b.score - a.score)[0].delimiter;
    }
    extracted = { tables: [{ records: await delimited(decoded.value, separator, signal) }], warnings: [] };
  } else extracted = await extractBinary(bytes, format, signal, onProgress);
  for (const warning of extracted.warnings ?? []) warnings.add(warning);
  const rows = [], headerSignatures = []; let seen = 0;
  const total = extracted.tables.reduce((n, table) => n + table.records.length, 0);
  for (const table of extracted.tables) {
    let found = -1, mapping;
    for (let i = 0; i < Math.min(100, table.records.length); i++) { const candidate = header(table.records[i].cells ?? []); if (candidate.recognized) { found = i; mapping = candidate; break; } }
    if (found >= 0) headerSignatures.push(mapping.keys.join('|')); else warnings.add('HEADER_NOT_RECOGNIZED');
    for (let i = found + 1; i < table.records.length; i++) {
      if (!(seen++ % 256)) { checkAbort(signal); onProgress?.({ phase: 'normalizing', completed: seen, total }); await yieldNow(); }
      const record = table.records[i];
      if (!(record.cells ?? []).some(v => text(v)) && !text(record.raw_text)) continue;
      if (mapping && header(record.cells ?? []).keys.join('|') === mapping.keys.join('|')) continue;
      if (rows.length >= MAX_ROWS) fail('ROW_LIMIT_EXCEEDED');
      rows.push(canonical(record, mapping, rows.length, { source, default_currency }, warnings));
    }
  }
  checkAbort(signal); if (!rows.length) fail('NO_TRANSACTION_ROWS');
  onProgress?.({ phase: 'complete', completed: rows.length, total: rows.length });
  const signature = createHash('sha256').update(headerSignatures.join('\n')).digest('hex').slice(0, 12);
  return { parser_version: BILL_PARSER_VERSION, template_id: `${source}-${format}-${signature}`, template_verified: false, warnings: [...warnings], rows };
}
