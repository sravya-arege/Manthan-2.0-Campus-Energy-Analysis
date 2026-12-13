# Campus Energy Use and Conservation Planning

## 1. Project Overview

This project aims to help campus management identify buildings that require priority energy conservation inspections.

The campus consists of 50 buildings with different sizes, purposes and electricity consumption patterns. The facilities manager can inspect a maximum of five buildings. Our team uses electricity meter readings to identify which buildings should be inspected first.

## 2. Problem Statement

Campus management faces difficulty in identifying buildings that consume unusually high amounts of electricity.

Selecting buildings based only on total electricity consumption can lead to unfair comparisons because larger buildings naturally require more electricity. Different building types also have different operating requirements.

The dataset contains duplicate records, missing values, inconsistent categories and invalid electricity readings. These issues can affect the accuracy of the analysis.

The challenge is to clean the data, compare similar buildings fairly and recommend up to five buildings for priority inspection using reliable evidence.

## 3. Business Objectives

- Understand electricity consumption across campus buildings.
- Identify and resolve data quality issues.
- Compare buildings based on floor area and valid reading hours.
- Identify buildings with higher energy intensity than similar buildings.
- Recommend up to five buildings for priority inspection.
- Support management in planning energy conservation activities.

## 4. Key Stakeholders

| Stakeholder | Responsibility |
|---|---|
| Campus Management | Reviews findings and allocates resources |
| Facilities Manager | Selects buildings for inspection |
| Maintenance Team | Conducts physical inspections and investigates possible issues |
| Energy Management Team | Monitors electricity consumption and conservation opportunities |
| Data Analysis Team | Processes data, validates results and provides recommendations |

## 5. Dataset Overview

| Parameter | Details |
|---|---|
| Dataset | UC01_Campus_Energy_Unclean_888k.csv |
| Total received records | 888,000 |
| Number of columns | 11 |
| Total buildings | 50 |
| Building categories | 5 |
| Data period | 02 January 2024 to 31 December 2025 |
| Analysis frequency | Hourly |
| Ranking period | October to December 2025 |
| Maximum buildings for inspection | 5 |

Each raw record represents a delivered meter reading. A unique meter_reading_id represents one electricity reading for a building at a particular hour.

The available data includes building details, floor area, electricity consumption, occupancy count, outdoor temperature, meter status and source batch.

## 6. Project Scope

### In Scope

- Data profiling and quality assessment
- Data cleaning and duplicate resolution
- Monthly electricity consumption analysis
- Building type comparisons
- Hourly consumption pattern analysis
- Energy intensity calculation
- Valid reading coverage analysis
- Priority building ranking
- SQL and Python result verification
- Data visualization and recommendations

### Out of Scope

- Physical inspection of buildings
- Installation of electrical equipment
- Real-time energy monitoring
- Electricity bill calculation
- Confirmation of actual energy savings

## 7. Key Performance Indicators

| KPI | Purpose |
|---|---|
| Total Energy Consumption | Measures electricity usage in kWh |
| Valid Reading Coverage | Measures the reliability of available readings |
| Average Hourly Energy Intensity | Measures electricity consumption per square metre per valid hour |
| Peer Median Intensity | Represents the middle intensity value of eligible buildings of the same type |
| Peer Relative Ratio | Compares a building's intensity with its peer median |
| Priority Ranking | Identifies buildings requiring further investigation |

## 8. Building Selection Criteria

The latest complete quarter from 01 October 2025 to 31 December 2025 is considered for building selection.

Each building has 2,208 expected hourly readings during this period.

The following rules are used for selecting buildings.

1. Resolve repeated meter readings.
2. Consider valid nonnegative electricity readings under the documented meter status rules.
3. Include buildings with at least 90% valid reading coverage.
4. Calculate average hourly energy intensity.
5. Compare each building with the median intensity of its building type.
6. Rank eligible buildings in descending order of their peer relative ratio.
7. Select a maximum of five buildings for inspection.

### Calculation Methods

**Valid Reading Coverage (%)**

Valid Reading Hours / Expected Reading Hours × 100

**Average Hourly Energy Intensity**

Total Valid Energy Consumption / (Floor Area × Valid Reading Hours)

**Peer Relative Ratio**

Building Energy Intensity / Median Energy Intensity of the Same Building Type

A peer relative ratio greater than 1 indicates that a building consumes more electricity per square metre per valid hour than its peer median.

## 9. Success Criteria

The project will be considered successful when the following conditions are satisfied.

- All 888,000 received records are accounted for.
- Duplicate readings are prevented from affecting consumption totals.
- Missing and invalid measurements are documented.
- Every shortlisted building meets the minimum 90% coverage requirement.
- SQL and Python results agree on key measurements and rankings.
- A maximum of five eligible buildings are recommended.
- Each recommendation is supported by measurable evidence.
- The analysis produces consistent results when executed again using the original dataset.

## 10. Tools and Technologies

| Technology | Purpose |
|---|---|
| Python | Data processing and automation |
| Pandas | Data cleaning and analysis |
| NumPy | Numerical calculations |
| SQL | Data storage, querying and validation |
| Matplotlib and Seaborn | Data visualization |
| GitHub | Version control and team collaboration |

## 11. Expected Business Value

- Helps management prioritize building inspections.
- Supports better utilization of maintenance resources.
- Identifies potential energy conservation opportunities.
- Improves understanding of campus electricity consumption.
- Supports evidence-based decision making.
- Provides a repeatable approach for future energy assessments.

## 12. Project Limitations

Higher energy intensity may be influenced by occupancy, operating hours, equipment usage and weather conditions.

The dataset does not provide electricity tariffs, physical inspection results or the impact of previous conservation activities.

Therefore, a higher ranking indicates a need for further investigation. Actual energy wastage and financial savings can only be confirmed through additional assessment.

## 13. Expected Deliverables

- Data quality report
- Documented cleaning rules
- Repeatable Python processing pipeline
- SQL analysis and validation queries
- Energy consumption visualizations
- Building inspection shortlist
- Business recommendations
- Final project presentation
