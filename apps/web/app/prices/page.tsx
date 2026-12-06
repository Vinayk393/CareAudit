"use client";

import { useState } from "react";

const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
type PriceRecord = { code: string; hospital: string; cash: string | null; gross: string | null; negotiated: string | null; source_file: string; source_row: number };

export default function PricesPage() {
  const [code, setCode] = useState("");
  const [hospital, setHospital] = useState("");
  const [records, setRecords] = useState<PriceRecord[] | null>(null);
  const [message, setMessage] = useState("");

  async function search() {
    if (!/^[A-Za-z0-9]{4,7}$/.test(code)) { setMessage("Enter a 4–7 character procedure code, such as 99214 or 71046."); return; }
    setMessage("Searching published records…"); setRecords(null);
    try {
      const params = new URLSearchParams({ code: code.toUpperCase() }); if (hospital.trim()) params.set("hospital", hospital.trim());
      const response = await fetch(`${apiUrl}/prices?${params}`);
      const body = await response.json() as { records?: PriceRecord[]; detail?: string };
      if (!response.ok) throw new Error(body.detail ?? "Published-price records are unavailable.");
      setRecords(body.records ?? []); setMessage("");
    } catch (error) { setMessage(error instanceof Error ? error.message : "Published-price records are unavailable."); }
  }

  return <div className="shell"><header className="nav"><a className="brand" href="/">Care<span className="brand-mark">Audit</span></a><nav className="nav-links" aria-label="Primary"><a href="/audit">Audit</a><a href="/how-it-works">How it works</a><a href="/about">About &amp; privacy</a></nav></header><main className="content"><p className="eyebrow">Published price lookup</p><h1 className="workspace-title">Compare a procedure to published records.</h1><p className="lede">This is a public-record comparison, not an estimate of your insurance responsibility. Results appear only when a cited hospital record is available.</p><div className="lookup"><label>Procedure code<input value={code} onChange={(event) => setCode(event.target.value.toUpperCase())} placeholder="99214" aria-label="Procedure code" /></label><label>Hospital (optional)<input value={hospital} onChange={(event) => setHospital(event.target.value)} placeholder="Hospital name" aria-label="Hospital" /></label><button className="button" onClick={search}>Search published records</button></div>{message && <p className="error-message" role="status">{message}</p>}{records && (records.length ? <section className="price-results" aria-live="polite">{records.map((record) => <article className="price-card" key={`${record.source_file}-${record.source_row}`}><p className="eyebrow">{record.hospital}</p><h2>Procedure <code>{record.code}</code></h2><dl><div><dt>Cash</dt><dd>{record.cash ? `$${record.cash}` : "Not published"}</dd></div><div><dt>Gross charge</dt><dd>{record.gross ? `$${record.gross}` : "Not published"}</dd></div><div><dt>Negotiated</dt><dd>{record.negotiated ? `$${record.negotiated}` : "Not published"}</dd></div></dl><small>Source: {record.source_file}, row {record.source_row}</small></article>)}</section> : <section className="empty-note"><h2>No matching published record yet</h2><p>CareAudit could not find a loaded, cited record for that code and hospital. This does not mean the procedure is incorrectly billed.</p></section>)}</main></div>;
}
