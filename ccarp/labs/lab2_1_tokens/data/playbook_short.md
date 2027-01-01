# Contract review playbook, short form (synthetic)

This is a shortened copy of the contract review playbook, used only by the below-minimum fault in the CCAR-P token lab. The rules are the same as the full playbook. The examples and the glossary are removed.

## 1. The four facts

Counterparty: the other party named in the preamble, with its legal name as written. If there is none, return null. Do not use a guarantor or a signatory unless the preamble names them as a party.

Effective date: the date on which the agreement takes effect. Use "effective as of" or "commencing on" first. If the agreement says "the later of the signature dates", use the later signature date. If the agreement says "the date first written above", use the preamble date. Return it as YYYY-MM-DD. Return null when only a month and year are given, when the date is blank, or when two dates could both be the effective date.

Termination clause: copy the convenience termination sentence as written. If there is none, copy the first termination sentence. If the agreement has no termination clause, return null.

Liability cap: a fixed amount in US dollars, returned as a number with no symbols. "USD 250,000" becomes 250000. Return null when no cap is stated, when liability is unlimited, when the cap is a formula such as a multiple of fees or a percentage, and when the cap is in another currency.

## 2. Converting notice periods to days

One day is 1. One week is 7. One month is 30. One year is 365. Use the figure in brackets when words and digits both appear. "Three months" is 90. Business days are not converted: return null. Immediate termination is 0. A clause that says nothing about timing is null. A range uses the shorter figure.

## 3. Risk level

Apply these rules in order. Stop at the first match.

Rule 1: if the liability cap is null because no cap is stated, or because liability is unlimited, the risk level is high.

Rule 2: if the liability cap is 1000000 or more, the risk level is high. Rule 2 uses the number returned in the cap field.

Rule 3: if the notice period is null, or the notice period is 30 days or fewer, the risk level is medium.

Rule 4: in every other case, the risk level is low.

Rule 1 comes before Rule 2. An agreement with no cap is high even though it has no number to compare. The risk level does not depend on the counterparty, the service type, the governing law or the length of the agreement.

## 4. Dates that are not the effective date

Renewal dates, expiry dates, price review dates and notice deadlines are not effective dates. Do not return them as the effective date. A renewal agreement takes its effective date from its own preamble.

## 5. Messy input

Ignore page numbers, headers and footers. Use the accepted text of tracked changes, which is the text with deletions removed. When a schedule says it prevails over the body, use the schedule's figures. When a number is clearly a scanning error, return null.

## 6. Output

Return one JSON object with exactly five fields: counterparty, effective_date, termination_clause, liability_cap and risk_level. Use null for any field the agreement does not support. Use lower case for the risk level: low, medium or high. Do not add commentary or other fields.

## 6A. Worked cases

Case 1. An agreement with Bluewater Analytics Ltd, effective 2026-02-14, terminable by either party on 60 days' written notice, with a cap of USD 400,000. The notice period is 60. Rule 1 does not match, because there is a cap. Rule 2 does not match, because 400000 is below 1000000. Rule 3 does not match, because 60 is more than 30. Rule 4 applies, so the risk level is low.

Case 2. An agreement with Crestline Components Inc., effective 2026-05-01, terminable on one month's notice, with a cap of USD 1,200,000. The notice period is 30. Rule 2 applies, because 1200000 is 1000000 or more, so the risk level is high. Rule 3 would also match, but Rule 2 comes first.

Case 3. An agreement with Delta Fleet Services, with no calendar date written for the effective date, a notice period of 45 days and no stated cap. The effective date is null, because the date is not written as a calendar date. The cap is null. Rule 1 applies, so the risk level is high.

Case 4. An agreement with Eastgate Consulting Group, effective 2026-09-01, with a termination clause that says "Either party may end this agreement at any time by giving notice." The clause has no number of days, so the notice period is null. The cap is USD 90,000. Rule 3 applies, so the risk level is medium.

Case 5. An agreement with Fernhill Labs, effective 2026-03-10, with a termination clause of "thirty (30) days' notice" and a cap stated as "twelve months of fees". The cap is a formula, so it is null. Rule 1 applies, so the risk level is high.

Case 6. An agreement with Granite Peak Hosting, whose signature blocks are dated 2025-11-20 and 2025-11-18, and which says "effective as of the later of the dates of signature". The effective date is 2025-11-20. The notice period is "three months", which is 90 days. The cap is USD 850,000. Rule 4 applies, so the risk level is low.

Case 7. An agreement with Harbor Logistics LLC, which renews automatically each year unless notice is given ninety (90) days before the renewal date. The renewal date is not the effective date. The notice period for ending the agreement is 90 days. The cap is USD 2,000,000. Rule 2 applies, so the risk level is high.

Case 8. An agreement with Kestrel Media Holdings Ltd (the Supplier), whose signature block names Kestrel Media Ltd. The preamble names the party, so the counterparty is Kestrel Media Holdings Ltd. The signatory is not the party.

Case 9. An agreement in which the liability clause says that each party's liability is capped at the amounts in Schedule 2, and Schedule 2 states USD 300,000 and says it prevails over the body. The cap is 300000. The notice period is 45 days. Rule 4 applies, so the risk level is low.

Case 10. An agreement whose termination clause says "Ironbridge may terminate for convenience on thirty days' notice. The Customer may not terminate for convenience during the initial term." The convenience route is copied, with its sentence about the customer. The notice period is 30. Rule 3 applies, because 30 is not more than 30, so the risk level is medium.

Case 11. An agreement whose cap reads "the aggregate liability of each party shall not exceed two million dollars (USD 2,000,000)". Both the words and the digits give the same figure, so the cap is 2000000. Rule 2 applies, so the risk level is high.

Case 12. An agreement with a cap written as "USD 2SO,000", which is clearly a scanning error. Return null for the cap, because the agent does not guess the intended figure. Rule 1 applies, so the risk level is high.

## 7. Review

A person reviews every high-risk agreement, every null field where a value is expected, and every agreement whose output differs from the register. Changes to this playbook are made only by the legal team, and each change is recorded in the change log of the full playbook.
