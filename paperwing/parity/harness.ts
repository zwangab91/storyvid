// Runs Paperwing's real server functions (server/geminiPipeline.ts, copied unchanged) against a stand-in for the
// Gemini REST API and prints every HTTP request they send, so they can be compared with the Python port's requests.
//   npx tsx harness.ts case.json > requests.json
import fs from 'node:fs';
import * as P from './server/geminiPipeline.ts';

process.env.GEMINI_API_KEY = 'test-key';
const caseSpec = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const canned = caseSpec.canned as Record<string, any>;
const captured: any[] = [];

const realFetch = globalThis.fetch;
globalThis.fetch = (async (input: any, init?: any) => {
  const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url;
  let method = init?.method;
  let body: any = init?.body;
  if (typeof input !== 'string' && !(input instanceof URL)) {
    method = method || input.method;
    if (body === undefined) body = await input.clone().text();
  }
  method = method || 'GET';
  if (body instanceof Uint8Array || body instanceof ArrayBuffer) body = new TextDecoder().decode(body as any);
  try { body = typeof body === 'string' && body ? JSON.parse(body) : body; } catch { /* keep raw */ }
  const h = new Headers(init?.headers ?? (typeof input !== 'string' && !(input instanceof URL) ? input.headers : undefined));
  const headers: Record<string, string> = {};
  h.forEach((v, k) => { headers[k] = v; });
  captured.push({ method, url, body, headers });
  let key = 'generate';
  if (url.includes('/interactions')) key = 'interactions';
  else if (url.includes('streamGenerateContent')) key = 'stream';
  else if (body?.generationConfig?.responseModalities?.includes?.('AUDIO')) key = 'tts';
  else if (body?.generationConfig?.responseSchema?.properties?.segments) key = 'align';
  else if (body?.generationConfig?.responseSchema?.properties?.beats) key = 'split';
  else if (body?.generationConfig?.responseSchema?.properties?.scenes) key = 'storyboard';
  else if (body?.generationConfig?.responseSchema?.properties?.useCharacterReference) key = 'refmode';
  else if (body?.generationConfig?.imageConfig) key = 'image';
  const resp = canned[key] ?? canned.generate;
  if (key === 'stream') {
    const text = `data: ${JSON.stringify(resp)}\r\n\r\n`;
    return new Response(text, { status: 200, headers: { 'content-type': 'text/event-stream' } });
  }
  return new Response(JSON.stringify(resp), { status: 200, headers: { 'content-type': 'application/json' } });
}) as any;

const fn = (P as any)[caseSpec.fn];
let result: any;
let error: string | undefined;
try {
  result = await fn(caseSpec.args);
} catch (e: any) {
  error = String(e?.message || e);
}
globalThis.fetch = realFetch;
const brief = (v: any): any => {
  if (typeof v === 'string') return v.length > 200 ? `${v.slice(0, 60)}…(${v.length})` : v;
  if (Array.isArray(v)) return v.map(brief);
  if (v && typeof v === 'object') return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, brief(x)]));
  return v;
};
process.stdout.write(JSON.stringify({ requests: captured, error, result: brief(result) }));
