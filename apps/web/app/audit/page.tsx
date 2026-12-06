"use client";

import { useState } from "react";

const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
type LineItem = { line_number: number; code: string; modifiers: string[]; units: string; charge: string | null; service_date: string | null; description: string | null };
type Citation = { document: string; locator: string; quote: string; matched_value: string };
type Finding = { finding_type: string; explanation: string; citations: Citation[]; affected_line_numbers: number[] };
type AuditResponse = { audit_id: string; bill: { line_items: LineItem[] } };

function errorMessage(response: Response, fallback: string) {
  return response.json().then((body: { detail?: string }) => body.detail ?? fallback).catch(() => fallback);
}

function billText(lines: LineItem[]) {
  let previousDate = "";
  return lines.map((line) => {
    const date = line.service_date ?? "";
    const dateLine = date && date !== previousDate ? `${date}\n` : "";
    previousDate = date;
    return `${dateLine}${line.code} ${line.modifiers.join(" ")} ${line.units} $${line.charge ?? "0.00"} ${line.description ?? ""}`.replace(/  +/g, " ").trim();
  }).join("\n");
}

export default function AuditPage() {
  const [stage, setStage] = useState<"intake" | "review" | "running" | "done">("intake");
  const [redactedText, setRedactedText] = useState("");
  const [lines, setLines] = useState<LineItem[]>([]);
  const [findings, setFindings] = useState<Finding[]>([]);
  const [message, setMessage] = useState("Paste a redacted itemized bill to begin.");
  const [error, setError] = useState("");
  const [acknowledged, setAcknowledged] = useState(false);
  const [demoMode, setDemoMode] = useState(false);

  function updateLine(index: number, field: keyof LineItem, value: string) {
    setLines((current) => current.map((line, lineIndex) => lineIndex === index ? {
      ...line, [field]: field === "modifiers" ? value.split(/\s+/).filter(Boolean) : value || null,
    } : line));
  }

  async function reviewLines() {
    if (!redactedText.trim()) { setError("Paste at least one redacted itemized billing line first."); return; }
    setError(""); setMessage("Reading the redacted billing lines…");
    try {
      const response = await fetch(`${apiUrl}/audits`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ redacted_text: redactedText, acknowledged_third_party_processing: acknowledged }) });
      if (!response.ok) throw new Error(await errorMessage(response, "We could not read that bill."));
      const created = await response.json() as AuditResponse;
      setLines(created.bill.line_items); setStage("review"); setMessage("Review and correct these lines before running the audit.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "The audit service is unavailable. Please try again."); }
  }

  async function runAudit() {
    setStage("running"); setFindings([]); setError(""); setDemoMode(!acknowledged); setMessage("Starting your audit…");
    try {
      const created = await fetch(`${apiUrl}/audits`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ redacted_text: billText(lines), acknowledged_third_party_processing: acknowledged }) });
      if (!created.ok) throw new Error(await errorMessage(created, "We could not start the audit."));
      const { audit_id: auditId } = await created.json() as AuditResponse;
      const response = await fetch(`${apiUrl}/audits/${auditId}/confirm`, { method: "POST" });
      if (!response.ok || !response.body) throw new Error(await errorMessage(response, "We could not run the audit."));
      const reader = response.body.getReader(); const decoder = new TextDecoder(); let buffer = "";
      while (true) {
        const { done, value } = await reader.read(); if (done) break;
        buffer += decoder.decode(value, { stream: true }); const events = buffer.split("\n\n"); buffer = events.pop() ?? "";
        for (const event of events) {
          const type = event.match(/^event: (.+)$/m)?.[1]; const data = event.match(/^data: (.+)$/m)?.[1]; if (!data) continue;
          const payload = JSON.parse(data) as { stage?: string; finding?: Finding; reason?: string };
          if (type === "finding" && payload.finding) setFindings((current) => [...current, payload.finding!]);
          if (type === "demo_mode") { setDemoMode(true); setMessage(payload.reason ?? "Demo mode: no third-party AI was used."); }
          if (payload.stage && payload.stage !== "done") setMessage(`${payload.stage[0].toUpperCase()}${payload.stage.slice(1)} your confirmed lines…`);
        }
      }
      setStage("done"); setMessage("Audit complete. Review each source before contacting a provider.");
    } catch (reason) { setStage("review"); setError(reason instanceof Error ? reason.message : "The audit service is unavailable. Please try again."); }
  }

  function startAppeal() { sessionStorage.setItem("careaudit-appeal", JSON.stringify({ findings })); window.location.assign("/appeal"); }

  return <div className="shell"><header className="nav"><a className="brand" href="/">Care<span className="brand-mark">Audit</span></a><nav className="nav-links" aria-label="Primary"><a href="/how-it-works">How it works</a><a href="/prices">Price lookup</a><a href="/about">About &amp; privacy</a></nav></header>
    <main className="content workspace"><section><p className="eyebrow">{stage === "intake" ? "Start an audit" : stage === "review" ? "Confirm extracted lines" : stage === "done" ? "Audit complete" : "Audit in progress"}</p><h1 className="workspace-title">Ask better questions about a bill.</h1>
      {stage === "intake" && <><p className="lede">Paste a redacted itemized bill. Remove names, birth dates, addresses, account numbers, member IDs, and other personal information first.</p><label className="intake-label" htmlFor="bill-text">Redacted itemized bill<textarea id="bill-text" value={redactedText} onChange={(event) => setRedactedText(event.target.value)} placeholder={"01/01/2026\n99214 1 $185.00 Office visit\n71046 1 $500.00 Chest X-ray"} /></label><p className="source-note">File and photo uploads are not supported yet. Pasting redacted text keeps this version privacy-focused and avoids unreviewed OCR errors.</p><label className="consent"><input type="checkbox" checked={acknowledged} onChange={(event) => setAcknowledged(event.target.checked)} /> I understand that, if available, live AI explanations may send normalized billing fields (not my raw bill text) to Gemini or Groq. Leaving this unchecked keeps the audit in demo mode.</label><button className="button" onClick={reviewLines}>Review extracted lines</button></>}
      {stage !== "intake" && <><p className="lede">{stage === "review" ? "Correct anything that was read incorrectly. You control the lines used for the audit." : message}</p><div className="bill-sheet"><div className="paper-head"><span>CONFIRMED ITEMIZED LINES</span><span>{lines.length} line{lines.length === 1 ? "" : "s"}</span></div>{lines.map((line, index) => <div className="review-line" key={`${line.line_number}-${index}`}><label>Code<input aria-label={`Line ${index + 1} code`} value={line.code} onChange={(event) => updateLine(index, "code", event.target.value.toUpperCase())} disabled={stage !== "review"} /></label><label>Service date<input aria-label={`Line ${index + 1} service date`} type="date" value={line.service_date ?? ""} onChange={(event) => updateLine(index, "service_date", event.target.value)} disabled={stage !== "review"} /></label><label>Modifiers<input aria-label={`Line ${index + 1} modifiers`} value={line.modifiers.join(" ")} onChange={(event) => updateLine(index, "modifiers", event.target.value.toUpperCase())} disabled={stage !== "review"} /></label><label>Units<input aria-label={`Line ${index + 1} units`} value={line.units} onChange={(event) => updateLine(index, "units", event.target.value)} disabled={stage !== "review"} /></label><label>Charge<input aria-label={`Line ${index + 1} charge`} value={line.charge ?? ""} onChange={(event) => updateLine(index, "charge", event.target.value)} disabled={stage !== "review"} /></label><label className="line-description">Description<input aria-label={`Line ${index + 1} description`} value={line.description ?? ""} onChange={(event) => updateLine(index, "description", event.target.value)} disabled={stage !== "review"} /></label></div>)}</div>{stage === "review" && <button className="button" onClick={runAudit}>Confirm lines and run audit</button>}{stage === "running" && <p className="status-message" role="status">{message}</p>}{stage === "done" && <><p className="status-message" role="status">{message}</p>{demoMode && <p className="demo-note">Demo mode: no third-party AI provider received your bill text.</p>}<button className="button secondary" onClick={startAppeal}>Create a question letter</button></>}</>}
      {error && <p className="error-message" role="alert">{error}</p>}</section>
    <aside className="findings-panel" aria-live="polite"><p className="eyebrow">Audit notes</p>{findings.length ? findings.map((finding, index) => <article className="finding-card" key={`${finding.finding_type}-${index}`}><span className="finding-kind">{finding.finding_type.replaceAll("_", " ")}</span><h2>Worth asking about</h2><p>{finding.explanation}</p><div className="citation-list">{finding.citations.map((citation, citationIndex) => <details key={`${citation.locator}-${citationIndex}`}><summary>{citation.document} · {citation.locator}</summary><p>{citation.quote}</p><small>Matched: {citation.matched_value}</small></details>)}</div></article>) : <div className="empty-note"><h2>{stage === "intake" ? "Ready when you are" : "Waiting for findings"}</h2><p>{stage === "intake" ? "Your findings and their source evidence will appear here after you confirm your lines." : "Findings and evidence will appear here as the audit runs."}</p></div>}</aside>
    </main></div>;
}
