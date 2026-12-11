# Step 01 acceptance evidence

The final foundation suite executed all 18 acceptance checks. It passed 18,
failed 0 and left 0 unrun. The test databases were temporary. The seeded
local demo database was verified separately. Tests cover this phase's
contracts and fixtures.

Run the following from the repository root after rebuilding the inputs and
the environment evidence. See the [unittest output](step01_unittest.log),
[environment evidence](step01_environment.json), and
[clean-clone reproduction](step01_reproduction.md).

```powershell
.\.venv\Scripts\python -m scripts.smoke_environment --fetch-model
.\.venv\Scripts\python -m unittest discover -s tests -v
```

| ID | Expected | Observed | Status |
|---|---|---|---|
| FND-01 | Authorized scope, clock and actual resources recorded | Team confirmed the window. The earlier 06:00 PKT cutoff, undocumented official kickoff, local Python/SQLite/Git and authorized initial commits are recorded. [Kickoff](../docs/kickoff.md) | PASS |
| FND-02 | Actual source inspection and permitted use | All three imported inputs opened and matched their SHA-256. Source row totals reconcile. Lahore wheat 7,625 PKR/100 kg converted to 76.25 PKR/kg. The AMIS mirror and Punjab CRS inspection data were excluded. [Manifest](../data/manifests/sources.csv) | PASS |
| FND-03 | Nine categories and distinct forms | 22 forms for all nine categories. Form distinctions and unsupported coverage were checked against the generated catalogue. [Catalogue](../data/processed/crop_catalog.csv) | PASS |
| FND-04 | Independent conversions and yield arithmetic | 120 maunds became 4,800 kg, 1 t became 1,000 kg, 3,700 PKR/maund became 92.50 PKR/kg, and 4,500 kg across 3 acres yielded 1,500 kg/acre. Hectares, FX and half-even settlement rounding also matched. | PASS |
| FND-05 | Refuse unknown units, forms, and invalid values | Bags, cobs, ambiguous crop aliases, incompatible forms, negative mass, non-finite values, zero denominators and invalid rates were rejected. | PASS |
| FND-06 | Exact duplicate and conflict audit | The isolated exact replay retained the first locator. A conflicting observation quarantined every row under its identity and preserved all locators. | PASS |
| FND-07 | Observed references carry provenance and exclude fictional data | All 2,783 yields and 2,854 prices link to a real source and preserve scope, period, unit and derivation. Fictional observations were refused by the real pipeline. The mixed calibration carries ESTIMATED provenance. | PASS |
| FND-08 | Chronological splits with leakage guards | Eight monthly candidates share the source-level cutoffs. Independent exact calendar counts matched all three split windows and their usable lag counts. [Split plan](../data/manifests/split_plan.json) | PASS |
| FND-09 | Repeatable generation on pinned inputs | Two isolated seed-42 runs matched each other and the committed JSON datasets byte for byte. | PASS |
| FND-10 | Diverse farm and policy cases | All four comparison outcomes occur in each of the nine categories. Both full and partial sales occurred. P01–P12 include the expected constraints, collection states and per-form remaining shortfalls. | PASS |
| FND-11 | Valid records and isolated invalid fixtures | Normal bundles validated. All nine adverse fixtures were exercised. Eight were rejected and the unavailable transport fixture produced a flagged no-comparison outcome. The seeded database contained 200 valid sales. [Fixtures](../data/fixtures/) | PASS |
| FND-12 | Idempotent initialization and persistence | All 19 tables matched before and after two replay cycles and reopen. Foreign keys were enabled. SQLite integrity was `ok` with zero foreign-key violations. | PASS |
| FND-13 | Invalid values, keys, and rollback | Invalid foreign keys, replay keys, negative/infinite/zero stock quantities, reference mutations, and an uncollected fund receipt failed. Rejected transactions left the inspected tables unchanged. | PASS |
| FND-14 | Scenario reset isolation | Replayed policy inputs into a new isolated ID. A farmer reset started an empty cohort. Unrelated scenarios and immutable reference tables matched their initial snapshots. | PASS |
| FND-15 | Same form, annual period, supply basis, and conserved domestic stock | Mixed periods, bases, and paddy-for-milled offer substitutions were rejected. SQL confirmed original harvested production by form even after domestic sales. | PASS |
| FND-16 | Independent farmer and fiscal arithmetic | The farmer case reconciled PKR 420,120 net and PKR 48,120 additional proceeds. The policy case reconciled 10,000 t safe maize export, PKR 24M allocated collected fund, PKR 600M independent rice financing, and PKR 115.20/kg effective landed cost at PKR 4.80/kg support. [Independent fixtures](../data/fixtures/worked_examples.json) | PASS |
| FND-17 | Record actual imports, solver, local startup and audio status | Required imports succeeded, ten observed CSV rows round-tripped, HiGHS returned `[2, 2]` with objective −6, and Streamlit's loopback health endpoint returned 200. Local Urdu synthesis and ASR inference ran. The ASR wording differed from the sample. Live microphone permissions and quality remain unverified. [Environment](step01_environment.json) | PASS |
| FND-18 | Privacy, rights, genuine Git history, and runnable reproduction | Verified only the licensed WFP raw snapshot is tracked. Fictional farmer records expose only approved anonymous fields. The worktree content scan, Git whitespace checks, clean rebuild and database replay passed. [Reproduction](step01_reproduction.md) | PASS |

## Failure and retest history

- The [initial dependency evidence](step01_environment_initial.json) records
  a Faster-Whisper file-decoding error with PyAV 19.0.2. The 14.4.0 package
  tried a Windows source build and lacked the FFmpeg development headers.
  The 15.1.0 Windows wheel successfully decoded the sample and completed
  inference. This tested version is pinned in the optional voice requirements.
- A follow-up smoke run hit a Windows file handle left open by a Streamlit
  process started through the venv executable. Starting the base
  interpreter directly with the venv site-packages corrected subprocess
  ownership. The final smoke wrote the report and exited zero.
- The raw WFP snapshot's CRLF bytes initially triggered Git's whitespace
  check. Marking the exact preserved snapshot as binary fixed the diff
  treatment and retained the publisher file checksum.

## Final scope limitations

Only monthly retail data met forecast screening thresholds. The historical
wholesale references are sparse. AMIS reuse and exact export basis remain
unresolved. No forecast accuracy was measured during Step 01. The offline
Urdu result checks execution of one fictional sample. It supplies no
evidence of human speech recognition, reliable numeric fields or live audio
capture.
