import { ReactNode } from "react";

export function SiteChrome({ children }: { children: ReactNode }) {
  return <div className="shell">
    <header className="nav"><a className="brand" href="/">Care<span className="brand-mark">Audit</span></a><nav className="nav-links" aria-label="Primary"><a href="/audit">Audit</a><a href="/prices">Price lookup</a><a href="/how-it-works">How it works</a><a href="/about">About &amp; privacy</a></nav></header>
    {children}
    <footer className="footer"><span>CareAudit helps prepare questions, not determine what you owe.</span><span>Paste redacted itemized text only.</span></footer>
  </div>;
}
