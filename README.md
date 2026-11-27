# stars-data-builder

Python source code and data for compiling Centers for Medicare & Medicaid Services (CMS) Care Compare data for use in the CMS Overall Hospital Quality Star Rating system. The repository rebuilds the CMS Star Rating input files from publicly released Care Compare data, runs them through the CMS scoring code (SAS through the 2025 release, R from the 2026 release onward), and compiles the results into the datasets used by the companion **cms-stars** Plotly Dash application.

## Publication

Locey, K.J., Stein, B.D., Schipfer, R., Dotson, B., & Klemp, L. (2024). An open-source application for obtaining retrospective and prospective insights into overall hospital quality star ratings. *Healthcare Analytics*, 6, 100371. https://doi.org/10.1016/j.health.2024.100371

The paper describes the work as of the 2024 release. This repository has been updated continually since then for new CMS releases and methodology changes, so details may differ from the publication.

## What the repository does

- **Archives Care Compare releases.** Each hospital data download from Care Compare (the CMS Provider Data Catalog) is kept in its own dated folder, from October 2020 onward.
- **Reproduces past Star Rating input files.** For each release year, notebooks rebuild CMS's "all data" input file (one row per hospital, one column per measure, plus measure denominators) from the Care Compare files, so the rebuilt file can be checked against the file CMS published.
- **Estimates the upcoming release.** Notebooks build next-year input files from Care Compare data that have already been published (for example, 2027 estimates from the May, August, and November 2026 downloads) and run them through the CMS scoring code to obtain prospective star ratings.
- **Assesses accuracy.** Analysis notebooks compare the estimates with the ratings CMS later published, and compare derived input files with one another and with CMS's own input file.
- **Builds data for the app.** Notebooks merge the actual and estimated results across release years with hospital characteristics and save the compiled dataset and the what-if input data as pickled pandas DataFrames (i.e., files in Python's native format for saving data objects).
- **Validates the what-if engine.** Notebooks check that the app's Python translation of the CMS methodology reproduces the results of the CMS SAS code.

### How the star ratings are calculated (brief)

Each measure is standardized as a z-score (the number of standard deviations from the national mean), with its sign set so that higher values are better. Measures are averaged within each of five domains (Mortality, Safety of Care, Readmission, Patient Experience, and Timely and Effective Care), and the domain averages are standardized again. A weighted summary score is then calculated: Timely and Effective Care is weighted 0.12 and each of the other four domains 0.22, with the weights redistributed when a hospital lacks a domain. Hospitals that meet the reporting thresholds are placed in peer groups by the number of domains they report (3, 4, or 5), and k-means clustering (an algorithm that splits values into groups whose members are as close as possible to their group's average) on the summary scores within each peer group assigns 1 to 5 stars. The current CMS methodology document is `Years/2026/2026-05_Stars_Release/Star_Rtngs_CompMthdlgy_v5.1.pdf`.

## Workflow for a new Care Compare release

1. **Download the data.** Download the hospital data from Care Compare into a new folder, `Care_Compare_Data/hospitals_<YYYY-MM-DD>/`. Recent downloads include a `manifest.json` describing each dataset, and file names carry the CMS dataset ID and modification date (e.g., `ynj2-r877_2026-10-20_Complications_and_Deaths-Hospital.csv`).
2. **Build the input file.** Copy the most recent `<Month>_<Year>_PredictInputFile.ipynb` into a new `Years/<next year>/predictions_From_<Mon>_<Year>/` folder, update its file paths, and run it. It writes `data_for_<next year>_predictions_from_<Mon><Year>.csv` and a measure-dates file in `Supplemental/measure_dates/`.
3. **Run the CMS scoring code.** Run the CMS R pack (`0 - Data and Measure Standardization`, `1 - First stage_Simple Average of Measure Scores`, `2 - Second Stage_Weighted Average and Categorize Star`) on the new input file, and save its output in `R_CSV_output/`.
4. **Compile the app dataset.** Set `month` and `year` in `ForApp/Generate_Main_DataFrame_For_App/GenerateMainDF.ipynb` and run it to write `ForApp/Output_Data/hosp_stars_dat_from_<Mon>_<Year>.pkl`.
5. **Build the what-if data.** Update the paths in `ForApp/What_Ifs/Generate_data_for_app/generate_data_for_app_what_ifs.ipynb` and run it to write `ForApp/Output_Data/<year>_data_for_whatifs.pkl`.
6. **Update the app.** Copy the new pickle files into the cms-stars app's `dataframe_data/` folder.

When CMS publishes a new release, its input file, scoring code, methodology documents, and output are saved in `Years/<year>/<YYYY-MM>_Stars_Release/`.

## Requirements

- **Python 3.12.** The notebooks use pandas, NumPy, SciPy, scikit-learn, and Matplotlib, and run in Jupyter.
- **R**, to run the CMS R pack (2026 release onward).
- **SAS**, only to rerun the CMS SAS packs for the 2021–2025 releases. Their outputs are already saved in this repository as `.sas7bdat` and `.csv` files, which pandas can read.

The notebooks locate files relative to `~/GitHub/stars-data-builder/`, so the repository is expected to be cloned there.

### External dependencies

- `GenerateMainDF.ipynb` reads hospital characteristics from `~/GitHub/HCRIS-databuilder/GenDat4App_p4.pkl`, produced by the separate HCRIS-databuilder repository (HCRIS: the CMS Healthcare Cost Report Information System).
- Some older notebooks also refer to a local archive of CMS hospital data at `~/Desktop/Rush/CMS_HospitalArchives/`.

## Directory tree

<details><summary>Click to expand</summary>

```
stars-data-builder/
├── README.md
├── LICENSE
├── .gitignore
├── Care_Compare_Data/                     # Raw Care Compare hospital downloads, one folder per release
│   ├── hospitals_10_2020/
│   ├── hospitals_07_2021/
│   ├── hospitals_01_2023/
│   ├── hospitals_04_2023/
│   ├── hospitals_07_2023/
│   ├── hospitals_10_2023/
│   ├── hospitals_11_2023/
│   ├── hospitals_01_2024/
│   ├── hospitals_04_2024/
│   ├── hospitals_07_2024/
│   ├── hospitals_10_2024/
│   ├── hospitals_02_2025/
│   ├── hospitals_04_2025/
│   ├── hospitals_08_2025/
│   ├── hospitals_11_2025/
│   ├── hospitals_05_2026/
│   ├── hospitals_2026-08-13/
│   ├── hospitals_2026-09-30/
│   └── hospitals_2026-11-12/              # Newest; includes manifest.json
├── Years/                                 # Organized by Star Rating release year
│   ├── 2021/
│   │   ├── 2021-04 Stars Release/         # CMS input file, SAS pack, and SAS output
│   │   ├── April2021_RemakeInputFile.ipynb
│   │   ├── Input_File/                    # Rebuilt input file
│   │   ├── SAS_Files_2021/                # SAS pack output tables (actual/, predicted/)
│   │   └── SAS_output/
│   ├── 2022/                              # Same layout as 2021 (July 2022 release)
│   ├── 2023/                              # Same layout, plus 2023-07 Stars Predictions/
│   ├── 2024/
│   │   ├── 2024-07 Stars Release/
│   │   ├── Analyses/                      # Accuracy of 2024 estimates
│   │   ├── Input_File/                    # Input files for 2024 estimates (Apr 2023 – Jan 2024 data)
│   │   ├── Make_Input_Files/              # Notebooks that build those input files
│   │   ├── SAS_Files_2024/
│   │   └── SAS_output/                    # Estimated 2024 star ratings
│   ├── 2025/                              # Same layout as 2024 (estimates from Apr – Oct 2024 data)
│   ├── 2026/
│   │   ├── 2026-05_Stars_Release/         # CMS input file, R pack, R output, methodology PDFs
│   │   ├── predictions_From_Aug_2025/
│   │   └── predictions_From_Nov_2025/
│   └── 2027/
│       ├── predictions_From_May_2026/
│       ├── predictions_From_Aug_2026/
│       └── predictions_From_Nov_2026/
│           ├── Nov_2026_PredictInputFile.ipynb
│           ├── data_for_2027_predictions_from_Nov2026.csv
│           ├── R_pack_for_2027/           # CMS R pack adapted for this run
│           ├── R_CSV_output/              # Estimated 2027 star ratings and domain tables
│           └── Analysis/                  # Checks and comparisons for the Nov 2026 estimates
├── ForApp/                                # Builds the data used by the cms-stars app
│   ├── Generate_Main_DataFrame_For_App/
│   │   ├── GenerateMainDF.ipynb
│   │   └── Analyze_Skew.ipynb
│   ├── What_Ifs/
│   │   ├── Generate_data_for_app/
│   │   │   └── generate_data_for_app_what_ifs.ipynb
│   │   └── Validate_WhatIfs/
│   │       ├── validate_whatif_function.ipynb
│   │       └── What_if_StepByStep.ipynb
│   └── Output_Data/                       # Pickled DataFrames copied into the app
│       ├── hosp_stars_dat_from_May_2026.pkl
│       ├── hosp_stars_dat_from_Aug_2026.pkl
│       ├── hosp_stars_dat_from_Nov_2026.pkl
│       ├── 2026_data_for_whatifs.pkl
│       └── 2027_data_for_whatifs.pkl
└── Supplemental/
    ├── Analyze_Measure_Dates.ipynb
    ├── Compare_Across_Years.ipynb
    ├── CompareOutputs.ipynb
    └── measure_dates/                     # Measure reporting periods for each Care Compare release
```

</details>

## Files and directories

<details><summary>Care_Compare_Data/</summary>

Hospital data downloaded from Care Compare, one folder per download. Folders named `hospitals_<MM>_<YYYY>` hold older downloads with CMS's original file names (e.g., `Complications_and_Deaths-Hospital.csv`). Folders named `hospitals_<YYYY-MM-DD>` hold newer downloads, whose file names begin with the CMS dataset ID and modification date and which include a `manifest.json` listing each dataset. The files used to build the Star Rating input files are Complications and Deaths, Healthcare Associated Infections, Unplanned Hospital Visits, Timely and Effective Care, HCAHPS (the patient experience survey), OAS CAHPS (the outpatient and ambulatory surgery survey), Outpatient Imaging Efficiency, Veterans Health Administration files, and Hospital General Information.
</details>

<details><summary>Years/&lt;year&gt;/&lt;YYYY-MM&gt; Stars Release/</summary>

Files published by CMS for an actual Star Rating release: the "all data" input file (`.sas7bdat` through 2025; `stars_alldata_2026apr.csv` for 2026), the CMS scoring code (`SAS_pack_<year>/` through 2025; `R_pack_2026/` and `R_Pack_2026Apr.zip` for 2026), and its output (`SAS_CSV_output/` or `R_CSV_output/`). The 2026 folder also holds the methodology document (`Star_Rtngs_CompMthdlgy_v5.1.pdf`) and the R pack documentation (`StarRating_RPackDoc_Apr2026.pdf`).
</details>

<details><summary>Years/2021–2023: *_RemakeInputFile.ipynb and *_PrognosticateInputFile.ipynb</summary>

`<Month><Year>_RemakeInputFile.ipynb` rebuilds a past release's input file from Care Compare data, listing at the top the measures used in each domain for that release. `July2023_PrognosticateInputFile.ipynb` builds an input file for estimating a later release. Rebuilt files are saved in `Input_File/`, the SAS pack output tables in `SAS_Files_<year>/`, and the star ratings in `SAS_output/`.
</details>

<details><summary>Years/2024–2025: Make_Input_Files/, Input_File/, SAS_output/, Analyses/</summary>

`Make_Input_Files/` holds one notebook for each Care Compare download used to estimate the release (e.g., `Jan2024_PrognosticateInputFile.ipynb`). Each starts from the column layout of the previous CMS input file and drops measures no longer reported (e.g., OP-2 and OP-3B for 2025). The resulting input files are in `Input_File/`, and the estimated ratings from the SAS pack are in `SAS_output/`. `Analyses/` compares the estimates with the published ratings (`Areas_of_Accuracy*.ipynb`, `Compare_*_outcomes_vs_*_predictions.ipynb`), compares consecutive years' published ratings, and compares the derived input files with one another and with CMS's file (`Compare_derived_input_files.ipynb`).
</details>

<details><summary>Years/2026–2027: predictions_From_&lt;Mon&gt;_&lt;Year&gt;/</summary>

One folder for each Care Compare download used to estimate the upcoming release. Each contains the notebook that builds the input file (`<Mon>_<Year>_PredictInputFile.ipynb`), the input file itself (`data_for_<year>_predictions_from_<Mon><Year>.csv`), and the scoring code and output: `<Mon>_<Year>_SAS_Files/` for the 2026 estimates, and the R pack and `R_CSV_output/` for the 2027 estimates. The 2027 notebooks build one row per hospital (`PROVIDER_ID`), one column per measure, and a denominator column for each measure where the source file provides one (`<measure>_DEN`, or `HAI_k_DEN_PRED` / `HAI_k_DEN_VOL` for healthcare-associated infections). `predictions_From_Nov_2026/Analysis/` holds Python scripts and tables that check the R output against the raw input, and summarize star transitions between the 2026 release and the 2027 estimates.
</details>

<details><summary>ForApp/Generate_Main_DataFrame_For_App/</summary>

`GenerateMainDF.ipynb` compiles the hospital-level dataset used by the app. It loads the star ratings and domain-level standardized scores for each release year (2021–2026 actual, 2027 estimated), the measure-level input files, hospital general information from Care Compare, and hospital characteristics from HCRIS-databuilder, then merges them and writes `ForApp/Output_Data/hosp_stars_dat_from_<Mon>_<Year>.pkl`. The Care Compare download used for the estimates is set by the `month` and `year` variables. `Analyze_Skew.ipynb` examines skew (i.e., asymmetry) in the distributions of the compiled data.
</details>

<details><summary>ForApp/What_Ifs/</summary>

`Generate_data_for_app/generate_data_for_app_what_ifs.ipynb` prepares the measure-level input data for the app's what-if tool, one file for each year offered (currently the 2026 release and the 2027 estimates), and writes `<year>_data_for_whatifs.pkl`. `Validate_WhatIfs/validate_whatif_function.ipynb` checks that the app's Python translation of the CMS methodology produces the same (or highly similar) results as the CMS SAS code, and `What_if_StepByStep.ipynb` walks through the calculation one step at a time.
</details>

<details><summary>ForApp/Output_Data/</summary>

Pickled pandas DataFrames copied into the cms-stars app's `dataframe_data/` folder:

- `hosp_stars_dat_from_<Mon>_<Year>.pkl`: the compiled hospital-level dataset across release years, including the estimates for the upcoming release. The suffix records which Care Compare download the estimates were based on.
- `<year>_data_for_whatifs.pkl`: measure-level input data for the what-if analyses.
</details>

<details><summary>Supplemental/</summary>

`measure_dates/` holds the reporting periods (start and end dates) of each measure in each Care Compare download, written by the input-file notebooks. `Analyze_Measure_Dates.ipynb` loads and compares them. `CompareOutputs.ipynb` and `Compare_Across_Years.ipynb` compare star rating outputs within and across release years.
</details>

<details><summary>.gitignore</summary>

A standard Python template plus project-specific entries for macOS Finder files (`.DS_Store`), Jupyter checkpoints, R session files, SAS listing files, and Microsoft Office lock files. All data files are tracked.
</details>

## License

MIT License. See `LICENSE`.

## Developer

Kenneth J. Locey, PhD. Senior Clinical Data Scientist. Center for Quality, Safety & Value Analytics. Rush University Medical Center.
