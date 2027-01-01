# Contract review playbook (synthetic)

This playbook is a synthetic example for the CCAR-P token lab. The company, the contracts and the numbers are invented. It is the reference document the review agent reads before every contract.

## 1. Purpose

The review agent reads one commercial services agreement at a time. For each agreement it extracts four facts, and it assigns one risk level. The facts feed the contract register, the renewal calendar and the monthly exposure report. The register is used by the finance team to decide which agreements need a second reviewer. The renewal calendar is used by the procurement team to give notice before automatic renewals take effect. The exposure report is read by the risk committee at the start of each month.

Accuracy matters more than speed. A wrong date can cause a missed renewal. A wrong liability figure can hide an exposure. A wrong risk level can send a high-risk agreement to a single reviewer. When the agreement does not state a fact, the agent must say so by returning null. It must never guess, estimate or copy a value from another part of the file.

## 2. Scope

The playbook covers agreements for services, software subscriptions, equipment leases and consulting work. It does not cover employment contracts, real estate leases, or agreements under a foreign governing law that the legal team has excluded. If the document is not one of the covered types, the agent still extracts the four facts where they appear, and it assigns the risk level from section 6 in the usual way. It notes the type mismatch in no field, because the output schema has no place for notes.

## 3. The four facts

### 3.1 Counterparty

The counterparty is the other party to the agreement, the one that is not the company. Use the legal name as written in the preamble or the signature block. Keep punctuation and suffixes as written, for example "Northwind Supply Co." and "Harbor Logistics LLC". If the preamble names a party only by a trading name, use that trading name and say nothing more. If there is more than one counterparty, use the first one named in the preamble. If no counterparty is named at all, return null.

Do not use the name of a parent company, a guarantor or a signatory unless the preamble names that person or company as a party. A signatory signs for a party; the signatory is not the party.

### 3.2 Effective date

The effective date is the date on which the agreement takes effect. Look first for a phrase such as "effective as of", "commencing on" or "takes effect on". If the agreement says "the date of the last signature below" and the signatures are dated, use the later of the dated signatures. If the agreement says "the date first written above", use the date written in the preamble.

Return the date in ISO 8601 format, which is YYYY-MM-DD. Convert written dates. "1 March 2026" becomes 2026-03-01. "March 1, 2026" becomes 2026-03-01. Do not convert a date that is only a month and a year; return null and do not guess the day. If the agreement contains a blank date, such as "effective on ____", return null.

If the agreement has two dates that could be the effective date, and it does not say which one governs, return null. Do not choose the earlier date or the later date on your own judgement.

### 3.3 Termination clause

The termination clause is the sentence or short passage that states how either party may end the agreement before its term ends. Copy the clause as written, without summarising it. If the agreement has more than one termination route, such as termination for convenience and termination for breach, copy the convenience route first, because it is the one the renewal calendar needs.

If the agreement has no termination clause at all, return null. If the agreement has a clause that says it cannot be terminated for convenience, copy that sentence, because it is a termination term and the register needs it.

The notice period is part of the clause and is scored separately. Notice periods written in days, weeks, months or years are all valid. Convert them using section 4.

### 3.4 Liability cap

The liability cap is the maximum amount one party can be held liable for under the agreement. Return it as a number in US dollars, with no currency symbol and no thousands separators. "USD 250,000" becomes 250000. "$1.5 million" becomes 1500000.

If the agreement states no cap, return null. If the agreement says the liability is "unlimited", return null and keep the clause text in mind for the risk level, because an unlimited liability is a high-risk case under section 6. If the cap is a multiple of fees, such as "twelve months of fees paid", return null, because the number depends on the fees and the agent does not have them. If the cap applies to one party only, use that party's cap only when the agreement states it in one figure. If the cap is different for each party, return the larger figure and do not mention the other.

## 4. Converting notice periods to days

Use these conversions, and use them every time, so that the scoring of notice periods is consistent across agreements.

- One day is 1 day. "Thirty (30) days" is 30.
- One week is 7 days. "Two weeks" is 14.
- One month is 30 days. "One month's notice" is 30. "Three months" is 90.
- One year is 365 days. "One year's notice" is 365.
- When the agreement gives both words and digits, use the figure in the brackets, because the digits are the ones the parties checked.
- When the notice is given in business days, return null and set the risk level under section 6 as if there were no notice period.
- When the clause says "notice of not less than thirty days", use 30.
- When the clause gives a range, such as "between 30 and 60 days", use the shorter figure, because it is the earliest the other party can act.

If the termination clause has no notice period, for example "either party may terminate immediately on written notice", the notice period is 0. Write 0 when the clause says immediately, and null when the clause says nothing about timing at all.

## 5. Dates that cause trouble

Many agreements contain dates that are not the effective date. The renewal date, the expiry date, the date of a price review and the date by which notice must be given are all common. Do not return any of them as the effective date. Only the effective date goes in the effective date field.

A renewal date is the date on which an automatic renewal takes effect. It is not the effective date. An expiry date is the date on which the agreement stops. It is not the effective date either. If the agreement has a term such as "three years from the effective date", do not calculate the expiry and do not put it in any field.

If the agreement is a renewal of an earlier agreement, the effective date of the renewal is the date on which the renewal starts. If the renewal text says "this agreement replaces the agreement dated 2024-06-01", the effective date is the date in the renewal's own preamble, not the date in the replaced agreement.

## 6. Risk level

Assign exactly one risk level to each agreement: low, medium or high. Apply the rules below in order. Stop at the first rule that matches.

Rule 1: if the liability cap is null because the agreement states no cap, or because the agreement states unlimited liability, the risk level is high. An agreement with no cap is the largest exposure the company can carry, so it always goes to a second reviewer.

Rule 2: if the liability cap is 1000000 or more, the risk level is high. This rule uses the number you returned in the liability cap field, so it applies after the conversion in section 3.4.

Rule 3: if the notice period is null, or the notice period is 30 days or fewer, the risk level is medium. A short or unknown notice period limits the company's ability to plan a transition.

Rule 4: in every other case, the risk level is low.

Apply Rule 1 before Rule 2. An agreement with no cap is high even though it has no number to compare with the threshold. An agreement with a cap of 1000000 or more and a notice period of 10 days is high, because Rule 2 comes before Rule 3.

The risk level does not depend on the counterparty, the type of service, the governing law or the length of the agreement. The risk committee sets those separately, and the agent must not use them.

## 7. Worked examples

Example A. An agreement with Bluewater Analytics Ltd, effective 2026-02-14, terminable by either party on 60 days' written notice, with a cap of USD 400,000. The four facts are the counterparty, the date, the clause and 400000. The notice period is 60. Rule 1 does not match, because there is a cap. Rule 2 does not match, because 400000 is below 1000000. Rule 3 does not match, because 60 is more than 30. Rule 4 applies, so the risk level is low.

Example B. An agreement with Crestline Components Inc., effective 2026-05-01, terminable on one month's notice, with a cap of USD 1,200,000. The notice period is 30. Rule 1 does not match. Rule 2 applies, because 1200000 is 1000000 or more, so the risk level is high. Rule 3 would also match, but Rule 2 comes first.

Example C. An agreement with Delta Fleet Services, with an effective date of "the first day of the month following signature" and no date written. The date is not a calendar date, so return null. The notice period is 45 days. The cap is not stated, so return null. Rule 1 applies, because there is no cap, so the risk level is high.

Example D. An agreement with Eastgate Consulting Group, effective 2026-09-01, with a termination clause that says "Either party may end this agreement at any time by giving notice." There is no number of days, so the notice period is null. The cap is USD 90,000. Rule 1 does not match. Rule 2 does not match. Rule 3 applies, because the notice period is null, so the risk level is medium.

Example E. An agreement with Fernhill Labs, effective 2026-03-10, with a termination clause of "thirty (30) days' notice" and a cap of "twelve months of fees". The cap depends on fees, so it is null. Rule 1 applies, because there is no cap, so the risk level is high.

Example F. An agreement with Granite Peak Hosting, whose preamble is dated 2025-11-03, whose signature blocks are dated 2025-11-20 and 2025-11-18, and which says "effective as of the later of the dates of signature". The later of the two signature dates is 2025-11-20, so the effective date is 2025-11-20. The notice period is "three months", which is 90 days. The cap is USD 850,000. Rule 1 does not match. Rule 2 does not match, because 850000 is below 1000000. Rule 3 does not match, because 90 is more than 30. Rule 4 applies, so the risk level is low.

Example G. An agreement with Harbor Logistics LLC, which says that it "renews automatically for successive one-year terms unless either party gives notice at least ninety (90) days before the renewal date". The renewal date is not the effective date, so the effective date comes from the preamble, which reads "effective 2024-07-01". The notice period for ending the agreement is 90 days, because the sentence gives the notice needed before renewal. The cap is USD 2,000,000. Rule 2 applies, so the risk level is high.

Example H. An agreement with Ironbridge Systems, with a termination clause that says "Ironbridge may terminate for convenience on thirty days' notice. The Customer may not terminate for convenience during the initial term." The convenience route is the one to copy into the termination clause field, and the sentence about the customer is copied with it, because the register needs both. The notice period is 30, taken from the route the calendar needs. The cap is USD 60,000. Rule 3 applies, because 30 is not more than 30, so the risk level is medium.

Example I. An agreement with Juniper Field Services, with a liability clause that says "each party's aggregate liability shall not exceed the amounts set out in Schedule 2". Schedule 2 states a cap of USD 300,000 for each party, and it says that the schedule prevails over the body of the agreement. The cap is 300000, taken from the schedule. The notice period is 45 days. Rule 4 applies, so the risk level is low.

Example J. An agreement with Kestrel Media, with a preamble that names "Kestrel Media Holdings Ltd (the Supplier)" and a signature block for "Kestrel Media Ltd". The preamble is the legal statement of the party, so the counterparty is "Kestrel Media Holdings Ltd", even though the signature block differs. The signatory is not the party.

## 8. Handling messy input

Agreements arrive as plain text converted from PDF and Word files. Page numbers, headers and footers sometimes appear in the middle of a sentence. Ignore them. Repeated headers such as "Page 3 of 9" are not part of the agreement.

Some agreements have tables. A table of fees is not a cap. A table of notice periods by service may be the termination clause; if it is, copy the table row for the general notice period, and if there is no general row, return null.

Some agreements are scanned and the text has errors. Where a number is clearly a scanning error, such as "USD 2SO,000", return null. Do not guess the intended figure.

Some agreements have tracked changes in the text. Use the accepted text, which is the text without the deletions marked. If the deletions and the insertions are both shown, use the insertions, because they are the proposal the parties last agreed to.

Some agreements include a schedule that overrides the main body. If a schedule says "this schedule prevails over the agreement", use the schedule's figures for the four facts.

## 8B. Numbers, currency and identifiers

Amounts are read as they are written. A figure written with a comma as the decimal mark, such as "1,5 million", is read as 1.5 million only when the agreement is clearly from a jurisdiction that uses that mark. Otherwise return null and do not guess.

Currency matters for the liability cap. The register holds caps in US dollars. When the agreement states the cap in euros, pounds or another currency, return null and do not convert it. The finance team converts those caps by hand, using the rate on the effective date, and the agent has no rate.

Large figures may be written in words, such as "two hundred and fifty thousand dollars", "USD 250K" or "250k". Convert "250K" to 250000. Convert "two hundred and fifty thousand" to 250000. Convert "one million" to 1000000. Do not round. A figure such as "about one million" is not a fixed amount, so return null.

Agreement numbers and register identifiers are not facts in this playbook. If an agreement has a reference such as "Contract ID 4471-B", ignore it. The register assigns its own identifiers, and the agent must not copy the agreement's reference into any field.

Percentages are not amounts. A clause that limits liability to "five per cent of the fees" is a formula, so return null for the cap. A clause that sets a fixed fee and a separate percentage of that fee as a cap is also a formula, so return null.

When an agreement shows the same cap in two places with the same figure, that is one cap, and it is returned once. When the two places show different figures, the lower of the two is returned only if the agreement says the lower one governs. Otherwise return null, because the conflict must go to a reviewer.

## 8A. Glossary

Agreement: the written contract under review, including its schedules and any signed amendments that the agreement refers to.

Amendment: a later written change that names the agreement it changes. An amendment changes only the terms it names. When an amendment and the agreement disagree on a fact that the amendment names, use the amendment. When it is silent on a fact, use the agreement.

Automatic renewal: a renewal that takes effect without a new signature, unless a party gives notice before a set date. It is not a new agreement, and its renewal date is not the effective date.

Business day: a weekday that is not a public holiday in the governing jurisdiction. Notice periods counted in business days are not converted; see section 4.

Cap: the maximum amount of liability that the agreement sets. A cap is stated as a fixed amount or as a formula. Only fixed amounts are returned as numbers.

Counterparty: the other party to the agreement. Not the company, and not a guarantor unless the guarantor is named as a party in the preamble.

Effective date: the date on which the obligations start. Not the signature date, unless the agreement says so.

Governing law: the law that the agreement is read under. The agent does not use it in any field. The risk committee records it separately.

Notice: a written communication that starts a termination, a renewal decision or a price change. Notice is counted from the day it is given, unless the agreement says it is counted from the day it is received.

Schedule: a document attached to the agreement and named in it. A schedule can override the body of the agreement only when the agreement says so.

Termination for convenience: a right to end the agreement without a breach by the other party. Termination for breach is a separate route, and it is not copied into the notice period field unless no convenience route exists.

Tracked changes: edits marked in the text as deletions and insertions. See section 8 for which text to use.

## 9. Output

Return one JSON object with exactly five fields: counterparty, effective_date, termination_clause, liability_cap and risk_level. Do not add other fields. Do not add commentary. The output goes straight into the register, and an extra field breaks the import.

Use null for any field the agreement does not support. Use the exact enum values low, medium and high for the risk level, in lower case.

## 10. Review and escalation

The agent's output is reviewed by a person in three cases: the risk level is high, any field is null when the agreement looks like it should contain the value, or the agent's output differs from the last register entry for the same counterparty. The reviewer corrects the register, and the correction is logged. The agent is not told about the correction, because the playbook is the only instruction the agent uses, and the playbook changes only through the legal team.

Each quarter the legal team samples twenty agreements from the register and checks the four facts and the risk level by hand. If the error rate on any field is above five per cent, the legal team revises this playbook and records the change in the change log at the end of the document.

## 11. Change log

Version 1.0: the four facts, the risk rules and the conversions in section 4.
Version 1.1: added the handling of scanned text and tracked changes in section 8.
Version 1.2: clarified that Rule 1 comes before Rule 2 in section 6.

The playbook has no other version. Any other text in the register was written by a person and is outside the agent's scope.
