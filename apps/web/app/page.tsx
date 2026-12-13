import { SiteChrome } from "./components/SiteChrome";

export default function Home() {
  return <SiteChrome>
    <main className="content">
      <section className="hero">
        <div><p className="eyebrow">A second look, on your side</p><h1>Turn a confusing bill into better questions.</h1><p className="lede">Paste a redacted itemized bill, confirm every extracted line, then check CMS rules and available published hospital prices with source evidence.</p><div className="actions"><a className="button" href="/audit">Start a redacted audit</a><a className="button secondary" href="/about">What it can&apos;t decide</a></div></div>
        <aside className="paper" aria-label="Example annotated bill"><div className="paper-head"><span>ITEMIZED STATEMENT</span><span>Sample only</span></div><h2>Your care, reviewed carefully.</h2><div className="bill-line"><span>99214</span><span>Office visit</span><strong>$185</strong></div><div className="bill-line flagged"><span>99214</span><span>Office visit</span><strong>$185</strong></div><p className="margin-note">Worth asking about: this looks like a duplicate line on the same date.</p><div className="bill-line"><span>71046</span><span>Chest X-ray</span><strong>$500</strong></div></aside>
      </section>
      <section className="promise-grid" aria-label="How CareAudit helps"><article className="promise"><h2>Plain English first</h2><p>See what each bill line means and what looks worth asking about—not a verdict about what you owe.</p></article><article className="promise"><h2>Show the evidence</h2><p>Every finding displays its bill-line, public hospital-record, or CMS-edit citation.</p></article><article className="promise"><h2>Keep control</h2><p>Correct extracted lines before any audit. Your pasted bill text is not retained.</p></article></section>
      <section className="limits"><h2>A careful tool, not a final answer.</h2><p>CareAudit is not medical, legal, or financial advice. It cannot decide medical necessity, interpret your insurance contract, or prove you do not owe a charge. Redact names, dates of birth, addresses, and account or member numbers before pasting any bill.</p></section>
    </main>
  </SiteChrome>;
}

