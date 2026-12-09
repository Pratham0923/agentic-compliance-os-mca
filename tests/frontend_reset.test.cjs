// Run: npm install && npx playwright install chromium && npm run test:frontend
// Or set PLAYWRIGHT_CHANNEL=chrome to use an installed Chrome browser.
// The API runs with a temporary database; existing local data is never used.
const {test, before, after} = require('node:test');
const assert = require('node:assert/strict');
const {mkdtempSync, readFileSync} = require('node:fs');
const {tmpdir} = require('node:os');
const path = require('node:path');
const net = require('node:net');
const {spawn} = require('node:child_process');
const {setTimeout: delay} = require('node:timers/promises');
const {chromium} = require('playwright');

const root = path.resolve(__dirname, '..');
const dataDir = mkdtempSync(path.join(tmpdir(), 'compliance-reset-test-'));
const sample = path.join(root, 'data/sample_inputs/random_document.pdf');
let server, browser, baseURL;

before(async () => {
  const socket = net.createServer();
  await new Promise(resolve => socket.listen(0, '127.0.0.1', resolve));
  const port = socket.address().port;
  await new Promise(resolve => socket.close(resolve));
  baseURL = `http://127.0.0.1:${port}`;
  server = spawn(process.env.PYTHON || 'python', [
    '-m', 'uvicorn', 'api.main:app', '--host', '127.0.0.1', '--port', String(port),
  ], {cwd: root, env: {...process.env, COMPLIANCE_DATA_DIR: dataDir}, windowsHide: true});
  let output = '';
  server.stdout.on('data', data => { output += data; });
  server.stderr.on('data', data => { output += data; });
  server.on('error', error => { output += error.message; });
  let ready = false;
  for(let attempt = 0; attempt < 100; attempt++) {
    try { ready = (await fetch(`${baseURL}/health`)).ok; } catch {}
    if(ready) break;
    if(server.exitCode !== null) throw new Error(output);
    await delay(200);
  }
  assert.ok(ready, `API startup failed: ${output}`);
  browser = await chromium.launch({headless: true,
    ...(process.env.PLAYWRIGHT_CHANNEL ? {channel: process.env.PLAYWRIGHT_CHANNEL} : {})});
});

after(async () => {
  await browser?.close();
  if(server && server.exitCode === null) {
    server.kill();
    await new Promise(resolve => server.once('exit', resolve));
  }
});

async function json(response) {
  assert.ok(response.ok(), await response.text());
  return response.json();
}

async function populated(t) {
  const context = await browser.newContext({baseURL});
  t.after(() => context.close());
  const page = await context.newPage();
  page.setDefaultTimeout(10000);
  page.on('response', async response => {
    if(response.status() >= 400) console.error(response.url(), await response.text());
  });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  t.after(() => assert.deepEqual(errors, []));
  const company = {name: 'Reset Test Company', cin: 'U62000MH2018PLC123456',
    financial_year_start: '2024-04-01', financial_year_end: '2025-03-31'};
  const saved = await json(await context.request.post('/company', {data: company}));
  const id = saved.workspace_id;
  await json(await context.request.post('/documents', {multipart: {
    workspace_id: id, document_type: 'SUPPORTING_DOCUMENT',
    file: {name: 'evidence.pdf', mimeType: 'application/pdf', buffer: readFileSync(sample)},
  }}));
  await page.goto('/');
  await page.waitForFunction(() => !document.getElementById('reset-assessment').disabled);
  await page.evaluate(id => {
    localStorage.setItem('complianceWorkspace', id);
    localStorage.setItem('complianceDomain', 'ESIC');
    localStorage.setItem('unrelated-preference', 'keep');
  }, id);
  await page.reload();
  await page.waitForFunction(() => document.getElementById('document-list').textContent.includes('evidence.pdf'));
  await page.locator('[data-view="assessment"]').click();
  await page.locator('#demo-data').check();
  await page.locator('#demo-case').selectOption('contribution_mismatch');
  await page.getByRole('button', {name: 'Run deterministic assessment', exact: true}).click();
  await page.waitForFunction(() => document.querySelector('#overall-status .status'));
  const assessmentId = await page.evaluate(() => state.assessmentId);
  await json(await context.request.post(`/approval/${assessmentId}`, {data: {
    action: 'ACKNOWLEDGE_BLOCKER', reviewer_id: 'reset-tester',
    recorded_at: '2026-11-12T10:00:00Z', reason: 'Retain this review in history.',
  }}));
  await json(await context.request.post('/chat', {data: {
    workspace_id: id, message: 'Show my current assessment status', provider: 'local',
  }}));
  await page.locator('[data-view="report"]').click();
  await page.locator('#report-button').click();
  await page.waitForFunction(() => document.getElementById('pdf-download').hasAttribute('href'));
  const exported = await context.request.get(`/report/${assessmentId}/export/pdf`);
  assert.ok(exported.ok());
  await page.locator('[data-view="company"]').click();
  for(const [name, value] of Object.entries(company)) {
    await page.locator(`#company-form [name="${name}"]`).fill(value);
  }
  await page.locator('#document-file').setInputFiles(sample);
  await page.evaluate(() => {
    document.getElementById('epfo-input').value = '{"evidence":{"old":true}}';
    document.getElementById('legal-results').textContent = 'Old legal result';
    document.getElementById('chat-thread').textContent = 'Old assessment conversation';
  });
  await page.waitForFunction(() => !document.getElementById('reset-assessment').disabled);
  return {page, context, id, assessmentId};
}

async function snapshot(page) {
  return page.evaluate(() => ({
    state: JSON.stringify(state), storage: {...localStorage},
    fields: [...document.querySelectorAll('input, textarea, select')].map(el => [el.id, el.name, el.value, el.checked]),
    views: [...document.querySelectorAll('.view')].map(el => el.innerHTML),
  }));
}

async function assertEmpty(page) {
  assert.deepEqual(await page.locator('#company-form input').evaluateAll(inputs => inputs.map(input => input.value)), ['', '', '', '']);
  assert.equal(await page.locator('#document-file').evaluate(el => el.files.length), 0);
  assert.equal(await page.locator('#epfo-input').inputValue(), '');
  assert.equal(await page.locator('#demo-data').isChecked(), false);
  assert.equal(await page.locator('#document-list').textContent(), 'No uploaded documents.');
  assert.equal(await page.locator('#overall-status').textContent(), 'No assessment yet');
  assert.ok(!(await page.locator('#overall-copy').textContent()).includes('Critic:'));
  assert.equal(await page.locator('.module-card').count(), 0);
  for(const id of ['detail-content', 'findings-content', 'remediation-content', 'critic-content', 'approval-state', 'report-content']) {
    assert.equal(await page.locator(`#${id}`).textContent(), 'No assessment loaded.');
  }
  for(const format of ['pdf', 'docx']) assert.equal(await page.locator(`#${format}-download`).getAttribute('href'), null);
  assert.equal(await page.locator('#chat-thread').textContent(), '');
  assert.equal(await page.locator('#legal-results').textContent(), 'No legal search run.');
  assert.deepEqual(await page.evaluate(() => [state.workspaceId, state.assessmentId, state.assessment, state.documents]), [null, null, null, []]);
  assert.equal(await page.evaluate(() => localStorage.getItem('complianceWorkspace')), null);
  assert.equal(await page.evaluate(() => localStorage.getItem('unrelated-preference')), 'keep');
  assert.equal(await page.locator('#domain-selector').inputValue(), 'ESIC');
}

test('cancel preserves inputs, selected files, results, persistence, and active workspace', async t => {
  const {page} = await populated(t);
  const before = await snapshot(page);
  const database = readFileSync(path.join(dataDir, 'compliance_os.sqlite3'));
  page.once('dialog', async dialog => {
    assert.equal(dialog.type(), 'confirm');
    assert.match(dialog.message(), /Saved reports and audit history will be preserved/);
    await dialog.dismiss();
  });
  await page.locator('#reset-assessment').click();
  assert.deepEqual(await snapshot(page), before);
  assert.deepEqual(readFileSync(path.join(dataDir, 'compliance_os.sqlite3')), database);
});

test('confirmed reset stays empty after refresh and preserves reports and audit records', async t => {
  const {page, context, id, assessmentId} = await populated(t);
  const report = await json(await context.request.get(`/report/${assessmentId}`));
  const approval = await json(await context.request.get(`/approval/${assessmentId}`));
  const database = readFileSync(path.join(dataDir, 'compliance_os.sqlite3'));
  const writes = [];
  page.on('request', request => { if(request.method() !== 'GET') writes.push(request.url()); });
  page.once('dialog', dialog => dialog.accept());
  await page.locator('#reset-assessment').click();
  await assertEmpty(page);
  await page.reload();
  await page.waitForFunction(() => !document.getElementById('reset-assessment').disabled);
  await assertEmpty(page);
  assert.deepEqual(writes, []);
  // Byte-for-byte equality includes workspaces/session blobs, assessments, and reports.
  assert.deepEqual(readFileSync(path.join(dataDir, 'compliance_os.sqlite3')), database);
  assert.deepEqual(await json(await context.request.get(`/report/${assessmentId}`)), report);
  assert.deepEqual(await json(await context.request.get(`/approval/${assessmentId}`)), approval);
  assert.equal((await json(await context.request.get(`/documents/${id}`))).documents.length, 1);
  const exportPath = path.join(dataDir, 'exports', assessmentId);
  assert.ok(require('node:fs').readdirSync(exportPath).some(name => name.endsWith('.pdf')));
  await page.locator('[data-view="company"]').click();
  await page.locator('#company-form [name="name"]').fill('Fresh company');
  await page.getByRole('button', {name: 'Save company profile', exact: true}).click();
  await page.waitForFunction(() => document.getElementById('workspace-label').textContent === 'Fresh company');
  const newId = await page.evaluate(() => state.workspaceId);
  assert.notEqual(newId, id);
  assert.deepEqual((await json(await context.request.get(`/documents/${newId}`))).documents, []);
  assert.equal((await json(await context.request.get(`/company/${id}`))).company.name, 'Reset Test Company');
});

test('reset waits for pending workspace restoration', async t => {
  const {page, id} = await populated(t);
  let release, entered;
  const reached = new Promise(resolve => { entered = resolve; });
  const hold = new Promise(resolve => { release = resolve; });
  await page.route(`**/documents/${id}`, async route => {
    entered();
    await hold;
    await route.continue();
  });
  await page.reload();
  await reached;
  assert.equal(await page.locator('#reset-assessment').isDisabled(), true);
  release();
  await page.waitForFunction(() => !document.getElementById('reset-assessment').disabled);
  page.once('dialog', dialog => dialog.accept());
  await page.locator('[data-view="company"]').click();
  await page.locator('#reset-assessment').click();
  await assertEmpty(page);
});

test('storage failure leaves the active assessment intact', async t => {
  const {page} = await populated(t);
  const before = await snapshot(page);
  await page.evaluate(() => { Storage.prototype.removeItem = () => { throw new Error('Storage unavailable'); }; });
  page.once('dialog', dialog => dialog.accept());
  await page.locator('#reset-assessment').click();
  assert.deepEqual(await snapshot(page), before);
  assert.match(await page.locator('#notice').textContent(), /Unable to reset/);
});

test('cancel document removal preserves the current workflow and sends no delete', async t => {
  const {page, context, id} = await populated(t);
  await page.locator('[data-view="documents"]').click();
  const before = await snapshot(page);
  const deletes = [];
  page.on('request', request => { if(request.method() === 'DELETE') deletes.push(request.url()); });
  await page.locator('.document-remove').click();
  assert.equal(await page.locator('#remove-document-question').textContent(),
    'Are you sure you want to remove this document?');
  assert.equal(await page.locator('#remove-document-dialog').isVisible(), true);
  await page.locator('#cancel-document-removal').click();
  assert.equal(await page.locator('#remove-document-dialog').isVisible(), false);
  assert.deepEqual(await snapshot(page), before);
  assert.deepEqual(deletes, []);
  assert.equal((await json(await context.request.get(`/documents/${id}`))).documents.length, 1);
});

test('remove one processed document, refresh, and upload a replacement without reset', async t => {
  const {page, context, id, assessmentId} = await populated(t);
  await page.locator('[data-view="documents"]').click();
  await page.getByRole('button', {name: 'Upload PDF', exact: true}).click();
  await page.waitForFunction(() => state.documents.length === 2 && !pendingRequests);
  await page.getByRole('button', {name: 'Remove evidence.pdf', exact: true}).click();
  await page.screenshot({path: path.join(root, '.tmp/document-removal-confirmation.png')});
  await page.locator('#confirm-document-removal').click();
  await page.waitForFunction(() => state.documents.length === 1 && !pendingRequests);
  assert.equal(await page.locator('#remove-document-dialog').isVisible(), false);
  assert.equal(await page.locator('.document-remove').count(), 1);
  assert.equal(await page.evaluate(() => state.workspaceId), id);
  assert.equal(await page.evaluate(() => state.assessmentId), null);
  assert.match(await page.locator('#document-update-note').textContent(), /Re-evaluate/);
  assert.equal(await page.locator('#chat-thread').textContent(), '');
  assert.equal(await page.locator('#pdf-download').getAttribute('href'), null);
  assert.equal((await context.request.get(`/assessment/${assessmentId}`)).status(), 409);
  await page.reload();
  await page.waitForFunction(() => state.documents.length === 1 && !pendingRequests);
  await page.locator('[data-view="documents"]').click();
  assert.equal(await page.locator('.document-remove').count(), 1);
  assert.match(await page.locator('#document-update-note').textContent(), /Re-evaluate/);
  await page.locator('#document-file').setInputFiles(sample);
  await page.getByRole('button', {name: 'Upload PDF', exact: true}).click();
  await page.waitForFunction(() => state.documents.length === 2 && !pendingRequests);
  assert.equal((await json(await context.request.get(`/documents/${id}`))).documents.length, 2);
  await page.locator('[data-view="assessment"]').click();
  await page.locator('#demo-data').check();
  await page.getByRole('button', {name: 'Run deterministic assessment', exact: true}).click();
  await page.waitForFunction(() => state.assessmentId && !pendingRequests);
  assert.equal(await page.locator('#document-update-note').textContent(), '');
});

test('failed document removal keeps the document and allows retry', async t => {
  const {page} = await populated(t);
  await page.locator('[data-view="documents"]').click();
  const before = await snapshot(page);
  await page.route('**/documents/*/*', route => route.fulfill({status: 500,
    contentType: 'application/json', body: JSON.stringify({detail: 'Storage busy; please retry.'})}));
  await page.locator('.document-remove').click();
  await page.locator('#confirm-document-removal').click();
  await page.waitForFunction(() => document.getElementById('remove-document-error').textContent);
  assert.match(await page.locator('#remove-document-error').textContent(), /Storage busy/);
  assert.equal(await page.locator('#remove-document-dialog').isVisible(), true);
  assert.deepEqual(await snapshot(page), before);
  await page.unroute('**/documents/*/*');
  await page.locator('#confirm-document-removal').click();
  await page.waitForFunction(() => state.documents.length === 0 && !pendingRequests);
  assert.equal(await page.locator('#document-list').textContent(), 'No uploaded documents.');
});
