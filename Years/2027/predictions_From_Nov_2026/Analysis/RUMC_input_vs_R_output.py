"""
Compare RUMC's row (PROVIDER_ID = 140119) in the 2027 prediction input file
    data_for_2027_predictions_from_Nov2026.csv
with RUMC's rows in the files that R_pack_for_2027 wrote to
    R_CSV_output/

Writes three CSVs into this Analysis folder:
    RUMC_measure_comparison.csv  - one row per measure: input value vs. standardized value
    RUMC_group_comparison.csv    - one row per measure group: measure values vs. group score
    RUMC_summary_comparison.csv  - group scores vs. summary score, peer group and star

Run with:  python3 RUMC_input_vs_R_output.py
"""
from pathlib import Path
import re

import numpy as np
import pandas as pd

pd.set_option('display.width', 250)
pd.set_option('display.max_columns', None)
pd.set_option('display.max_rows', None)

# =============================================================================
# Configuration
# =============================================================================
PROVIDER_ID = 140119          # RUMC
SUFFIX = '2026Nov'            # year + quarter used in R_CSV_output file names
TOL = 1e-6                    # tolerance for "values agree"

ANALYSIS_DIR = Path(__file__).resolve().parent
PRED_DIR = ANALYSIS_DIR.parent
R_OUT = PRED_DIR / 'R_CSV_output'
INPUT_FILE = PRED_DIR / 'data_for_2027_predictions_from_Nov2026.csv'

# group name: (Program 1 output file, group-score column in Star file,
#              measure-count column in Star file, weight column in Star file)
GROUPS = {
    'Mortality': ('Outcome_mortality.csv', 'Std_Outcomes_Mortality_score',
                  'Outcomes_Mortality_cnt', 'weight_Outcomes_Mortality'),
    'Safety of Care': ('Outcome_safety.csv', 'Std_Outcomes_Safety_score',
                       'Outcomes_Safety_cnt', 'weight_Outcomes_Safety'),
    'Readmission': ('Outcome_readmission.csv', 'Std_Outcomes_Readmission_score',
                    'Outcomes_Readmission_cnt', 'weight_Outcomes_Readmission'),
    'Patient Experience': ('PtExp.csv', 'Std_PatientExp_score',
                           'Patient_Experience_cnt', 'weight_PatientExperience'),
    'Timely and Effective Care': ('Process.csv', 'Std_Process_score',
                                  'Process_cnt', 'weight_Process'),
}

# Same rule Program 0 uses to tell measure columns from denominators, etc.
NON_MEASURE = re.compile(r'(_DEN|_PRED|_VOL|_RATE_P|_NUMB_COMP|PROVIDER_ID)$')


# =============================================================================
# Helpers
# =============================================================================
def rumc_row(df, label):
    """Return RUMC's single row from df; stop if it is missing or repeated."""
    rows = df[pd.to_numeric(df['PROVIDER_ID'], errors='coerce') == PROVIDER_ID]
    if len(rows) != 1:
        raise ValueError(f'{label}: expected 1 row for PROVIDER_ID {PROVIDER_ID}, '
                         f'found {len(rows)}')
    return rows.iloc[0]


def num(x):
    return pd.to_numeric(x, errors='coerce')


def agree(a, b):
    """True if both missing, or both present and within TOL."""
    a, b = num(a), num(b)
    if pd.isna(a) and pd.isna(b):
        return True
    if pd.isna(a) or pd.isna(b):
        return False
    return abs(a - b) <= TOL


# =============================================================================
# Read files
# =============================================================================
inp_all = pd.read_csv(INPUT_FILE)
inp = rumc_row(inp_all, INPUT_FILE.name)

std = rumc_row(pd.read_csv(R_OUT / f'Std_data_analysis_{SUFFIX}.csv'), 'Std_data_analysis')
nat = pd.read_csv(R_OUT / f'Measure_average_stddev_{SUFFIX}.csv').set_index('variable')
star = rumc_row(pd.read_csv(R_OUT / f'Star_{SUFFIX}.csv'), 'Star')
reduced = pd.read_csv(R_OUT / f'Hospitals_With_Star_Reduction_{SUFFIX}.csv')
less100 = pd.read_csv(R_OUT / f'Less100_measure_{SUFFIX}.csv')['measure_name'].dropna().tolist()

grp_rows = {g: rumc_row(pd.read_csv(R_OUT / spec[0]), spec[0]) for g, spec in GROUPS.items()}

# Which group each measure was assigned to by Program 0
measure_group = {c[4:]: g for g, r in grp_rows.items() for c in r.index if c.startswith('std_')}


# =============================================================================
# 1. Measures: input value -> standardized value
# =============================================================================
measures = [c for c in inp_all.columns if not NON_MEASURE.search(c)]
m_rows = []
for m in measures:
    raw = num(inp[m])
    dens = [c for c in inp_all.columns if c.startswith(m + '_DEN')]
    den_txt = '; '.join(f'{c}={inp[c]}' for c in dens)

    n = mean = sd = np.nan
    if m in nat.index:
        n, mean, sd = nat.loc[m, 'n'], nat.loc[m, 'mean'], nat.loc[m, 'sd']
    z = (raw - mean) / sd if pd.notna(raw) and pd.notna(sd) and sd != 0 else np.nan

    std_val = num(std['std_' + m]) if ('std_' + m) in std.index else np.nan
    g = measure_group.get(m, 'not used in any group')
    grp_val = num(grp_rows[g]['std_' + m]) if g in grp_rows else np.nan

    if pd.isna(raw) and pd.isna(std_val):
        direction = 'missing in both'
    elif agree(std_val, z):
        direction = 'as is (higher is better)'
    elif agree(std_val, -z):
        direction = 'reversed (lower is better)'
    else:
        direction = 'MISMATCH'

    m_rows.append({
        'measure': m,
        'group': g,
        'excluded_100_or_fewer_hospitals': m in less100,
        'input_value': raw,
        'input_denominators': den_txt,
        'national_n': n,
        'national_mean': mean,
        'national_sd': sd,
        'z_recomputed_from_input': z,
        'std_value_in_Std_data_analysis': std_val,
        'direction_applied': direction,
        'std_value_in_group_file': grp_val,
        'group_file_agrees_with_Std_data': (agree(grp_val, std_val) if g in grp_rows else np.nan),
    })
measure_df = pd.DataFrame(m_rows)


# =============================================================================
# 2. Groups: standardized measure values -> group score
# =============================================================================
g_rows = []
for g, (fname, star_score_col, star_cnt_col, weight_col) in GROUPS.items():
    r = grp_rows[g]
    std_cols = [c for c in r.index if c.startswith('std_')]
    vals = num(r[std_cols])
    n_rep = int(vals.notna().sum())
    avg = vals.mean() if n_rep else np.nan
    g_mean, g_sd = num(r['mean']), num(r['sd'])
    g_score_re = (avg - g_mean) / g_sd if pd.notna(avg) else np.nan
    g_score_file = num(r['grp_score'])
    weight = num(star[weight_col])
    g_score_star = num(star[star_score_col])

    g_rows.append({
        'group': g,
        'measures_in_group': len(std_cols),
        'measures_reported_by_RUMC': n_rep,
        'total_cnt_in_group_file': r['total_cnt'],
        'count_in_Star_file': star[star_cnt_col],
        'meets_3_measure_minimum': n_rep >= 3,
        'avg_std_value_recomputed': avg,
        'score_before_std_in_group_file': num(r['score_before_std']),
        'national_mean_of_group_avg': g_mean,
        'national_sd_of_group_avg': g_sd,
        'group_score_recomputed': g_score_re,
        'group_score_in_group_file': g_score_file,
        'group_score_in_Star_file': g_score_star,
        'weight_in_Star_file': weight,
        'weighted_contribution_to_summary': (weight * g_score_star
                                             if pd.notna(weight) and pd.notna(g_score_star) else 0.0),
        'avg_agrees': agree(avg, r['score_before_std']),
        'group_score_agrees': agree(g_score_re, g_score_file) and agree(g_score_file, g_score_star),
        'count_agrees': n_rep == int(r['total_cnt']) == int(star[star_cnt_col]),
    })
group_df = pd.DataFrame(g_rows)


# =============================================================================
# 3. Summary: group scores -> summary score, peer group, star
# =============================================================================
summary_re = group_df['weighted_contribution_to_summary'].sum()
in_reduced = PROVIDER_ID in set(num(reduced['PROVIDER_ID']))
red_row = reduced[num(reduced['PROVIDER_ID']) == PROVIDER_ID]

summary_items = [
    ('summary_score_recomputed_from_group_scores', summary_re),
    ('summary_score_in_Star_file', num(star['summary_score'])),
    ('summary_score_agrees', agree(summary_re, star['summary_score'])),
    ('groups_with_3_or_more_measures_recomputed', int(group_df['meets_3_measure_minimum'].sum())),
    ('Total_measure_group_cnt_in_Star_file', star['Total_measure_group_cnt']),
    ('MortSafe_Group_cnt_in_Star_file', star['MortSafe_Group_cnt']),
    ('report_indicator_in_Star_file', star['report_indicator']),
    ('peer_group_in_Star_file', star['cnt_grp']),
    ('final_star_in_Star_file', star['star']),
    ('in_Hospitals_With_Star_Reduction_file', in_reduced),
    ('kmeans_star_before_Safety_penalty',
     red_row['original_star'].iloc[0] if in_reduced else star['star']),
]
summary_df = pd.DataFrame(summary_items, columns=['item', 'value'])


# =============================================================================
# Output
# =============================================================================
measure_df.to_csv(ANALYSIS_DIR / 'RUMC_measure_comparison.csv', index=False)
group_df.to_csv(ANALYSIS_DIR / 'RUMC_group_comparison.csv', index=False)
summary_df.to_csv(ANALYSIS_DIR / 'RUMC_summary_comparison.csv', index=False)

print(f'\n=== RUMC ({PROVIDER_ID}): measures ===')
print(measure_df.drop(columns=['input_denominators']).round(4).to_string(index=False))
print(f'\n=== RUMC ({PROVIDER_ID}): groups ===')
print(group_df.round(4).to_string(index=False))
print(f'\n=== RUMC ({PROVIDER_ID}): summary and star ===')
print(summary_df.to_string(index=False))

n_bad = ((measure_df['direction_applied'] == 'MISMATCH').sum()
         + (measure_df['group_file_agrees_with_Std_data'] == False).sum()
         + (~group_df[['avg_agrees', 'group_score_agrees', 'count_agrees']]).sum().sum()
         + (not agree(summary_re, star['summary_score'])))
print(f'\nDisagreements between input and R outputs: {n_bad}')
print(f'CSVs written to {ANALYSIS_DIR}')
