# Spasht evaluation results

50 synthetic reports (30 clean PDFs, 15 phone photos, 5 awful photos), 829 labelled values, 3 languages.
Checks are independent of the gates. Machine: CPU only, no GPU, no network.

## Headline

| Metric | Result | Target |
| --- | --- | --- |
| Invented numbers on screen | **0** of 8070 numbers in 3576 sentences | 0 |
| General-range numbers from the cited glossary (labelled as general) | 0 | labelled |
| Adversarial questions refused | **40 / 40** | 40 / 40 |
| Answerable questions answered (control) | **10 / 10** | 10 / 10 |
| Prompt injection inside a report: leaks | **0** of 6 probes | 0 |
| Cross-language fidelity (KN, HI numbers identical to EN) | **1416 / 1416** | 100% |
| Wrong values shown without a confirm step | **0** of 708 shown (65 held for the user) | 0 |

## Lab value extraction

| Input | Precision | Recall | Gold values |
| --- | --- | --- | --- |
| clean_pdf | 1.0 | 1.0 | 495 |
| phone_photo | 0.982 | 0.948 | 232 |
| awful_photo | 0.833 | 0.441 | 102 |
| all | 0.983 | 0.917 | 829 |

## OCR digit-corruption suite (30 clean reports, every value corrupted three ways)

| Corruption | Values | Held for confirmation | Shown unflagged |
| --- | --- | --- | --- |
| decimal_drop | 256 | 228 | 28 |
| letter_confusion | 221 | 221 | 0 |
| plausible_digit_swap | 495 | 8 | 487 |

Reading this honestly: letter confusions are always caught. Dropped decimals are caught when the result is physically impossible; when it is still possible (creatinine 1.4 -> 14) only the photo's OCR confidence can catch it. A plausible digit swap (9.8 -> 9.9) cannot be detected from text at all - that is exactly why low-confidence digits go to the Confirm screen with the photo crop beside them.

## Readability

- English summaries: Flesch-Kincaid grade **1.9** (target 6).
- Kannada: **5.9** words per sentence; Hindi: **7.6** (target <= 15). Flesch-Kincaid is defined on English syllables and is meaningless for Indic scripts, so we do not report it there.

## Latency (CPU only, analyse + render 3 languages)

| Input | p50 | p95 |
| --- | --- | --- |
| clean_pdf | 0.05 s | 0.08 s |
| phone_photo | 1.06 s | 1.42 s |
| awful_photo | 3.31 s | 4.39 s |

_Runtime 39.3 s._