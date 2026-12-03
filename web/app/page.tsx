"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  analyzeFile, analyzeSample, analyzeText, ask as askApi, cardUrl, confirm as confirmApi, cropUrl, getReport,
  getSamples, getUI, overlayUrl, pdfUrl, setWakingListener, UI_EN, wake, type Lab, type Reply, type Report, type UIStrings,
} from "../lib/api";
import About from "./about";
import { exportVault, importVault, loadVault, removeFromVault, saveToVault, series, type VaultEntry } from "../lib/vault";

const SAMPLE_LABELS: Record<string, string> = {
  "04_thyroid_phone_photo.jpg": "Phone photo", "01_anaemia_cbc_july.pdf": "CBC with flags",
  "07_bilingual_phc_slip.jpg": "Bilingual slip", "08_ocr_misreads_photo.jpg": "Blurry digits",
  "05_critical_potassium.pdf": "Critical value", "03_diabetes_lipid_kidney.pdf": "Diabetes panel",
};
const STATE_COLOR: Record<string, string> = {
  in_range: "var(--ok)", near: "var(--near)", outside: "var(--out)", critical: "var(--crit)", confirm: "var(--wait)",
};
type Tab = "report" | "visual" | "ask" | "share" | "safety";
type Msg = { q: string; a: Reply };

function RangeBar({ lab, big = false }: { lab: Lab; big?: boolean }) {
  if (lab.value === null || lab.ref_low === null || lab.ref_high === null || lab.ref_high <= lab.ref_low) return null;
  const span = lab.ref_high - lab.ref_low, min = lab.ref_low - 0.6 * span, max = lab.ref_high + 0.6 * span;
  const pos = Math.min(100, Math.max(0, ((lab.value - min) / (max - min)) * 100));
  return (
    <div className={`rb ${big ? "big" : ""}`} aria-label={`${lab.name}: ${lab.flag_word}`}>
      <div className="band" style={{ left: `${(0.6 / 2.2) * 100}%`, width: `${(1 / 2.2) * 100}%` }} />
      <div className="dot" style={{ left: `${pos}%`, background: STATE_COLOR[lab.state] }} />
    </div>
  );
}

function Sparkline({ points }: { points: { when: string; lab: { value: number | null; ref_low: number | null; ref_high: number | null; value_text: string } }[] }) {
  const vals = points.map(p => p.lab.value as number);
  const lows = points.map(p => p.lab.ref_low).filter((x): x is number => x !== null);
  const highs = points.map(p => p.lab.ref_high).filter((x): x is number => x !== null);
  const lo = Math.min(...vals, ...lows), hi = Math.max(...vals, ...highs);
  const w = 260, h = 70, pad = 8, y = (v: number) => h - pad - ((v - lo) / (hi - lo || 1)) * (h - 2 * pad);
  const x = (i: number) => pad + (i * (w - 2 * pad)) / Math.max(1, points.length - 1);
  const band = lows.length && highs.length ? [y(Math.max(...highs)), y(Math.min(...lows))] : null;
  return (
    <svg width={w} height={h} role="img" aria-label="trend">
      {band && <rect x={0} y={band[0]} width={w} height={Math.max(2, band[1] - band[0])} fill="rgba(34,197,94,.15)" />}
      <polyline fill="none" stroke="var(--accent)" strokeWidth={2} points={vals.map((v, i) => `${x(i)},${y(v)}`).join(" ")} />
      {vals.map((v, i) => <circle key={i} cx={x(i)} cy={y(v)} r={4} fill="var(--accent)"><title>{`${points[i].when}: ${points[i].lab.value_text}`}</title></circle>)}
    </svg>
  );
}

export default function Home() {
  const [lang, setLang] = useState("en");
  const [ui, setUI] = useState<UIStrings | null>(UI_EN);
  const [samples, setSamples] = useState<string[]>(Object.keys(SAMPLE_LABELS));
  const [waking, setWaking] = useState(false);
  const [report, setReport] = useState<Report | null>(null);
  const [busy, setBusy] = useState(false);
  const [step, setStep] = useState(-1);
  const [err, setErr] = useState("");
  const [ack, setAck] = useState(false);
  const [cloud, setCloud] = useState(false);
  const [aiExplain, setAiExplain] = useState(false);
  const [tab, setTab] = useState<Tab>("report");
  const [text, setText] = useState("");
  const [fixes, setFixes] = useState<Record<number, string>>({});
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [q, setQ] = useState("");
  const [vault, setVault] = useState<VaultEntry[]>([]);
  const [showVault, setShowVault] = useState(false);
  const [profile, setProfile] = useState("Me");
  const fileRef = useRef<HTMLInputElement>(null);
  const camRef = useRef<HTMLInputElement>(null);
  const importRef = useRef<HTMLInputElement>(null);
  const resRef = useRef<HTMLElement>(null);

  const U = useCallback((k: string, vars: Record<string, string | number> = {}) => {
    let s = ui?.ui[k] ?? ui?.chat[k] ?? k;
    for (const [a, b] of Object.entries(vars)) s = s.replaceAll(`{${a}}`, String(b));
    return s;
  }, [ui]);

  useEffect(() => {
    document.documentElement.lang = lang;
    if (lang === "en") { setUI(UI_EN); return; }
    getUI(lang).then(setUI).catch(() => setErr("Could not load this language. Showing English."));
  }, [lang]);
  useEffect(() => { setWakingListener(setWaking); wake(); return () => setWakingListener(null); }, []);
  // On phones the result panel is below the fold: once a new report has rendered, bring it into view.
  useEffect(() => {
    if (!report || !window.matchMedia("(max-width: 1100px)").matches) return;
    const t = setTimeout(() => resRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 120);
    return () => clearTimeout(t);
  }, [report?.id]); // eslint-disable-line
  useEffect(() => { getSamples().then(setSamples).catch(() => {}); setVault(loadVault()); }, []);
  useEffect(() => { if (report && report.lang !== lang) getReport(report.id, lang).then(setReport).catch(() => {}); }, [lang]); // eslint-disable-line

  async function run(fn: () => Promise<Report>) {
    setErr(""); setBusy(true); setStep(0); setMsgs([]); setFixes({});
    const t = setInterval(() => setStep(s => Math.min(3, s + 1)), 900);
    try {
      const r = await fn(); setReport(r); setTab("report"); setStep(5);
    }
    catch (e) { setErr(e instanceof Error ? e.message : String(e)); setStep(-1); }
    finally { clearInterval(t); setBusy(false); }
  }
  const onFile = (f?: File | null) => {
    if (!f) return;
    if (!ack) { setErr(U("ack")); return; }
    run(() => analyzeFile(f, lang, cloud));
  };

  async function sendQ(question: string) {
    if (!report || !question.trim()) return;
    setQ("");
    try {
      const a = await askApi(report.id, question, lang, aiExplain);
      setMsgs(m => [{ q: question, a }, ...m]);
    } catch (e) { setErr(e instanceof Error ? e.message : String(e)); }
  }

  const pending = report?.labs.filter(l => l.needs_confirm) ?? [];
  const groups = useMemo(() => {
    const m = new Map<string, Lab[]>();
    report?.labs.forEach(l => m.set(l.category, [...(m.get(l.category) || []), l]));
    return [...m.entries()];
  }, [report]);
  const profiles = useMemo(() => [...new Set(["Me", ...vault.map(v => v.profile)])], [vault]);
  const steps = [["⌖", U("step_read")], ["☰", U("step_understand")], ["✓", U("step_verify")], ["⛁", U("step_retrieve")], ["✳", U("step_explain")]];

  const heroTone = report?.urgency === "today" ? "red" : report?.urgency === "routine" ? "green" : "amber";
  const waText = report ? encodeURIComponent([...report.tested, ...report.stands_out, ...report.pending].join(" ") + "\n\n" + U("disclaimer") + " · Spasht").slice(0, 3500) : "";

  return (
    <main>
      <header className="top">
        <div>
          <h1 className="brand">Spasht<span>.</span></h1>
          <p className="tag"><b>स्पष्ट · ಸ್ಪಷ್ಟ · தெளிவு</b> {U("tagline")}</p>
        </div>
        <div className="top-r">
          <select value={lang} onChange={e => setLang(e.target.value)} aria-label="Language">
            {Object.entries(ui?.languages || { en: "English" }).map(([k, v]) => <option key={k} value={k}>🌐 {v}</option>)}
          </select>
          <button className="ghost" onClick={() => setShowVault(true)}>🗂 {U("vault")} ({vault.length})</button>
          <button className="ghost" onClick={() => run(() => analyzeSample("04_thyroid_phone_photo.jpg", lang))}>● {U("demo")}</button>
        </div>
      </header>
      <p className="disc">⚕️ {U("disclaimer")} · {U("privacy_note")}</p>
      {waking && <p className="wake" role="status"><span className="spin" aria-hidden /> Waking up the reading engine. The first report after a quiet spell takes up to a minute; after that it is instant.</p>}
      {err && <p className="err" role="alert">⚠ {err}</p>}

      <div className="grid">
        {/* 1. Your report */}
        <section className="panel">
          <h2><span className="num">1</span>{U("your_report")}</h2>
          {report?.has_photo ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img className="preview" src={overlayUrl(report.id)} alt="Your photo, with read values boxed" />
          ) : (
            <div className="drop" role="button" tabIndex={0} aria-label={U("choose_file")} onClick={() => fileRef.current?.click()}
              onKeyDown={e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fileRef.current?.click(); } }}
              onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); onFile(e.dataTransfer.files[0]); }}>
              📄<br />{report ? report.file : U("empty_title")}
            </div>
          )}
          {report?.has_photo && <p className="muted">{U("box_legend")}</p>}
          <div className="row2">
            <button onClick={() => fileRef.current?.click()} disabled={busy}>⤒ {U("choose_file")}</button>
            <button onClick={() => camRef.current?.click()} disabled={busy}>📷 {U("take_photo")}</button>
          </div>
          <input ref={fileRef} type="file" hidden accept=".pdf,.png,.jpg,.jpeg,.webp,.txt" onChange={e => onFile(e.target.files?.[0])} />
          <input ref={camRef} type="file" hidden accept="image/*" capture="environment" onChange={e => onFile(e.target.files?.[0])} />
          <details>
            <summary>⌨ {U("type_values")} · {U("type_values_sub")}</summary>
            <textarea value={text} onChange={e => setText(e.target.value)} rows={4} placeholder={"Hemoglobin 9.8 g/dL 12-15\nTSH 6.2 µIU/mL 0.4-4.0"} />
            <button disabled={!text.trim() || busy || !ack} onClick={() => run(() => analyzeText(text, lang))}>{U("analyze")}</button>
          </details>
          <details>
            <summary>⚙ {U("more_options")}</summary>
            <label className="chk"><input type="checkbox" checked={cloud} onChange={e => setCloud(e.target.checked)} /> ☁ {U("cloud_ocr_label", { names: "Gemini" })}</label>
            <label className="chk"><input type="checkbox" checked={aiExplain} onChange={e => setAiExplain(e.target.checked)} /> ✨ {U("ai_toggle")}</label>
          </details>
          <p className="muted">{U("try_sample")}</p>
          <div className="pills">
            {samples.filter(s => SAMPLE_LABELS[s]).map(s => (
              <button key={s} className="pill" disabled={busy} onClick={() => run(() => analyzeSample(s, lang))}>{SAMPLE_LABELS[s]}</button>
            ))}
          </div>
          <label className="chk"><input type="checkbox" checked={ack} onChange={e => setAck(e.target.checked)} /> {U("ack")}</label>
        </section>

        {/* 2. Engine */}
        <section className="panel">
          <h2><span className="num">2</span>{U("engine")}</h2>
          <ol className="eng">
            {steps.map(([ic, t], i) => {
              const done = step > i || (!!report && !busy), active = busy && step === i;
              const sub = !report || busy ? "" : [
                U("sub_read", { n: report.labs.length, engines: report.ocr_readers.join(" + ") || report.source_kind }),
                U("sub_understand", { n: report.terms.length }),
                U("sub_verify", { n: report.safety.sentences_checked, k: report.safety.sentences_withheld }),
                U("sub_retrieve", { n: report.terms.length }),
                U("sub_explain", { lang: report.languages[lang] }),
              ][i];
              return (
                <li key={i} className={done ? "done" : active ? "active" : "idle"}>
                  <span className="ic">{ic}</span><div><b>{t}</b><small>{sub}</small></div>
                </li>
              );
            })}
          </ol>
        </section>

        {/* 3. Results */}
        <section className="panel res" ref={resRef} aria-live="polite">
          {!report ? (
            <div className="empty"><h3>{U("empty_title")}</h3><p>{U("empty_body")}</p></div>
          ) : (
            <>
              <div className="res-head">
                <div><h3>🧾 {U("lab_report")}</h3><p className="muted">{report.file}{report.report_date ? ` · ${report.report_date}` : ""}</p></div>
                <span className={`urg ${report.urgency}`}>{U(`urgency_${report.urgency}`)}</span>
              </div>
              <nav className="tabs">
                {([["report", U("tab_report") + (pending.length ? ` (${pending.length})` : "")], ["visual", U("tab_visualizer")],
                  ["ask", U("tab_ask")], ["share", U("tab_next")], ["safety", U("tab_scan")]] as [Tab, string][]).map(([k, label]) => (
                  <button key={k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{label}</button>
                ))}
              </nav>

              {tab === "report" && (
                <div>
                  <div className={`hero ${heroTone}`}>
                    {report.critical.length ? (<><h2>⚠ {report.critical[0]}</h2>{report.critical.slice(1).map((s, i) => <p key={i}>{s}</p>)}</>) : (
                      <>
                        <h2>{U("hero_in", { ok: report.counts.in_range + report.counts.near, n: report.labs.length })}
                          {report.counts.outside ? ` · ${U("hero_out", { k: report.counts.outside })}` : ""}
                          {pending.length ? ` · ${U("hero_confirm", { k: pending.length })}` : ""}</h2>
                        <div className="chips">
                          {(["in_range", "near", "outside", "confirm"] as const).filter(k => report.counts[k]).map(k => (
                            <span key={k} className="chip"><i style={{ background: STATE_COLOR[k] }} />{report.counts[k]} {U({ in_range: "chip_in", near: "chip_near", outside: "chip_out", confirm: "chip_confirm", critical: "chip_out" }[k])}</span>
                          ))}
                        </div>
                        {report.stands_out.filter(x => !x.trim().endsWith(":")).slice(0, 1).map((s, i) => <p key={i}>{s}</p>)}
                      </>
                    )}
                  </div>

                  {pending.length > 0 && (
                    <div className="confirm">
                      <h4>{U("confirm_title")}</h4>
                      <p className="muted">{U("confirm_intro")}</p>
                      {pending.map(l => (
                        <div key={l.index} className="ccard">
                          <div>
                            <b>{l.name}</b>
                            {l.confirm_reasons.filter(r => !(r === "low_image_quality" && report.low_quality)).map(r => (
                              <p key={r} className="warn">⚠ {U(`reason_${r}`, { other: l.other_readings.join(" / ") })}</p>
                            ))}
                            <input value={fixes[l.index] ?? l.value_text} onChange={e => setFixes(f => ({ ...f, [l.index]: e.target.value }))} aria-label={l.name} />
                            <span className="muted"> {l.unit}</span>
                          </div>
                          {/* eslint-disable-next-line @next/next/no-img-element */}
                          {l.has_crop && <img src={cropUrl(report.id, l.index)} alt={U("found_on_report")} />}
                        </div>
                      ))}
                      <button className="primary" onClick={() => run(() => confirmApi(report.id, fixes, null, lang))}>{U("confirm")}</button>
                    </div>
                  )}

                  <div className="two">
                    <div className="card">
                      <h4>👤 {U("patient_summary")}</h4>
                      <dl>
                        <dt>{U("f_patient")}</dt><dd>{report.pii_masked ? U("hidden_private") : U("not_on_report")}</dd>
                        <dt>{U("f_age")}</dt><dd>{report.subject.age ?? U("not_on_report")}</dd>
                        <dt>{U("f_sex")}</dt><dd>{report.subject.sex ? U(report.subject.sex) : U("not_on_report")}</dd>
                        <dt>{U("f_date")}</dt><dd>{report.report_date ?? U("not_on_report")}</dd>
                        <dt>{U("f_read_by")}</dt><dd>{report.ocr_readers.join(" + ") || report.source_kind}</dd>
                      </dl>
                    </div>
                    <div className="card">
                      <h4>📊 {U("key_findings")}</h4>
                      {report.stands_out.filter(x => !x.trim().endsWith(":")).slice(0, 4).map((s, i) => <p key={i} className="find">• {s}</p>)}
                      {report.insights.slice(0, 2).map((x, i) => <p key={`i${i}`} className="find">💡 {x.text}</p>)}
                      {report.pending.map((s, i) => <p key={`p${i}`} className="find">⏳ {s}</p>)}
                    </div>
                  </div>

                  <h4>{U("all_values")}</h4>
                  <div className="tblwrap"><table className="labs">
                    <thead><tr><th>{U("col_test")}</th><th>{U("col_value")}</th><th /><th>{U("col_range")}</th><th>{U("col_flag")}</th></tr></thead>
                    <tbody>
                      {report.labs.map(l => (
                        <tr key={l.index}>
                          <td title={l.loinc ? `LOINC ${l.loinc}` : ""}>{l.name}</td>
                          <td className="v">{l.needs_confirm ? "—" : l.value_text} <small>{l.unit}</small></td>
                          <td className="bar"><RangeBar lab={l} /></td>
                          <td className="muted">{l.range_display}{l.general_range ? " *" : ""}</td>
                          <td style={{ color: STATE_COLOR[l.state] }}>{l.needs_confirm ? U("chip_confirm") : l.state === "near" ? U("chip_near") : l.flag_word}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table></div>
                </div>
              )}

              {tab === "visual" && (
                <div className="vgrid">
                  {groups.map(([cat, labs]) => (
                    <div key={cat} className="card">
                      <h4>{ui?.categories[cat] ?? cat}</h4>
                      {labs.map(l => {
                        const pts = series(vault, profile, l.test_id, l.unit);
                        return (
                          <div key={l.index} className="vrow">
                            <div className="vtop"><span>{l.name}</span><b style={{ color: STATE_COLOR[l.state] }}>{l.needs_confirm ? "—" : `${l.value_text} ${l.unit}`}</b></div>
                            <RangeBar lab={l} big />
                            <small className="muted">{l.range_display} · {l.flag_word}</small>
                            {pts.length >= 2 && <div className="trend"><small className="muted">{U("timeline")} · {profile}</small><Sparkline points={pts} /></div>}
                          </div>
                        );
                      })}
                    </div>
                  ))}
                </div>
              )}

              {tab === "ask" && (
                <div>
                  <form className="askbar" onSubmit={e => { e.preventDefault(); sendQ(q); }}>
                    <input value={q} onChange={e => setQ(e.target.value)} placeholder={U("ask_placeholder")} />
                    <button className="primary" type="submit">↑</button>
                  </form>
                  <div className="pills sugg">{report.suggestions.map(s => <button key={s} className="pill" onClick={() => sendQ(s)}>{s}</button>)}</div>
                  {msgs.map((m, i) => (
                    <div key={i} className="qa">
                      <p className="me">{m.q}</p>
                      <div className="bot">
                        {m.a.text && <p>{m.a.text}</p>}
                        {m.a.bullets.length > 0 && <ul>{m.a.bullets.map((b, j) => <li key={j}>{b}</li>)}</ul>}
                        {m.a.quote && <blockquote>{m.a.quote}</blockquote>}
                        {m.a.definition && <div className="card"><b>{m.a.definition.title}</b><p>{m.a.definition.text}</p><small><a href={m.a.definition.source_url} target="_blank" rel="noreferrer">{m.a.definition.source_name}</a></small></div>}
                        {m.a.explanation && <div className="ai"><b>✨ {U("ai_label")}</b><p>{m.a.explanation}</p><small>{U("ai_note")}</small></div>}
                        <small className="muted">gate: {m.a.gate}</small>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {tab === "share" && (
                <div className="two">
                  <div>
                    {report.ask_doctor.length > 0 && <><h4>{U("ask_doctor")}</h4><ul>{report.ask_doctor.map((s, i) => <li key={i}>{s}</li>)}</ul></>}
                    <div className="col">
                      <a className="btn primary" href={`https://wa.me/?text=${waText}`} target="_blank" rel="noreferrer">💬 WhatsApp</a>
                      <a className="btn" href={pdfUrl(report.id, lang)}>📄 {U("doctor_pdf")}</a>
                      <a className="btn" href={cardUrl(report.id, lang)} download={`spasht_${lang}.png`}>🖼 {U("share_card")}</a>
                    </div>
                    <div className="card">
                      <h4>🗂 {U("save_vault")}</h4>
                      <label>{U("profile")} <input list="profiles" value={profile} onChange={e => setProfile(e.target.value || "Me")} /></label>
                      <datalist id="profiles">{profiles.map(p => <option key={p} value={p} />)}</datalist>
                      <button className="primary" onClick={() => setVault(saveToVault(report, profile))}>{U("save_vault")}</button>
                      <p className="muted">{U("vault_note")}</p>
                    </div>
                  </div>
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img className="cardimg" src={cardUrl(report.id, lang)} alt={U("share_card")} />
                </div>
              )}

              {tab === "safety" && (
                <div>
                  <p><b>{report.safety.sentences_checked}</b> sentences checked · <b>{report.safety.sentences_withheld}</b> withheld · <b>{report.pii_masked}</b> personal details masked · read by <b>{report.ocr_readers.join(" + ") || report.source_kind}</b></p>
                  <ul className="log">{[...report.safety.log].reverse().map((e, i) => <li key={i}><b className={`g-${e.action}`}>{e.gate.toUpperCase()} · {e.action}</b> {e.detail}</li>)}</ul>
                </div>
              )}
            </>
          )}
        </section>
      </div>

      {showVault && (
        <div className="drawer" role="dialog" aria-label={U("vault")}>
          <div className="drawer-in">
            <div className="res-head"><h3>🗂 {U("vault")}</h3><button className="ghost" onClick={() => setShowVault(false)}>✕</button></div>
            <p className="muted">{U("vault_note")}</p>
            {vault.length === 0 && <p>{U("history_empty")}</p>}
            {profiles.map(p => {
              const items = vault.filter(v => v.profile === p);
              return items.length ? (
                <div key={p} className="card">
                  <h4>{p}</h4>
                  {items.map(v => (
                    <div key={v.key} className="vitem">
                      <span>{v.report_date_label || v.saved_at.slice(0, 10)} · {v.file} · <b className={`urg ${v.urgency}`}>{U(`urgency_${v.urgency}`)}</b></span>
                      <button className="ghost" onClick={() => setVault(removeFromVault(v.key))}>🗑</button>
                    </div>
                  ))}
                </div>
              ) : null;
            })}
            <div className="row2">
              <button onClick={() => {
                const blob = new Blob([exportVault()], { type: "application/json" });
                const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "spasht_vault.json"; a.click();
              }}>⤓ Export</button>
              <button onClick={() => importRef.current?.click()}>⤒ Import</button>
              <input ref={importRef} type="file" hidden accept="application/json" onChange={async e => {
                const f = e.target.files?.[0]; if (!f) return;
                try { setVault(importVault(await f.text())); } catch { setErr("Not a Spasht vault file"); }
              }} />
            </div>
          </div>
        </div>
      )}
      <About />
      <footer>
        Spasht {report?.spasht_version ?? ""} · No model ever writes a number ·{" "}
        <a href="https://github.com/Dattuchamp04/Spasht" rel="noopener">Open source (MIT)</a> · Built in India by{" "}
        <a href="https://www.linkedin.com/in/sridatta-khoday-32b41930a" rel="noopener">Sridatta Khoday</a>
      </footer>
    </main>
  );
}
