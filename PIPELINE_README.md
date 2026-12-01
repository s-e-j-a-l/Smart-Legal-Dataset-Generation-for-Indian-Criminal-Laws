# BNS Dataset Pipeline 

## Run in this exact order

```bash
# Step 1 — scrape the bare act (chapter/section/title/full text)
python scrape_advocatekhoj.py --delay 1
# -> produces: bns_dataset_advocatekhoj.csv

# Step 2 — scrape the BNS<->IPC mapping table
python scrape_ipc_mapping.py
# -> produces: bns_ipc_mapping.csv

# Step 3 — merge into ONE final dataset
python merge_datasets.py --bns bns_dataset_advocatekhoj.csv --ipc bns_ipc_mapping.csv
# -> produces: bns_final_dataset.csv / .json / .jsonl   <-- THIS is your deliverable
```

## Column contract (this is what makes the merge work)

**`bns_dataset_advocatekhoj.csv`** (Step 1 output):
| chapter | section_no | title | full_text |
|---|---|---|---|

**`bns_ipc_mapping.csv`** (Step 2 output):
| bns_section | bns_section_base | ipc_section | notes |
|---|---|---|---|

**`bns_final_dataset.csv`** (Step 3 output — final):
| chapter | section_no | title | full_text | ipc_equivalent | ipc_comparison_notes |
|---|---|---|---|---|---|

The merge joins on `section_no` (file 1) == `bns_section_base` (file 2).
One BNS section can have several IPC-mapping subsection rows (e.g. "70"
has 70(1) and 70(2)); those get grouped and combined into one row so the
final file still has exactly one row per BNS section — same grain as
your original dataset.

## Concrete example (Section 63 — Rape)

Step 1 row:
```
chapter: Chapter V - Of Offences Against Woman and Child
section_no: 63
title: Rape
full_text: 63. Rape. A man is said to commit "rape" if...
```

Step 2 row(s) matching `bns_section_base = "63"`:
```
bns_section: 63
bns_section_base: 63
ipc_section: 375
notes: Rape definition. The age of consent in exception 2...
```

Final merged row:
```
chapter: Chapter V - Of Offences Against Woman and Child
section_no: 63
title: Rape
full_text: 63. Rape. A man is said to commit "rape" if...
ipc_equivalent: 375
ipc_comparison_notes: [63] Rape definition. The age of consent in exception 2...
```

