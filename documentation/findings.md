# Findings – UC01 Campus Energy Analysis (Phase 2)

## 1. Executive Summary

Across all **50 campus buildings** during **Q4 2025 (`2025-10-01` to `2025-12-31`)**:

- **100% Eligibility:** All 50 buildings meet the `>= 1,988` valid-hour eligibility threshold (`2,078–2,208` valid hours out of `2,208` expected hours).
- **Consistent Top-5 Inspection Candidates:** Both the **Primary (`OK + ESTIMATED`)** and **`OK`-only sensitivity** rankings identify the exact same five buildings in the exact same order:
  1. **`BLD007`** (`Academic`) — **+21.41%** above Academic peer mean (`1.214093×`)
  2. **`BLD041`** (`Library`) — **+17.41%** above Library peer mean (`1.174056×`)
  3. **`BLD019`** (`Academic`) — **+16.43%** above Academic peer mean (`1.164269×`)
  4. **`BLD033`** (`Administration`) — **+13.67%** above Administration peer mean (`1.136737×`)
  5. **`BLD050`** (`Recreation`) — **+1.08%** above Recreation peer mean (`1.010773×`)
- **Clear Separation Between Top 4 and Rest of Campus:** Four buildings (`BLD007`, `BLD041`, `BLD019`, `BLD033`) exhibit **13.7%–21.4% excess intensity** relative to peers, whereas Rank #5 (`BLD050`) is only **+1.08%** above its peer baseline (and Ranks #6–#10 sit within `+0.02%` to `+0.39%`).

---

## 2. Row Reconciliation (Phase 1 vs. Phase 2)

| Pipeline Stage | Scope | Count | Notes |
| --- | --- | ---: | --- |
| Raw records | Full CSV (`2024-01-02` to `2025-12-31`) | 888,000 | SHA-256 `82f8310c...37652` unchanged |
| Repeated deliveries removed | `REPLAY_Q4_2025` | 12,000 | 100% exact 8-field match; `0` conflicts |
| Distinct readings retained | Full archive (`2024–2025`) | 876,000 | `50` buildings × `17,520` hours |
| Full-archive valid primary | `OK` (`861,108`) + `ESTIMATED` (`8,760`) | 869,868 | `6,132` invalid (`4,380` blank, `876` `UNKNOWN`, `876` `< 0`) |
| **Q4 2025 distinct readings** | `2025-10-01` to `2025-12-31` | **110,400** | `50` buildings × `2,208` hours |
| **Q4 2025 valid primary** | `OK` (`108,524`) + `ESTIMATED` (`1,104`) | **109,628** | Total valid energy: `4,149,516.05 kWh` |
| **Q4 2025 valid `OK`-only** | `OK` only | **108,524** | Total `OK` energy: `4,107,200.25 kWh` |
| **Q4 2025 invalid energy** | Excluded from Q4 sums & hours | **772** | `552` blank + `110` `UNKNOWN` + `110` `< 0` |

---

## 3. Q4 2025 Valid-Hour Coverage

- **30 buildings:** `2,208 / 2,208` (`100.00%`) valid `OK` hours.
- **12 buildings:** `2,208 / 2,208` (`100.00%`) primary valid hours (`2,116` `OK` + `92` `ESTIMATED`).
- **8 buildings with invalid hours:**
  - `BLD009`, `BLD017`: `2,078` valid hours (`94.11%`; `92` blank, `19` `'UNKNOWN'`, `19` negative)
  - `BLD034`, `BLD042`: `2,080` valid hours (`94.20%`; `92` blank, `18` `'UNKNOWN'`, `18` negative)
  - `BLD025`, `BLD050`: `2,116` valid hours (`95.83%`; `92` blank)
  - `BLD001`, `BLD026`: `2,172` valid hours (`98.37%`; `18` `'UNKNOWN'`, `18` negative)
- **Eligibility Result:** `50 / 50` eligible under both Primary and `OK`-only rules (minimum `2,078` >= `1,988`).

---

## 4. Building-Type Peer Baselines (Q4 2025)

| Building Type | Buildings | Total Area (m²) | Primary Total Energy (kWh) | Primary Peer Mean (kWh/m²·h) | Primary Peer Median (kWh/m²·h) | `OK`-Only Peer Mean (kWh/m²·h) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `Residence` | 12 | 81,842 | 1,370,696.44 | 0.00760211 | 0.00759796 | 0.00760980 |
| `Recreation` | 5 | 43,160 | 609,581.27 | 0.00642685 | 0.00641895 | 0.00641763 |
| `Library` | 5 | 34,085 | 415,493.26 | 0.00562440 | 0.00540529 | 0.00563677 |
| `Academic` | 20 | 131,790 | 1,260,098.59 | 0.00434658 | 0.00425664 | 0.00435099 |
| `Administration` | 8 | 61,648 | 493,646.49 | 0.00365018 | 0.00357916 | 0.00364851 |

*(Note: `Residence` buildings have the highest absolute baseline intensity, whereas peer-normalized ratios compare each building only against its own building type.)*

---

## 5. Priority Inspection Ranking (Primary vs. `OK`-Only)

| Rank | Building | Type | Area (m²) | Valid Hrs (Prim / OK) | Q4 Energy Primary (kWh) | Intensity (kWh/m²·h) | Peer Mean | Peer Ratio (Primary) | Excess vs. Peer (Prim) | Peer Ratio (`OK`-Only) | `OK`-Only Rank |
| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **1** | `BLD007` | Academic | 7,633 | 2,208 / 2,116 | 88,939.35 | 0.00527715 | 0.00434658 | **1.214093** | **+21.41%** | **1.197027** | **1** |
| **2** | `BLD041` | Library | 5,379 | 2,208 / 2,208 | 78,427.04 | 0.00660336 | 0.00562440 | **1.174056** | **+17.41%** | **1.171480** | **2** |
| **3** | `BLD019` | Academic | 7,361 | 2,208 / 2,208 | 82,250.21 | 0.00506059 | 0.00434658 | **1.164269** | **+16.43%** | **1.163090** | **3** |
| **4** | `BLD033` | Administration | 8,527 | 2,208 / 2,208 | 78,121.37 | 0.00414930 | 0.00365018 | **1.136737** | **+13.67%** | **1.137258** | **4** |
| **5** | `BLD050` | Recreation | 2,950 | 2,116 / 2,116 | 40,549.91 | 0.00649609 | 0.00642685 | **1.010773** | **+1.08%** | **1.012226** | **5** |

Across all 50 buildings, the Spearman rank correlation between Primary and `OK`-only rankings is **`0.937383`**, with minor rank shuffling only among tightly clustered mid-pack buildings sitting within ±1% of their peer baselines.

---

## 6. Operational Recommendations for Conservation Inspections

1. **Tier 1 Immediate Inspection (`> 10%` above peer baseline):** Prioritize **`BLD007`**, **`BLD041`**, **`BLD019`**, and **`BLD033`** for on-site HVAC scheduling, baseload, lighting, and sub-metering audits.
2. **Tier 2 Secondary Check (`BLD050`):** Include **`BLD050`** as the fifth candidate if inspection capacity allows, while noting it is only `+1.08%` above Recreation peers and also experienced `92` blank/`MISSING` telemetry hours in Q4 2025.
3. **Telemetry Maintenance (`BLD009`, `BLD017`, `BLD034`, `BLD042`, `BLD025`, `BLD050`, `BLD001`, `BLD026`):** Inspect sub-meters on the 8 buildings exhibiting `MISSING`, `'UNKNOWN'`, or negative readings—especially `BLD001`, `BLD009`, `BLD017`, `BLD026`, `BLD034`, and `BLD042` where faulty values were tagged `meter_status = 'OK'`.
