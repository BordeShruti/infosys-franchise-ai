# Dataset Validation Report — Part 4.8

## 1. Source Location & Format Audit

- **Expected CSV path (per prompt):** `Milestone-4/taught_questions_expanded.csv` — **not present on disk** at validation time.
- **Actual dataset artifact located:** [Milestone-4/franchise_database (2).db](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/franchise_database%20(2).db) (`copilot_taught` SQLite table).
  - Format: SQLite table `copilot_taught(id, ts, q, a, kw, by)` containing **242 rows** (`id` `54..295`, all authored by `admin@infosys.com`).
  - Note: The team's `.db` artifact did **not** retain the original 60 Milestone-3 questions; therefore we extracted all 242 rows from `franchise_database (2).db`, validated them, exported the static validated subset to [validated_taught_questions.csv](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-4/tests/results/validated_taught_questions.csv), preserved all **60 original Milestone-3 questions** from [Milestone-3/taught_questions.csv](file:///c:/Users/aadia/Downloads/infosys-franchise-ai-main/infosys-franchise-ai-main/Milestone-3/taught_questions.csv), and imported the validated new rows through the repaired `/api/copilot/teach/import` endpoint.

## 2. Automated & Manual Validation Checks (242 Raw Rows)

| Check | Result | Details |
|---|---|---|
| Schema columns (`question`, `answer`, `keywords`) | **PASS** | Mapped cleanly from `(q, a, kw)`; 0 NULL rows |
| Empty `question` / `answer` / `keywords` | **0 empty** | All 242 rows have non-empty `q`, `a`, `kw` |
| Length bounds (`q <= 300`, `a <= 3000`) | **0 overflows** | Max `q` and `a` fit `CP.teach()` column limits |
| Exact duplicate questions (case-insensitive) | **0 exact** | 0 identical strings after trim/lowercasing |
| Section header placeholders (non-Q&As) | **4 found** | IDs `126`, `147`, `169`, `182` excluded |
| Test-harness meta prompts / OOD curveballs | **6 found** | IDs `129`, `130`, `167`, `168`, `282`, `288` excluded |
| Live-database / comparison / what-if prompts | **24 unique (+3 dups)** | Do not belong in static taught cache; excluded per Step 1 |
| Internal near-duplicates (`275..295` + earlier) | **30 excluded** | Includes `276` (full answer pasted into `kw`), `283` (audit Q paired with margin answer), `295` (renewal Q paired with subsidy-hold answer), plus repeated routing/follow-up/weak-match variants (`117, 118, 139, 144, 145, 157, 177, 178, 179, 213, 254, 275–295`) |
| Exact Milestone-3 overlap | **0 exact** | 0 exact matches against M3's 60 rows |
| Semantic Milestone-3 overlap / policy conflicts | **5 excluded** | `64` (royalty GST/RCM ambiguity vs M3 #33), `154` (FSSAI records vs M3 #26), `208` (food cost % formula = M3 #35), `214` (claims ITC claimable under 5% restaurant GST vs M3 #33), `264` (12h weekly overtime cap vs M3 #43 9h/16h policy flags) |
| Overlap with 20 held-out benchmark questions (`B-01..B-20`) | **0 static overlaps** | Max token Jaccard between any validated static row and `benchmark_questions.csv` is `<= 0.18` |
| **Final Validated Static Questions** | **173 accepted** | Exported to `validated_taught_questions.csv` (`60` M3 + `173` new = **`233` combined**) |

## 3. Category Coverage vs Official Milestone-4 Targets

Official Milestone-4 targets require coverage across 10 operational and live-analytics categories. Counts below show original Milestone-3 (`60`), raw team DB (`242`), validated new static rows (`173`), and combined total (`233`).

| Category | Official Target | M3 Base | DB2 Raw | Validated New | Combined Total | Status vs Target |
|---|---:|---:|---:|---:|---:|---|
| Franchise agreements and fees | 25 | 4 | 28 | 25 | **29** | Met (`+4`) |
| Staffing and labour | 25 | 8 | 21 | 19 | **27** | Met (`+2`) |
| Food safety, FSSAI and HACCP | 25 | 13 | 23 | 21 | **34** | Met (`+9`) |
| Customer service | 20 | 3 | 10 | 9 | **12** | **Insufficient (`-8`)** |
| Inventory and supply chain | 25 | 5 | 12 | 12 | **17** | **Insufficient (`-8`)** |
| Marketing and ROI | 20 | 0 | 18 | 18 | **18** | **Insufficient (`-2`)** |
| Outlet audits | 20 | 2 | 21 | 20 | **22** | Met (`+2`) |
| Finance and GST | 20 | 9 | 27 | 22 | **31** | Met (`+11`) |
| Application and KPI questions | 20 | 16 | 55 | 27 | **43** | Met (`+23`) |
| Why, what-if and comparison questions using live data | 20 | 0 | 27 | 0 | **0** *(static)* | **Cannot be static (`-20`)** — see note |
| **Total** | **220** | **60** | **242** | **173** | **233** | `6/10` static targets met |

> [!IMPORTANT]
> **Gaps & Live-Data Finding:**
> 1. Three static knowledge categories remain below target in the combined validated dataset: **Customer service** (`12/20`, `-8`), **Inventory and supply chain** (`17/25`, `-8`), and **Marketing and ROI** (`18/20`, `-2`). Per project integrity rules, no questions or answers were fabricated to mask these shortfalls.
> 2. All **27** rows in Category 10 (`Why, what-if and comparison questions using live data`, i.e., 24 unique + 3 duplicate prompts in `franchise_database (2).db`) were **excluded from static import** because their answers either describe hypothetical Copilot behavior (`"The Copilot queries..."`) or would freeze live outlet comparisons/rankings into stale cached text. Those prompts must be served dynamically by the SQL engine, Analytics Engine (`analyst.py`), and Digital Twin rather than the `copilot_taught` static table.

## 4. Complete Exclusion Log (69 Rows Excluded)

- **Section Headers (`4`):** `126`, `147`, `169`, `182`
- **Test-Harness Prompts / Adversarial Curveballs (`6`):** `129`, `130`, `167`, `168`, `282`, `288`
- **Live-Data Comparisons, Alerts & What-If Queries (`24` unique):** `111`, `113`, `119`, `122`, `123`, `124`, `125`, `132`, `148`, `150`, `151`, `164`, `165`, `170`, `171`, `172`, `173`, `188`, `189`, `191`, `192`, `193`, `194`, `195`
- **Internal Near-Duplicates & Q/A or Keyword Mismatches (`30`):** `117`, `118`, `139`, `144`, `145`, `157`, `177`, `178`, `179`, `213`, `254`, `275`, `276` *(answer pasted into `kw`)*, `277`, `278` *(also live)*, `279`, `280`, `281`, `283` *(mismatched Q/A)*, `284`, `285`, `286`, `287`, `289` *(also live)*, `290` *(also live)*, `291`, `292`, `293`, `294`, `295` *(mismatched Q/A)*
- **Milestone-3 Overlap / Policy Conflicts (`5`):** `64`, `154`, `208`, `214`, `264`

