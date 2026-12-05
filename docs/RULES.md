# Audit rules and agent flow

CareAudit flags questions backed by retrievable evidence; it does not declare an error, determine medical necessity, or calculate what a person owes.

## Rules

- Duplicate line items: same code, date, and modifiers; cited to the confirmed redacted bill.
- CMS NCCI PTP: same-date code pair with current effective/deletion dates and modifier-indicator handling; cited to the CMS source TXT row.
- Published price comparison: bill charge exceeds a hospital-published cash, gross, or negotiated record; cited to the MRF row.
- Code quality: code absent from currently ingested public records; cited to the bill line.
- E/M: informational-only question for an unmodified `99xxx` code. It never asserts an incorrect level.

## Confirmation and citation gate

The LangGraph run pauses after extraction. It will not enter code verification without `confirmed=true`. Before a draft is returned, every finding citation is resolved to either its bill line or its stored NCCI/price row. Unresolvable findings are removed rather than presented.
