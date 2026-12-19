import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { runInNewContext } from 'node:vm';

const script = readFileSync(new URL('../web/app.js', import.meta.url), 'utf8');

class Element extends EventTarget {
  fields = new Map();
  resets = 0;
  classList = { add() {}, remove() {}, toggle() {} };
  style = {};

  querySelector() { return null; }

  addEventListener(type, listener) {
    super.addEventListener(type, event => { this.completion = listener(event); });
  }

  reset() {
    this.resets++;
    this.fields.clear();
  }

  replaceChildren() {}
}

class FormDataFixture extends FormData {
  constructor(form) {
    super();
    for (const [name, value] of form?.fields ?? []) this.set(name, value);
  }
}

async function startDashboard(endpoint) {
  const elements = new Map();
  const element = selector => {
    if (!elements.has(selector)) elements.set(selector, new Element());
    return elements.get(selector);
  };
  let respond;
  let submitted;
  let authenticated = false;
  let refreshes = 0;
  const pending = new Promise(resolve => { respond = resolve; });
  const context = {
    document: { querySelector: element, querySelectorAll: () => [], documentElement: element('html') },
    window: { addEventListener() {}, scrollTo() {} },
    location: { hash: '#command' },
    FormData: FormDataFixture,
    setTimeout() {},
    async fetch(path, options) {
      if (path === '/api/auth/status') return Response.json({ required: true, authenticated });
      assert.equal(path, endpoint);
      submitted = options;
      return pending;
    },
    dashboardRefresh: () => { refreshes++; },
  };
  runInNewContext(script, context);
  runInNewContext('refresh = dashboardRefresh', context);
  await new Promise(setImmediate);
  assert.equal(element('#auth-gate').hidden, false);

  return {
    element,
    submit(selector) {
      const form = element(selector);
      form.querySelector = selector => element(selector === 'button' ? 'submit button' : selector);
      const event = new Event('submit', { cancelable: true });
      form.dispatchEvent(event);
      assert.equal(event.defaultPrevented, true);
      assert.equal(event.currentTarget, null);
      return form.completion;
    },
    respond,
    authenticate() { authenticated = true; },
    get submitted() { return submitted; },
    get refreshes() { return refreshes; },
  };
}

test('successful sign-in resets the form and opens the dashboard after dispatch', async () => {
  const dashboard = await startDashboard('/api/auth/session');
  const form = dashboard.element('#auth-form');
  form.fields.set('token', 'test-workspace-token');
  const complete = dashboard.submit('#auth-form');
  assert.equal(dashboard.element('submit button').disabled, true);
  assert.equal(JSON.parse(dashboard.submitted.body).token, 'test-workspace-token');
  dashboard.authenticate();
  dashboard.respond(new Response(null, { status: 204 }));
  await complete;

  assert.equal(form.resets, 1);
  assert.equal(dashboard.element('#auth-error').textContent, '');
  assert.equal(dashboard.element('#auth-gate').hidden, true);
  assert.equal(dashboard.element('submit button').disabled, false);
  assert.equal(dashboard.refreshes, 1);
});

test('failed sign-in keeps the form available for correction', async () => {
  const dashboard = await startDashboard('/api/auth/session');
  const form = dashboard.element('#auth-form');
  form.fields.set('token', 'wrong-token');
  const complete = dashboard.submit('#auth-form');
  dashboard.respond(Response.json({ error: 'Invalid access token' }, { status: 401 }));
  await complete;

  assert.equal(form.resets, 0);
  assert.equal(dashboard.element('#auth-gate').hidden, false);
  assert.equal(dashboard.element('#auth-error').textContent, 'Invalid access token');
  assert.equal(dashboard.element('submit button').disabled, false);
});

test('successful upload resets its form and refreshes the dashboard after dispatch', async () => {
  const dashboard = await startDashboard('/api/upload');
  const form = dashboard.element('#upload-form');
  form.fields.set('rights_basis', 'owned');
  form.fields.set('discovery_id', 'approved-discovery');
  dashboard.element('#video-file').files = [new File(['test'], 'fixture.mp4')];
  const complete = dashboard.submit('#upload-form');
  assert.equal(dashboard.submitted.body.get('video').name, 'fixture.mp4');
  assert.equal(dashboard.submitted.body.get('rights_basis'), 'owned');
  assert.equal(dashboard.submitted.body.get('discovery_id'), 'approved-discovery');
  dashboard.respond(Response.json({
    filename: 'fixture.mp4', bytes: 4, validation: 'valid',
    metadata: { width: 1080, height: 1920, duration_seconds: 30, video_codec: 'h264' },
  }));
  await complete;

  assert.equal(form.resets, 1);
  assert.match(dashboard.element('#upload-result').textContent, /fixture\.mp4.*rights review pending/);
  assert.equal(dashboard.element('submit button').disabled, false);
  assert.equal(dashboard.refreshes, 1);
});
