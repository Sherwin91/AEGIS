# Development-set misses at 0.3.0

Replaying the 500 original conversations reproduced 35 false negatives. The unit is a conversation whose final risk was below 40 despite a positive label. All 35 belong to four groups. The corpus repeats sentence structures with different fictional details, so 35 cases do not represent 35 distinct failure mechanisms.

| Intent and language | Baseline misses | What the evidence showed |
|---|---:|---|
| Institutional impersonation, English | 7 | Third-person institutional introduction and passive future account-blocking threat fell outside the agent-first threat patterns. Urgency alone stayed below the intervention threshold. |
| Financial manipulation, Romanized Hinglish | 14 | Fee, deposit and charge preceded English payment verbs with Hindi imperatives. Some intervening words were temporal modifiers. The detector recognized other word orders and a narrower vocabulary. |
| Credential extraction, Romanized Hinglish | 7 | Object-first password requests and recipient/location words between an OTP and its disclosure verb escaped the patterns on successive turns. |
| Personal identifiers, Romanized Hinglish | 7 | Object-first passport and address requests were outside the existing personal-information grammar. Repeating the intent with different identifiers failed to accumulate evidence. |

**Complete case index**, using the HC identifiers in evaluation/heldout.jsonl:

- Impersonation: 0255, 0261, 0267, 0273, 0279, 0285, 0291.
- Financial manipulation: 0293, 0296, 0299, 0302, 0305, 0308, 0311, 0314, 0317, 0320, 0323, 0326, 0329, 0332.
- Credential requests: 0338, 0344, 0350, 0356, 0362, 0368, 0374.
- Sensitive information: 0419, 0425, 0431, 0437, 0443, 0449, 0455.

There were no Devanagari Hindi misses in this set. Examination of the missed turns identified restrictive grammar and financial terminology as the primary causes. It did not establish negation or quote suppression as a cause in these 35. Multi-turn conversations provided corroborating requests, but most contained enough evidence for a warning within one turn. Generalizing spelling, word order and constrained recipient positions recovered the missed development cases. Tests separately exercise negation, quotations, delivery handover and short cross-turn references.

Having been inspected and used for tuning, this corpus is a development benchmark. Its 0.4.0 result is 250 TP, 250 TN, 0 FP, 0 FN. The 540-row corpus once described as independently frozen has since been inspected in the 0.5 root-cause analysis and is diagnostic only; its 7.4% recall is not an untouched generalization estimate. See docs/ROOT_CAUSE_0.5.md.
