"use client";

import { useState } from "react";

const sampleLines = [
  { code: "99214", label: "Office visit", amount: "$185.00" },
  { code: "99214", label: "Office visit", amount: "$185.00" },
  { code: "71046", label: "Chest X-ray", amount: "$500.00" },
];

export default function AuditPage() {
  const [confirmed, setConfirmed] = useState(false);
  return <div className="shell"><header className="nav"><a className="brand" href="/">Care<span className="brand-mark">Audit</span></a><nav className="nav-links" aria-label="Primary"><a href="/prices">Price lookup</a><a href="/about">About &amp; privacy</a></nav></header>
    <main className="content workspace"><section><p className="eyebrow">Step {confirmed ? "2" : "1"} of 2</p><h1 className="workspace-title">{confirmed ? "Questions worth asking" : "Check the lines we found"}</h1><p className="lede">{confirmed ? "These are questions supported by your bill and public records—not determinations of what you owe." : "Confirm or correct this sample before CareAudit checks it. Try a real bill only after redacting personal information."}</p>
      <div className="bill-sheet"><div className="paper-head"><span>ITEMIZED STATEMENT</span><span>Sample bill</span></div>{sampleLines.map((line, index) => <div className={`editable-line ${confirmed && index === 1 ? "highlight" : ""}`} key={`${line.code}-${index}`}><code>{line.code}</code><span>{line.label}</span><strong>{line.amount}</strong></div>)}<p className="source-note">You remain in control: nothing is sent to a live AI provider until you explicitly acknowledge third-party processing.</p></div>
      {!confirmed && <button className="button" onClick={() => setConfirmed(true)}>Confirm these lines</button>}
    </section>
    <aside className="findings-panel" aria-live="polite"><p className="eyebrow">Audit notes</p>{confirmed ? <><article className="finding-card"><span className="finding-kind">Possible duplicate</span><h2>Two identical office-visit lines</h2><p>Both lines use code <code>99214</code> on the same statement. Ask the billing office whether they represent separate services.</p><a href="#evidence">View bill evidence</a></article><article className="finding-card calm"><span className="finding-kind">Next step</span><h2>Draft a billing question</h2><p>Turn these notes into a polite letter with citations and a clear request for review.</p><a href="/appeal">Open appeal draft</a></article></> : <div className="empty-note"><h2>Waiting for confirmation</h2><p>Findings and evidence will appear here as the audit runs.</p></div>}</aside>
    </main></div>;
}
