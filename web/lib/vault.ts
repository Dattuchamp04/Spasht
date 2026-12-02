// Health vault: reports saved ONLY in this browser (localStorage). Nothing goes to a server.
// Each entry keeps just what the timeline needs: values and ranges exactly as printed on the report.
import type { Report } from "./api";

export interface VaultLab {
  test_id: string; name: string; value: number | null; value_text: string; unit: string;
  ref_low: number | null; ref_high: number | null; state: string;
}
export interface VaultEntry {
  key: string; profile: string; file: string; saved_at: string; report_date: string | null;
  report_date_label: string | null; urgency: string; labs: VaultLab[];
}

const KEY = "spasht.vault.v1";

export function loadVault(): VaultEntry[] {
  if (typeof window === "undefined") return [];
  try { return JSON.parse(window.localStorage.getItem(KEY) || "[]"); } catch { return []; }
}

function store(v: VaultEntry[]) {
  try { window.localStorage.setItem(KEY, JSON.stringify(v)); } catch { /* storage full or blocked */ }
}

export function saveToVault(r: Report, profile: string): VaultEntry[] {
  const entry: VaultEntry = {
    key: `${profile}|${r.file}|${r.report_date_iso || ""}|${r.labs.map(l => l.value_text).join(",")}`,
    profile, file: r.file, saved_at: new Date().toISOString(),
    report_date: r.report_date_iso, report_date_label: r.report_date, urgency: r.urgency,
    labs: r.labs.filter(l => !l.needs_confirm).map(l => ({
      test_id: l.test_id, name: l.name, value: l.value, value_text: l.value_text, unit: l.unit,
      ref_low: l.ref_low, ref_high: l.ref_high, state: l.state,
    })),
  };
  const v = loadVault().filter(e => e.key !== entry.key);
  v.push(entry);
  store(v);
  return v;
}

export function removeFromVault(key: string): VaultEntry[] {
  const v = loadVault().filter(e => e.key !== key);
  store(v);
  return v;
}

export function exportVault(): string {
  return JSON.stringify({ app: "spasht", version: 1, entries: loadVault() }, null, 2);
}

export function importVault(json: string): VaultEntry[] {
  const data = JSON.parse(json);
  const incoming: VaultEntry[] = Array.isArray(data?.entries) ? data.entries : [];
  const byKey = new Map(loadVault().map(e => [e.key, e]));
  for (const e of incoming) if (e && e.key && Array.isArray(e.labs)) byKey.set(e.key, e);
  const v = [...byKey.values()];
  store(v);
  return v;
}

/** Every saved reading of one test for one profile, oldest first (report date, else save time). */
export function series(v: VaultEntry[], profile: string, testId: string, unit: string) {
  return v.filter(e => e.profile === profile)
    .map(e => ({ e, lab: e.labs.find(l => l.test_id === testId && l.unit === unit) }))
    .filter(x => x.lab && x.lab.value !== null)
    .sort((a, b) => (a.e.report_date || a.e.saved_at).localeCompare(b.e.report_date || b.e.saved_at))
    .map(x => ({ when: x.e.report_date_label || x.e.saved_at.slice(0, 10), lab: x.lab as VaultLab }));
}
