"use client";

import { useEffect, useState } from "react";

type Finding = { finding_type: string; explanation: string; citations: { document: string; locator: string }[] };

function draft(findings: Finding[], firm: boolean) {
  const questions = findings.map((finding) => `• ${finding.explanation}`).join("\n") || "• Please provide an itemized explanation of the charges on my statement.";
  return `${firm ? "I am requesting" : "Hello, I am writing to ask for"} help understanding these itemized-bill questions:\n\n${questions}\n\nPlease provide an itemized explanation and let me know whether any correction is appropriate. Thank you.`;
}

export default function AppealPage() {
  const [findings, setFindings] = useState<Finding[]>([]);
  const [tone, setTone] = useState<"Friendly" | "Firm">("Friendly");
  const [text, setText] = useState("");
  useEffect(() => {
    const saved = sessionStorage.getItem("careaudit-appeal");
    if (!saved) return;
    try { const parsed = JSON.parse(saved) as { findings?: Finding[] }; const next = parsed.findings ?? []; setFindings(next); setText(draft(next, false)); } catch { sessionStorage.removeItem("careaudit-appeal"); }
  }, []);
  function changeTone(next: "Friendly" | "Firm") { setTone(next); setText(draft(findings, next === "Firm")); }
  return <div className="shell"><header className="nav"><a className="brand" href="/">Care<span className="brand-mark">Audit</span></a><nav className="nav-links" aria-label="Primary"><a href="/audit">Audit</a><a href="/prices">Price lookup</a><a href="/about">About &amp; privacy</a></nav></header><main className="content letter-page"><p className="eyebrow">Question letter</p><h1 className="workspace-title">Make the next call easier.</h1><p className="lede">Edit this draft before using it. It asks for an explanation; it does not claim a billing error or determine what you owe.</p>{findings.length === 0 && <p className="empty-note">No audit findings were carried here. <a href="/audit">Run an audit first</a> to create a letter from your confirmed findings.</p>}<div className="tone-row" role="group" aria-label="Letter tone"><button className={`tone ${tone === "Friendly" ? "selected" : ""}`} onClick={() => changeTone("Friendly")}>Friendly</button><button className={`tone ${tone === "Firm" ? "selected" : ""}`} onClick={() => changeTone("Firm")}>Firm</button></div><textarea aria-label="Appeal letter text" className="letter" value={text} onChange={(event) => setText(event.target.value)} placeholder="Run an audit to create a draft based on your findings." /><section className="citation-strip"><strong>Evidence included</strong>{findings.length ? findings.flatMap((finding) => finding.citations).map((citation, index) => <span key={`${citation.locator}-${index}`}>{citation.document} · {citation.locator}</span>) : <span>No findings selected yet.</span>}<span>Review request only; no finding is a determination of liability.</span></section><button className="button" onClick={() => window.print()} disabled={!text}>Print or save PDF</button></main></div>;
}
