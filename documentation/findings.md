# Final Findings – UC01 Campus Energy Analysis (Q4 2025)

## 1. Executive Summary

Across all **50 campus buildings** during **Q4 2025 (`2025-10-01` to `2025-12-31`)**:

- **100% Eligibility:** All 50 buildings meet the `>= 1,988` valid-hour eligibility threshold (`2,078–2,208` valid hours out of `2,208` expected hours).
- **Official peer baseline:** The Step 7 peer baseline is the median building-level intensity of eligible buildings sharing the same standardized building type. Primary and `OK`-only medians are calculated separately.
- **Primary Top 5:** The median-based ranking prioritizes `BLD007` (+23.97%), `BLD041` (+22.16%), `BLD019` (+18.89%), `BLD033` (+15.93%), and `BLD050` (+1.20%).
- **`OK`-only sensitivity:** The same five buildings rank in this track, with `BLD041` first and `BLD007` second. Excluding BLD007's 92 `ESTIMATED` hours lowers its intensity; BLD041's OK-only ratio (`1.221153`) edges BLD007 (`1.220846`) by `0.000307×`. The Primary and `OK`-only full rankings have a Spearman correlation of `0.711885`.
- **Clear separation:** The top four Primary candidates are 15.93%–23.97% above their type medians; Rank #5 (`BLD050`) is 1.20% above its type median.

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

| Building Type | Buildings | Total Area (m²) | Primary Total Energy (kWh) | **Official Primary Peer Median** (kWh/m²·h) | Primary Peer Mean (supplementary) | **Official `OK`-Only Peer Median** (kWh/m²·h) | `OK`-Only Peer Mean (supplementary) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `Residence` | 12 | 81,842 | 1,370,696.44 | 0.00759796 | 0.00760211 | 0.00760896 | 0.00760980 |
| `Recreation` | 5 | 43,160 | 609,581.27 | 0.00641895 | 0.00642685 | 0.00641895 | 0.00641763 |
| `Library` | 5 | 34,085 | 415,493.26 | 0.00540529 | 0.00562440 | 0.00540748 | 0.00563677 |
| `Academic` | 20 | 131,790 | 1,260,098.59 | 0.00425664 | 0.00434658 | 0.00426610 | 0.00435099 |
| `Administration` | 8 | 61,648 | 493,646.49 | 0.00357916 | 0.00365018 | 0.00358459 | 0.00364851 |

*(Note: `Residence` buildings have the highest absolute baseline intensity, whereas peer-normalized ratios compare each building only against its own building type.)*

---

## 5. Priority Inspection Ranking (Primary vs. `OK`-Only)

| Primary Rank | Building | Type | Area (m²) | Valid Hrs (Prim / OK) | Q4 Energy Primary (kWh) | Intensity (kWh/m²·h) | Primary Peer Median | Primary Median Ratio | Excess vs. Median | `OK`-Only Median Ratio | `OK`-Only Rank |
| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **1** | `BLD007` | Academic | 7,633 | 2,208 / 2,116 | 88,939.35 | 0.00527715 | 0.00425664 | **1.239745** | **+23.97%** | **1.220846** | **2** |
| **2** | `BLD041` | Library | 5,379 | 2,208 / 2,208 | 78,427.04 | 0.00660336 | 0.00540529 | **1.221648** | **+22.16%** | **1.221153** | **1** |
| **3** | `BLD019` | Academic | 7,361 | 2,208 / 2,208 | 82,250.21 | 0.00506059 | 0.00425664 | **1.188868** | **+18.89%** | **1.186233** | **3** |
| **4** | `BLD033` | Administration | 8,527 | 2,208 / 2,208 | 78,121.37 | 0.00414930 | 0.00357916 | **1.159293** | **+15.93%** | **1.157536** | **4** |
| **5** | `BLD050` | Recreation | 2,950 | 2,116 / 2,116 | 40,549.91 | 0.00649609 | 0.00641895 | **1.012018** | **+1.20%** | **1.012018** | **5** |

Across all 50 buildings, the Spearman rank correlation between Primary and `OK`-only median-based rankings is **`0.711885`**. The first two candidates switch order in the `OK`-only sensitivity track.

---

## 6. Operational Recommendations for Conservation Inspections

1. **Tier 1 Immediate Inspection (`> 10%` above peer median):** Prioritize **`BLD007`**, **`BLD041`**, **`BLD019`**, and **`BLD033`** for on-site HVAC scheduling, baseload, lighting, and sub-metering audits. Their ratios are `1.159293–1.239745`.
2. **Tier 2 Secondary Check (`BLD050`):** Include **`BLD050`** as the fifth candidate if inspection capacity allows, while noting it is only `+1.20%` above the Recreation peer median and also experienced `92` blank/`MISSING` telemetry hours in Q4 2025.
3. **Telemetry Maintenance (`BLD009`, `BLD017`, `BLD034`, `BLD042`, `BLD025`, `BLD050`, `BLD001`, `BLD026`):** Inspect sub-meters on the 8 buildings exhibiting `MISSING`, `'UNKNOWN'`, or negative readings—especially `BLD001`, `BLD009`, `BLD017`, `BLD026`, `BLD034`, and `BLD042` where faulty values were tagged `meter_status = 'OK'`.

## 7. Interpretation and Limitations

The higher relative intensity is a **priority for inspection**, not proof of energy waste, its cause, or guaranteed savings. The peer ratio does not control for occupancy, weather, schedules, or building-specific operating conditions. Validate meter quality and operating context on site, then use follow-up readings to assess any intervention; no energy-savings estimate is claimed here.
