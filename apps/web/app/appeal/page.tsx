"use client";

import { useState } from "react";

const drafts = {
  Friendly: "Hello, I am writing to ask for help understanding two identical office-visit charges on my statement. Could you please confirm whether they represent separate services and send an itemized explanation? Thank you for your time.",
  Firm: "I am requesting a written review of two identical office-visit charges on my statement. Please provide an itemized explanation of each line and correct any duplicate charge, if applicable.",
};

export default function AppealPage() {
  const [tone, setTone] = useState<keyof typeof drafts>("Friendly");
  const [text, setText] = useState(drafts.Friendly);
  function changeTone(next: keyof typeof drafts) { setTone(next); setText(drafts[next]); }
  return <div className="shell"><header className="nav"><a className="brand" href="/">Care<span className="brand-mark">Audit</span></a><nav className="nav-links" aria-label="Primary"><a href="/audit">Audit</a><a href="/prices">Price lookup</a></nav></header><main className="content letter-page"><p className="eyebrow">Appeal letter</p><h1 className="workspace-title">Make the next call easier.</h1><p className="lede">Edit this sample before using it. CareAudit suggests questions; it does not determine what you owe.</p><div className="tone-row" role="group" aria-label="Letter tone">{(Object.keys(drafts) as Array<keyof typeof drafts>).map(option => <button className={`tone ${tone === option ? "selected" : ""}`} key={option} onClick={() => changeTone(option)}>{option}</button>)}</div><textarea aria-label="Appeal letter text" className="letter" value={text} onChange={event => setText(event.target.value)} /><section className="citation-strip"><strong>Evidence included</strong><span>Bill lines 1–2 · code <code>99214</code></span><span>Review request only; no finding is a determination of liability.</span></section><button className="button" onClick={() => window.print()}>Print or save PDF</button></main></div>;
}
