// Typed client for the Spasht API (api/main.py).
import uiEn from "./ui-en.json";

export const API = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");

export type State = "in_range" | "near" | "outside" | "critical" | "confirm";

export interface Lab {
  index: number; test_id: string; name: string; loinc: string | null; category: string;
  value: number | null; value_text: string; unit: string; ref_low: number | null; ref_high: number | null;
  range_display: string; general_range: boolean; flag: string; state: State; flag_word: string;
  needs_confirm: boolean; confirm_reasons: string[]; other_readings: string[]; cross_checked: boolean;
  has_crop: boolean; sentences: string[];
}

export interface Report {
  id: string; file: string; lang: string; languages: Record<string, string>; spasht_version: string;
  source_kind: string; ocr_readers: string[]; low_quality: boolean;
  subject: { age: number | null; sex: string | null }; report_date: string | null; pii_masked: number;
  counts: Record<State, number>; labs: Lab[]; urgency: "today" | "visit" | "confirm" | "routine";
  report_date_iso: string | null; critical: string[]; tested: string[]; stands_out: string[];
  pending: string[]; ask_doctor: string[]; insights: { group: string; text: string }[];
  terms: { title: string; definition: string; source_name: string; source_url: string }[];
  suggestions: string[];
  safety: { sentences_checked: number; sentences_withheld: number; log: { gate: string; action: string; detail: string }[] };
  has_photo: boolean;
}

export interface Reply {
  intent: string; text: string; bullets: string[]; explanation: string | null; explained_by: string | null;
  quote: string | null; definition: { title: string; text: string; source_name: string; source_url: string } | null;
  gate: string;
}

/** English screen text built into the app (scripts/export_web_ui.py): real words on first paint, before the API answers. */
export const UI_EN = uiEn as UIStrings;

/** Called while a free server wakes up (first visit after it slept), so the page can say so instead of hanging. */
let onWaking: ((waking: boolean) => void) | null = null;
export const setWakingListener = (fn: ((waking: boolean) => void) | null) => { onWaking = fn; };

const sleep = (ms: number) => new Promise(r => setTimeout(r, ms));

/** fetch that rides out a cold start: network errors and 502/503/504 are retried for up to ~90 s. */
async function call(url: string, init?: RequestInit): Promise<Response> {
  const until = Date.now() + 90_000;
  for (let attempt = 0; ; attempt++) {
    try {
      const res = await fetch(url, init);
      if (![502, 503, 504].includes(res.status) || Date.now() > until) { if (attempt) onWaking?.(false); return res; }
    } catch (e) {
      if (Date.now() > until) { onWaking?.(false); throw new Error("Cannot reach the Spasht engine. Please check your connection and try again."); }
    }
    onWaking?.(true);
    await sleep(Math.min(8000, 1500 * (attempt + 1)));
  }
}

/** Warm the server as soon as the page opens, so it is ready by the time a report is chosen. */
export async function wake(): Promise<boolean> {
  try { return (await call(`${API}/api/health`, { cache: "no-store" })).ok; } catch { return false; }
}

async function json<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let msg = `${res.status}`;
    try { msg = (await res.json()).detail || msg; } catch { /* not json */ }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export async function analyzeFile(file: File, lang: string, cloud: boolean): Promise<Report> {
  const fd = new FormData();
  fd.append("file", file); fd.append("lang", lang); fd.append("cloud_ocr", String(cloud));
  return json(await call(`${API}/api/analyze`, { method: "POST", body: fd }));
}

export async function analyzeText(text: string, lang: string): Promise<Report> {
  const fd = new FormData();
  fd.append("text", text); fd.append("lang", lang);
  return json(await call(`${API}/api/analyze`, { method: "POST", body: fd }));
}

export async function analyzeSample(name: string, lang: string): Promise<Report> {
  return json(await call(`${API}/api/samples/${encodeURIComponent(name)}?lang=${lang}`, { method: "POST" }));
}

export async function getReport(id: string, lang: string): Promise<Report> {
  return json(await call(`${API}/api/report/${id}?lang=${lang}`));
}

export async function confirm(id: string, corrections: Record<number, string>, sex: string | null, lang: string): Promise<Report> {
  return json(await call(`${API}/api/report/${id}/confirm`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ corrections, sex, lang }),
  }));
}

export async function ask(id: string, question: string, lang: string, explain: boolean): Promise<Reply> {
  return json(await call(`${API}/api/report/${id}/ask`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, lang, explain }),
  }));
}

export const cropUrl = (id: string, i: number) => `${API}/api/report/${id}/crop/${i}.png`;
export const overlayUrl = (id: string) => `${API}/api/report/${id}/overlay.png`;
export const cardUrl = (id: string, lang: string) => `${API}/api/report/${id}/card.png?lang=${lang}`;
export const pdfUrl = (id: string, lang: string) => `${API}/api/report/${id}/doctor.pdf?lang=${lang}`;

export interface UIStrings {
  ui: Record<string, string>; chat: Record<string, string>; flags: Record<string, string>;
  categories: Record<string, string>; languages: Record<string, string>;
}

export async function getUI(lang: string): Promise<UIStrings> {
  return json(await call(`${API}/api/ui?lang=${lang}`));
}

export async function getSamples(): Promise<string[]> {
  return json(await call(`${API}/api/samples`));
}
