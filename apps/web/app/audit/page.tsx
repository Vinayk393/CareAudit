"use client";

import { useState } from "react";

const sampleBill = "01/01/2023\n99214 1 $185.00 Office visit\n99214 1 $185.00 Office visit\n71046 1 $500.00 Chest X-ray";
const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
type Finding = { finding_type: string; explanation: string; citations: unknown[] };

export default function AuditPage() {
  const [stage, setStage] = useState("ready");
  const [findings, setFindings] = useState<Finding[]>([]);
  const [message, setMessage] = useState("Confirm the sample lines to begin.");
  async function runAudit() {
    setStage("starting"); setFindings([]); setMessage("Starting the demo audit…");
    try {
      const created = await fetch(`${apiUrl}/audits`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ redacted_text: sampleBill }) });
      if (!created.ok) throw new Error();
      const { audit_id: auditId } = await created.json() as { audit_id: string };
      const response = await fetch(`${apiUrl}/audits/${auditId}/confirm`, { method: "POST" });
      if (!response.ok || !response.body) throw new Error();
      const reader = response.body.getReader(); const decoder = new TextDecoder(); let buffer = "";
      while (true) {
        const { done, value } = await reader.read(); if (done) break;
        buffer += decoder.decode(value, { stream: true }); const events = buffer.split("\n\n"); buffer = events.pop() ?? "";
        for (const event of events) {
          const type = event.match(/^event: (.+)$/m)?.[1]; const data = event.match(/^data: (.+)$/m)?.[1]; if (!data) continue;
          const payload = JSON.parse(data) as { stage?: string; finding?: Finding; reason?: string };
          if (type === "finding" && payload.finding) setFindings(current => [...current, payload.finding!]);
          if (type === "demo_mode") setMessage(payload.reason ?? "Running a canned demo audit.");
          if (payload.stage) setStage(payload.stage);
        }
      }
      setStage("done"); setMessage("Audit complete. Review the citations before contacting a provider.");
    } catch { setStage("error"); setMessage("The audit engine is waking up or unavailable. Please try again shortly."); }
  }
  return <div className="shell"><header className="nav"><a className="brand" href="/">Care<span className="brand-mark">Audit</span></a><nav className="nav-links" aria-label="Primary"><a href="/prices">Price lookup</a><a href="/about">About &amp; privacy</a></nav></header>
    <main className="content workspace"><section><p className="eyebrow">Sample audit · {stage}</p><h1 className="workspace-title">Check the lines we found</h1><p className="lede">This sample runs in demo mode. For a live AI audit, redaction and explicit third-party-processing acknowledgement are required.</p>
      <div className="bill-sheet"><div className="paper-head"><span>ITEMIZED STATEMENT</span><span>Sample bill</span></div><div className="editable-line"><code>99214</code><span>Office visit</span><strong>$185.00</strong></div><div className="editable-line highlight"><code>99214</code><span>Office visit</span><strong>$185.00</strong></div><div className="editable-line"><code>71046</code><span>Chest X-ray</span><strong>$500.00</strong></div><p className="source-note">No raw bill text is retained by this page.</p></div>
      <button className="button" disabled={stage === "starting" || stage === "extracting"} onClick={runAudit}>{stage === "ready" ? "Confirm and audit sample" : "Run sample again"}</button><p className="status-message" role="status">{message}</p>
    </section>
    <aside className="findings-panel" aria-live="polite"><p className="eyebrow">Audit notes</p>{findings.length ? findings.map((finding, index) => <article className="finding-card" key={`${finding.finding_type}-${index}`}><span className="finding-kind">{finding.finding_type.replaceAll("_", " ")}</span><h2>Worth asking about</h2><p>{finding.explanation}</p><small>{finding.citations.length} source citation{finding.citations.length === 1 ? "" : "s"}</small></article>) : <div className="empty-note"><h2>Waiting for confirmation</h2><p>Findings and evidence will appear here as the audit runs.</p></div>}</aside>
    </main></div>;
}
