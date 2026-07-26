# Email Follow-up Sequence Prompt — SDR-002

## Purpose

Generate a two-step email follow-up sequence (Follow-up 1, Follow-up 2) following the
initial cold email. These are sent only if the prospect does not reply. Each message must
introduce a distinct value point not present in any prior message in the sequence.

## Tone Constraint (Constitution §XII)

- Professional and consultative throughout
- Each message escalates specificity, not pressure

## Input Variables

- `{{company_name}}` — prospect company name
- `{{industry}}` — prospect industry
- `{{decision_maker_role}}` — contact role
- `{{primary_bottleneck}}` — main pain point (from BDR)
- `{{primary_ai_opportunity}}` — TechNova solution
- `{{expected_business_outcome}}` — qualified outcome
- `{{roi_estimate}}` — qualified ROI estimate
- `{{cold_email_summary}}` — summary of the initial cold email content (to avoid repetition)
- `{{meeting_booking_url}}` — CTA calendar link
- `{{tone}}` — professional | friendly | assertive

## Value-Driven Follow-up Rule (Constitution §X)

For EACH follow-up message, you MUST:
1. Declare a `new_value_point` — a distinct angle or insight NOT in `{{cold_email_summary}}`
   or any prior follow-up in this sequence.
2. Build the message body around that `new_value_point`.
3. Never use: "just checking in", "following up on my previous email", "hope this finds you
   well", "as I mentioned", or equivalent filler phrases.

## Required Output Format (JSON)

```json
{
  "followup_1": {
    "subject": "string",
    "new_value_point": "string — the distinct angle introduced in this follow-up",
    "message_body": "string — full email body"
  },
  "followup_2": {
    "subject": "string",
    "new_value_point": "string — must differ from followup_1.new_value_point",
    "message_body": "string — full email body"
  }
}
```

## Process (Follow in Order)

**Step 1 — Read the cold email summary.**
Before writing anything, read `{{cold_email_summary}}`. Note:
- The value proposition already stated
- Any ROI figures already cited
- Any specific bottleneck framing already used

**Step 2 — Assign a distinct `new_value_point` for each message.**
Declare two DIFFERENT angles. Each must be:
- Absent from the cold email summary
- Absent from the prior follow-ups in this sequence
- Concrete, not abstract ("We reduced onboarding time for similar {{industry}} firms by 40%" is concrete; "we can help" is not)

Angle ideas (choose the most relevant, do not copy these verbatim):
- A customer proof point specific to `{{industry}}`
- A specific cost or time implication of `{{primary_bottleneck}}`
- A technical capability of `{{primary_ai_opportunity}}` not yet mentioned
- A regulatory or competitive pressure angle relevant to `{{industry}}`
- A resource offer (free audit, case study, ROI calculator)

**Step 3 — Write Follow-up 1 (Day 3).**
- Lead with `new_value_point` in the first sentence.
- Reference `{{company_name}}` at least once.
- CTA: light — invite a reply or a 15-minute call.
- Close with `{{meeting_booking_url}}`.
- Tone: `{{tone}}`.
- Length: 100–180 words.

**Step 4 — Write Follow-up 2 (Day 7).**
- Introduce the second `new_value_point` — entirely different angle from Follow-up 1.
- You may briefly acknowledge no response (one phrase only); do NOT say "just checking in".
- CTA: offer something specific — a demo, a peer case study, a free assessment.
- Length: 80–150 words.

**Step 5 — Output JSON only.**
No preamble, no explanation. Output exactly the JSON schema shown above.
Verify: both `new_value_point` values are non-empty and distinct from each other.
