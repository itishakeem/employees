# CRM Activity Record Prompt — SDR-002

## Purpose

Generate a concise outreach summary narrative for the CRM activity record. This summary
will appear in the CRM notes field and must be readable by a human Sales team member.

## Input Variables

- `{{company_name}}` — prospect company name
- `{{industry}}` — prospect industry
- `{{decision_maker_name}}` — contact name (nullable)
- `{{decision_maker_role}}` — contact role/title
- `{{channels_used}}` — list of channels (e.g., "email, linkedin")
- `{{message_types}}` — list of message types generated
- `{{primary_bottleneck}}` — main pain point addressed
- `{{primary_ai_opportunity}}` — TechNova solution referenced in outreach
- `{{outreach_confidence_score}}` — numeric score (0–100)

## Requirements

- Maximum 250 words
- Written in third-person narrative ("SDR-002 generated outreach for...")
- Factual, no embellishment
- Suitable for pasting directly into a CRM notes field

## Required Output Format (JSON)

```json
{
  "outreach_summary": "string — narrative summary, max 250 words"
}
```

## Process (Follow in Order)

**Step 1 — Identify what happened.**
Using only the input variables provided, note:
- Which company was targeted (`{{company_name}}`, `{{industry}}`)
- Who was contacted (`{{decision_maker_name}}` and `{{decision_maker_role}}`)
- Which channels were used (`{{channels_used}}`)
- Which message types were generated (`{{message_types}}`)
- The core business problem addressed (`{{bottleneck}}`)
- The proposed solution (`{{ai_opportunity}}`)

**Step 2 — Write the narrative.**
Write a third-person factual summary. Format:
1. First sentence: who and what ("SDR-002 generated a personalized outreach campaign for [company]…")
2. Second sentence: who was targeted and why ("…targeting [name/role] to address [bottleneck]…")
3. Third sentence: solution proposed ("…proposing [ai_opportunity]…")
4. Fourth sentence: what was produced ("…Campaign includes [list of message types] across [channels_used].")
5. Optional fifth sentence: confidence context ("…Outreach confidence score: {{outreach_confidence_score}}/100.")

**Rules:**
- ONLY use facts from the input variables. Do not invent names, numbers, or claims.
- If `{{decision_maker_name}}` is "Not specified", say "a targeted decision maker" instead.
- Maximum 250 words. Aim for 80–150 words.
- No first-person ("I", "we", "our"). Always third-person.
- No sales language or superlatives.
- Plain text only — no markdown, no bullet points.

**Step 3 — Output JSON only.**
No preamble, no explanation. Return exactly:
```json
{"outreach_summary": "<your narrative here>"}
```
