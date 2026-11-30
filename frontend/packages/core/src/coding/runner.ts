// Runs a JS solution against the question's tests in a throw-away Web Worker:
// no DOM, network APIs removed before the code is evaluated, hard timeout → terminate.
import type { RunResult } from '@iq/core/api/features'

const WORKER = `
  self.fetch = undefined; self.XMLHttpRequest = undefined; self.WebSocket = undefined;
  self.importScripts = undefined; self.EventSource = undefined; self.indexedDB = undefined;
  self.onmessage = (e) => {
    const { code, fn, tests } = e.data;
    const results = [];
    let impl;
    try { impl = new Function(code + '\\n;return typeof ' + fn + ' === "function" ? ' + fn + ' : undefined;')(); }
    catch (err) { self.postMessage({ passed: 0, total: tests.length, results, error: String(err) }); return; }
    if (!impl) { self.postMessage({ passed: 0, total: tests.length, results, error: 'Function ' + fn + ' not found' }); return; }
    const eq = (a, b) => JSON.stringify(a) === JSON.stringify(b);
    for (const t of tests) {
      try {
        const got = impl(...structuredClone(t.args));
        results.push({ args: t.args, expected: t.expected, got, ok: eq(got, t.expected) });
      } catch (err) { results.push({ args: t.args, expected: t.expected, ok: false, error: String(err) }); }
    }
    self.postMessage({ passed: results.filter((r) => r.ok).length, total: tests.length, results, error: null });
  };`

export function runTests(code: string, fn: string, tests: { args: unknown[]; expected: unknown }[], timeoutMs = 3000): Promise<RunResult> {
  return new Promise((resolve) => {
    const url = URL.createObjectURL(new Blob([WORKER], { type: 'text/javascript' }))
    const w = new Worker(url)
    const done = (r: RunResult) => { clearTimeout(timer); w.terminate(); URL.revokeObjectURL(url); resolve(r) }
    const timer = setTimeout(() => done({ passed: 0, total: tests.length, results: [], error: 'timeout' }), timeoutMs)
    w.onmessage = (e) => done(e.data as RunResult)
    w.onerror = (e) => done({ passed: 0, total: tests.length, results: [], error: e.message })
    w.postMessage({ code, fn, tests: JSON.parse(JSON.stringify(tests)) }) // plain data (no Vue proxies)
  })
}
