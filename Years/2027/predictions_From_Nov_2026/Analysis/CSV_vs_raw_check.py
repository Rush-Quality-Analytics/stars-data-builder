"""
Independent check of
    Years/2027/predictions_From_Nov_2026/data_for_2027_predictions_from_Nov2026.csv
against the raw Nov 2026 Care Compare files in
    Care_Compare_Data/hospitals_2026-11-12/

It does not use any code from Nov_2026_PredictInputFile.py. It re-reads every
raw file with all values kept as text, applies the intended measure renaming,
x0.01 scaling and ID recoding, and compares every hospital x column value
(measures and denominators) with the CSV.

What it can catch: values lost, altered, mis-scaled, or attached to the wrong
hospital or column; hospitals wrongly added or dropped; repeated raw rows that
disagree; raw text that is not a number.
What it cannot catch: a wrong choice in the measure-to-column mapping or in
the list of x0.01 measures, since it uses the same choices.

Output: prints a summary, and writes
    Analysis/CSV_vs_raw_discrepancies.csv
(header only if nothing is wrong).
"""

import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

pd.set_option('display.max_rows', None)
pd.set_option('display.max_columns', None)
pd.set_option('display.width', 200)

# =============================================================================
# Paths and settings
# =============================================================================
STARS_DIR = Path('~/GitHub/stars-data-builder').expanduser()
RAW_DIR = STARS_DIR / 'Care_Compare_Data' / 'hospitals_2026-11-12'
PRED_DIR = STARS_DIR / 'Years' / '2027' / 'predictions_From_Nov_2026'
CSV_FILE = PRED_DIR / 'data_for_2027_predictions_from_Nov2026.csv'
OUT_FILE = PRED_DIR / 'Analysis' / 'CSV_vs_raw_discrepancies.csv'

# Raw text treated as "no value".
PLACEHOLDERS = {'', 'Not Available', 'Not Applicable'}

# Relative tolerance for comparing numbers (only guards against float rounding).
REL_TOL = 1e-9

# Measures reported as percentages in Care Compare; x0.01 in the CSV.
PERCENT_MEASURES = {
    'READM_30_HIP_KNEE', 'READM_30_COPD', 'READM_30_CABG',
    'MORT_30_AMI', 'MORT_30_CABG', 'MORT_30_COPD', 'MORT_30_HF',
    'MORT_30_PN', 'MORT_30_STK',
    'COMP_HIP_KNEE', 'OP_10', 'OP_22', 'OP_23', 'OP_29', 'IMM_3', 'SEP_1',
    'SAFE_USE_OF_OPIOIDS', 'Hybrid_HWR', 'Hybrid_HWM_RSMR',
}

# =============================================================================
# Raw files: raw measure ID -> CSV column name
# =============================================================================
hai_map = {}
for k in range(1, 7):
    hai_map.update({f'HAI_{k}_SIR': f'HAI_{k}',
                    f'HAI_{k}_ELIGCASES': f'HAI_{k}_DEN_PRED',
                    f'HAI_{k}_DOPC': f'HAI_{k}_DEN_VOL'})

uhv_ids = ['EDAC_30_AMI', 'EDAC_30_HF', 'EDAC_30_PN', 'OP_32', 'OP_35_ADM',
           'OP_35_ED', 'OP_36', 'READM_30_CABG', 'READM_30_COPD',
           'READM_30_HIP_KNEE', 'Hybrid_HWR']

cad_map = {m: m for m in ['MORT_30_AMI', 'MORT_30_CABG', 'MORT_30_COPD',
                          'MORT_30_HF', 'MORT_30_PN', 'MORT_30_STK',
                          'COMP_HIP_KNEE']}
cad_map.update({'PSI_90': 'PSI_90_SAFETY', 'Hybrid_HWM': 'Hybrid_HWM_RSMR'})

tec_map = {'IMM_3': 'IMM_3', 'OP_18b': 'OP_18B', 'OP_22': 'OP_22',
           'OP_23': 'OP_23', 'OP_29': 'OP_29', 'SEP_1': 'SEP_1',
           'SAFE_USE_OF_OPIOIDS': 'SAFE_USE_OF_OPIOIDS'}

va_map = {'IMM-3': 'IMM_3', 'OP-18b': 'OP_18B', 'OP-22': 'OP_22',
          'OP-23': 'OP_23', 'OP-29': 'OP_29', 'SEP-1': 'SEP_1',
          'SAFE_USE_OF_OPIOIDS': 'SAFE_USE_OF_OPIOIDS'}

hcahps_ids = ['H_COMP_1_LINEAR_SCORE', 'H_COMP_2_LINEAR_SCORE',
              'H_COMP_3_LINEAR_SCORE', 'H_COMP_5_LINEAR_SCORE',
              'H_COMP_6_LINEAR_SCORE', 'H_COMP_8_LINEAR_SCORE',
              'H_COMP_9_LINEAR_SCORE', 'H_CLEAN_LINEAR_SCORE',
              'H_SYMP_LINEAR_SCORE', 'H_HSP_RATING_LINEAR_SCORE',
              'H_RECMND_LINEAR_SCORE']

oas_map = {'O_COMP_1_LINEAR_SCORE': 'O-COMP-1',
           'O_COMP_2_LINEAR_SCORE': 'O-COMP-2',
           'O_COMP_3_LINEAR_SCORE': 'O-COMP-3',
           'O_PATIENT_RATE_LINEAR_SCORE': 'O-PATIENT-RATE',
           'O_PATIENT_REC_LINEAR_SCORE': 'O-PATIENT-REC'}

SOURCES = [
    dict(file='77hc-ibv8_2026-10-19_Healthcare_Associated_Infections-Hospital.csv',
         measure_col='Measure ID', value_col='Score', den_col=None,
         measures=hai_map),
    dict(file='632h-zaca_2026-10-20_Unplanned_Hospital_Visits-Hospital.csv',
         measure_col='Measure ID', value_col='Score', den_col='Denominator',
         measures={m: m for m in uhv_ids}),
    dict(file='ynj2-r877_2026-10-20_Complications_and_Deaths-Hospital.csv',
         measure_col='Measure ID', value_col='Score', den_col='Denominator',
         measures=cad_map),
    dict(file='yv7e-xc69_2026-10-19_Timely_and_Effective_Care-Hospital.csv',
         measure_col='Measure ID', value_col='Score', den_col='Sample',
         measures=tec_map),
    dict(file='ptds-r8im_2026-10-29_VA_TE_2.csv',
         measure_col='Measure ID', value_col='Score', den_col='Sample',
         measures=va_map),
    dict(file='dgck-syfz_2026-10-19_HCAHPS-Hospital.csv',
         measure_col='HCAHPS Measure ID', value_col='HCAHPS Linear Mean Value',
         den_col=None, measures={m: m for m in hcahps_ids}),
    dict(file='yizn-abxn_2026-10-19_OQR_OAS_CAHPS_BY_HOSPITAL.csv',
         measure_col='OAS CAHPS Measure ID',
         value_col='OAS CAHPS Linear Mean Value', den_col=None,
         measures=oas_map),
    dict(file='wkfw-kthe_2026-10-19_Outpatient_Imaging_Efficiency-Hospital.csv',
         measure_col='Measure ID', value_col='Score', den_col=None,
         measures={'OP-10': 'OP_10'}),
]

KEY = ['PROVIDER_ID', 'column']
issues = []   # rows for the discrepancies file


def clean_text(s):
    return s.str.replace('\t', '', regex=False).str.strip()


def open_raw(path):
    """Return a readable source for a raw Care Compare file that may be zipped
    (<name>.csv.zip). Skips the hidden __MACOSX copy that Mac zips include."""
    path = Path(path)
    if not path.exists() and Path(str(path) + '.zip').exists():
        path = Path(str(path) + '.zip')
    if path.suffix != '.zip':
        return path
    z = zipfile.ZipFile(path)
    names = [n for n in z.namelist() if n.endswith('.csv') and not n.startswith('__MACOSX')]
    if len(names) != 1:
        raise ValueError(f'{path.name}: expected 1 CSV inside, found {names}')
    return z.open(names[0])


# =============================================================================
# 1. Read raw files into one long table: hospital x column x raw text
# =============================================================================
print('=== Reading raw files ===')
parts = []
for src in SOURCES:
    df = pd.read_csv(open_raw(RAW_DIR / src['file']), dtype=str, keep_default_na=False)
    mid = clean_text(df[src['measure_col']])
    keep = mid.isin(src['measures'])
    df, mid = df[keep], mid[keep]
    for m in src['measures']:
        if m not in set(mid):
            print(f'  WARNING: {m} not found in {src["file"]}')
    col = mid.map(src['measures'])
    parts.append(pd.DataFrame({'id_raw': df['Facility ID'], 'column': col,
                               'raw': df[src['value_col']], 'source': src['file']}))
    if src['den_col']:
        parts.append(pd.DataFrame({'id_raw': df['Facility ID'], 'column': col + '_DEN',
                                   'raw': df[src['den_col']], 'source': src['file']}))
    print(f'  {src["file"]}: {keep.sum():,} rows used')
raw = pd.concat(parts, ignore_index=True)

# =============================================================================
# 2. Hospital IDs: pad to 6 characters, 'F' ending -> '666666', then integer
# =============================================================================
ids = clean_text(raw['id_raw'])
blank = ids == ''
ids = ids.str.zfill(6)
ends_f = ids.str.endswith('F')
ids = ids.where(~ends_f, ids.str[:-1] + '666666')
num_ids = pd.to_numeric(ids, errors='coerce')
bad = blank | num_ids.isna()
if bad.any():
    print(f'  WARNING: {bad.sum()} raw rows with a blank or non-numeric ID')
    for _, r in raw[bad].iterrows():
        issues.append({'PROVIDER_ID': r['id_raw'], 'column': r['column'],
                       'status': 'RAW ID BLANK OR NOT NUMERIC', 'raw_text': r['raw'],
                       'expected_value': np.nan, 'csv_value': np.nan,
                       'source_file': r['source']})
raw = raw[~bad].copy()
raw['PROVIDER_ID'] = num_ids[~bad].astype('int64')

# =============================================================================
# 3. Raw values: placeholders -> missing; text -> number; x0.01 where needed
# =============================================================================
txt = clean_text(raw['raw'])
is_ph = txt.isin(PLACEHOLDERS)
val = pd.to_numeric(txt.where(~is_ph), errors='coerce')
not_num = ~is_ph & val.isna()
if not_num.any():
    print(f'  NOTE: {not_num.sum()} raw values are text other than the placeholders; '
          f'examples: {txt[not_num].unique()[:10].tolist()}')
    for _, r in raw[not_num].iterrows():
        issues.append({'PROVIDER_ID': r['PROVIDER_ID'], 'column': r['column'],
                       'status': 'RAW TEXT NOT A NUMBER', 'raw_text': r['raw'],
                       'expected_value': np.nan, 'csv_value': np.nan,
                       'source_file': r['source']})
pct = raw['column'].isin(PERCENT_MEASURES)
raw['value'] = val.where(~pct, val * 0.01)

# =============================================================================
# 4. One expected value per hospital x column (flag repeated rows that disagree)
# =============================================================================
n_rep = raw.duplicated(KEY, keep=False).sum()
print(f'  {n_rep} raw rows share a hospital x column with another row')

nonnull = raw[raw['value'].notna()]
distinct = nonnull.drop_duplicates(KEY + ['value'])
n_vals = distinct.groupby(KEY).size().rename('n_values').reset_index()
conflicts = distinct.merge(n_vals[n_vals['n_values'] > 1], on=KEY)
if len(conflicts):
    print(f'  WARNING: {conflicts[KEY].drop_duplicates().shape[0]} hospital x column '
          f'pairs have repeated raw rows with DIFFERENT values')
    for _, r in conflicts.iterrows():
        issues.append({'PROVIDER_ID': r['PROVIDER_ID'], 'column': r['column'],
                       'status': 'RAW ROWS DISAGREE', 'raw_text': r['raw'],
                       'expected_value': r['value'], 'csv_value': np.nan,
                       'source_file': r['source']})

first_valid = distinct.drop_duplicates(KEY, keep='first')[KEY + ['value', 'raw', 'source']]
all_keys = raw.drop_duplicates(KEY)[KEY + ['raw', 'source']]
expected = all_keys.merge(first_valid, on=KEY, how='left', suffixes=('_any', ''))
expected['raw'] = expected['raw'].fillna(expected['raw_any'])
expected['source'] = expected['source'].fillna(expected['source_any'])
expected = expected.drop(columns=['raw_any', 'source_any'])

is_den = expected['column'].str.contains('_DEN', regex=False)
hosp_with_values = set(expected.loc[~is_den & expected['value'].notna(), 'PROVIDER_ID'])
print(f'  {len(hosp_with_values):,} hospitals have at least one raw measure value')

# =============================================================================
# 5. Read the CSV
# =============================================================================
print('\n=== Reading CSV ===')
csv = pd.read_csv(CSV_FILE)
n_dup = csv['PROVIDER_ID'].duplicated().sum()
print(f'  {len(csv):,} hospitals, {csv.shape[1] - 1} columns; '
      f'{n_dup} duplicated PROVIDER_IDs')
if n_dup:
    print('  WARNING: duplicated PROVIDER_IDs in CSV')
csv_cols = [c for c in csv.columns if c != 'PROVIDER_ID']
non_numeric = [c for c in csv_cols if not pd.api.types.is_numeric_dtype(csv[c])]
if non_numeric:
    print(f'  WARNING: non-numeric CSV columns: {non_numeric}')
csv_ids = set(csv['PROVIDER_ID'])
csv_long = csv.melt(id_vars='PROVIDER_ID', value_vars=csv_cols,
                    var_name='column', value_name='csv_value')
csv_long['csv_value'] = pd.to_numeric(csv_long['csv_value'], errors='coerce')

# =============================================================================
# 6. Columns and hospitals
# =============================================================================
print('\n=== Columns ===')
raw_cols = set(expected['column'])
only_raw = sorted(raw_cols - set(csv_cols))
only_csv = sorted(set(csv_cols) - raw_cols)
for c in only_raw:
    n = expected.loc[(expected['column'] == c) & expected['value'].notna()].shape[0]
    print(f'  In raw files but not in CSV: {c} ({n} non-missing raw values)')
for c in only_csv:
    print(f'  WARNING: in CSV but not in raw files: {c}')
if not only_raw and not only_csv:
    print('  Same columns in both')

print('\n=== Hospitals ===')
csv_not_raw = sorted(csv_ids - hosp_with_values)
raw_not_csv = sorted(hosp_with_values - csv_ids)
print(f'  In CSV but with no raw measure value: {len(csv_not_raw)} {csv_not_raw[:20]}')
print(f'  With a raw measure value but not in CSV: {len(raw_not_csv)} {raw_not_csv[:20]}')
for p in csv_not_raw:
    issues.append({'PROVIDER_ID': p, 'column': '', 'status': 'HOSPITAL IN CSV, NOT IN RAW',
                   'raw_text': '', 'expected_value': np.nan, 'csv_value': np.nan,
                   'source_file': ''})
for p in raw_not_csv:
    issues.append({'PROVIDER_ID': p, 'column': '', 'status': 'HOSPITAL MISSING FROM CSV',
                   'raw_text': '', 'expected_value': np.nan, 'csv_value': np.nan,
                   'source_file': ''})

# =============================================================================
# 7. Value-by-value comparison
# =============================================================================
print('\n=== Values ===')
m = expected.merge(csv_long, on=KEY, how='outer')
exp_v, csv_v = m['value'], m['csv_value']
both = exp_v.notna() & csv_v.notna()
close = both & np.isclose(exp_v.fillna(0), csv_v.fillna(0), rtol=REL_TOL, atol=0)
exp_only = exp_v.notna() & csv_v.isna()
dropped_den = (exp_only & ~m['PROVIDER_ID'].isin(csv_ids)
               & ~m['PROVIDER_ID'].isin(hosp_with_values)
               & m['column'].str.contains('_DEN', regex=False))

status = pd.Series('both missing', index=m.index)
status.loc[both & close] = 'match'
status.loc[both & ~close] = 'VALUE DIFFERS'
status.loc[exp_only & ~dropped_den] = 'MISSING FROM CSV'
status.loc[dropped_den] = 'denominator of dropped hospital (expected)'
status.loc[exp_v.isna() & csv_v.notna()] = 'IN CSV, NOT IN RAW'
m['status'] = status

print(pd.crosstab(m['column'], m['status'], margins=True, margins_name='TOTAL').to_string())

bad_status = ['VALUE DIFFERS', 'MISSING FROM CSV', 'IN CSV, NOT IN RAW']
bad_rows = m[m['status'].isin(bad_status)]
for _, r in bad_rows.iterrows():
    issues.append({'PROVIDER_ID': r['PROVIDER_ID'], 'column': r['column'],
                   'status': r['status'], 'raw_text': r['raw'],
                   'expected_value': r['value'], 'csv_value': r['csv_value'],
                   'source_file': r['source']})

# =============================================================================
# 8. Verdict and output file
# =============================================================================
cols_out = ['PROVIDER_ID', 'column', 'status', 'raw_text',
            'expected_value', 'csv_value', 'source_file']
issues_df = pd.DataFrame(issues, columns=cols_out)
OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
issues_df.to_csv(OUT_FILE, index=False)

n_match = int((m['status'] == 'match').sum())
print('\n=== Verdict ===')
print(f'  {n_match:,} values compared and matched')
if issues_df.empty and not only_csv and not n_dup and not non_numeric:
    print('  PASS: every value in the CSV matches the raw files, for the right '
          'hospital and column.')
else:
    print(f'  REVIEW: {len(issues_df)} rows written to {OUT_FILE}')
    print(issues_df['status'].value_counts().to_string())
