# Step 01 reproduction evidence

The first clean local clone used foundation commit `3e7520f`. The repository
was cloned with `git clone --no-hardlinks` into a new temporary directory.
The run used the tested event virtual environment from the original workspace.
There was no inherited database or normalized real data in that clone.

| Command run from the clean clone | Observed result |
|---|---|
| `python -m scripts.fetch_sources` | Both PBS files downloaded successfully and matched their pinned SHA-256. The WFP snapshot matched its checked-in SHA-256. |
| `python -m scripts.normalize_references` | 22 forms, 2,783 yields, 2,854 prices, 48 price series. 18 quarantine records, eight retail candidates and 40 reference-only series. |
| `python -m scripts.generate_simulation` | 200 farm cases, 155 calibrated to observed district yields, 12 policy inputs and nine cohort balances. |
| `python -m scripts.init_db` | Schema v1, 13 scenarios, 200 lots, 200 sales, 400 stock movements, 33 annual balances and 24 trade offers. |
| `python -m scripts.init_db` again | The same reference and fictional input counts. |
| `git status --porcelain` | Empty after regeneration. |
| SQLite integrity and foreign-key diagnostics | `integrity ok` and `foreign_key_violations 0`. |

[The root README](../README.md) has commands for a new environment.
FND-09 separately verifies byte-for-byte replay of the generated datasets.
FND-12 independently builds and reopens a temporary database and checks
every application table across repeats.

## Release replay

The release replay cloned commit `40020178d7e692a41a4783f749819eb74f6aee34`
to a second temporary checkout. It created a fresh venv with `python -m venv
.venv` and installed `requirements.txt`. The source fetch, normalization,
generation, two database imports and core environment smoke all exited zero.
All 18 foundation tests passed in the fresh venv. `git diff --exit-code --
data` confirmed that the committed data artifacts were byte-identical
after regeneration. The only changed tracked output in that temporary
checkout was its newly recorded environment evidence.
