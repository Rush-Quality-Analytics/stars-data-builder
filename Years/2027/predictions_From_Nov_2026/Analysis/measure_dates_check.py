"""
Check every entry in a measure-dates file against the Start Date / End Date
in the raw Care Compare files it is meant to describe.

Default: Supplemental/measure_dates/11_2025_measure_dates.csv
         vs Care_Compare_Data/hospitals_11_2025/
Change DATES_FILE and RAW_DIR below to check another release.

Prints one line per measure (OK / DIFFERENT / NOT IN RAW FILES) and writes
Analysis/measure_dates_check_<name of dates file>.csv
"""

import zipfile
from pathlib import Path

import pandas as pd

pd.set_option('display.max_rows', None)
pd.set_option('display.width', 200)

STARS_DIR = Path('~/GitHub/stars-data-builder').expanduser()
DATES_FILE = STARS_DIR / 'Supplemental' / 'measure_dates' / '11_2025_measure_dates.csv'
RAW_DIR = STARS_DIR / 'Care_Compare_Data' / 'hospitals_11_2025'
OUT_FILE = (STARS_DIR / 'Years' / '2027' / 'predictions_From_Nov_2026' / 'Analysis'
            / f'measure_dates_check_{DATES_FILE.stem}.csv')

# Raw hospital-level files and the column holding the measure ID.
# Matched by the end of the file name, so prefixed names (e.g. '77hc-ibv8_..._')
# also work. Files for REH / PCH facilities are skipped.
SOURCES = {
    'Healthcare_Associated_Infections-Hospital.csv': 'Measure ID',
    'Unplanned_Hospital_Visits-Hospital.csv': 'Measure ID',
    'Complications_and_Deaths-Hospital.csv': 'Measure ID',
    'Timely_and_Effective_Care-Hospital.csv': 'Measure ID',
    'HCAHPS-Hospital.csv': 'HCAHPS Measure ID',
    'OQR_OAS_CAHPS_BY_HOSPITAL.csv': 'OAS CAHPS Measure ID',
    'Outpatient_Imaging_Efficiency-Hospital.csv': 'Measure ID',
}

# Names used in dates files for OAS CAHPS measures -> raw measure IDs.
OAS_NAMES = {'O-COMP-1': 'O_COMP_1_LINEAR_SCORE',
             'O-COMP-2': 'O_COMP_2_LINEAR_SCORE',
             'O-COMP-3': 'O_COMP_3_LINEAR_SCORE',
             'O-PATIENT-RATE': 'O_PATIENT_RATE_LINEAR_SCORE',
             'O-PATIENT-REC': 'O_PATIENT_REC_LINEAR_SCORE'}


def find_file(suffix):
    hits = [p for p in RAW_DIR.iterdir()
            if p.name.endswith((suffix, suffix + '.zip'))
            and not p.name.startswith(('REH_', 'PCH_'))]
    if len(hits) != 1:
        raise FileNotFoundError(f'{suffix}: expected 1 file in {RAW_DIR}, found {[h.name for h in hits]}')
    return hits[0]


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


# Raw dates: measure ID -> set of (start, end), and the file each came from
raw_rows = []
for suffix, mcol in SOURCES.items():
    path = find_file(suffix)
    df = pd.read_csv(open_raw(path), dtype=str, keep_default_na=False,
                     usecols=[mcol, 'Start Date', 'End Date'])
    df = df.rename(columns={mcol: 'Measure ID'}).drop_duplicates()
    df['raw_file'] = path.name
    raw_rows.append(df)
raw = pd.concat(raw_rows, ignore_index=True)
for c in raw.columns:
    raw[c] = raw[c].str.strip()

dates = pd.read_csv(DATES_FILE, dtype=str, keep_default_na=False)
for c in dates.columns:
    dates[c] = dates[c].str.strip()

rows = []
for mid in dates['Measure ID'].drop_duplicates():
    if mid == '':
        continue
    want = set(map(tuple, dates.loc[dates['Measure ID'] == mid, ['Start Date', 'End Date']].values))
    r = raw[raw['Measure ID'] == OAS_NAMES.get(mid, mid)]
    have = set(map(tuple, r[['Start Date', 'End Date']].values))
    if r.empty:
        status = 'NOT IN RAW FILES'
    elif want == have:
        status = 'OK'
    else:
        status = 'DIFFERENT'
    rows.append({'Measure ID': mid,
                 'dates_file': '; '.join(f'{a} - {b}' for a, b in sorted(want)),
                 'raw_files': '; '.join(f'{a} - {b}' for a, b in sorted(have)),
                 'status': status,
                 'raw_file': '; '.join(sorted(set(r['raw_file'])))})

out = pd.DataFrame(rows)
print(f'Dates file: {DATES_FILE}')
print(f'Raw folder: {RAW_DIR}\n')
print(out.to_string(index=False))
print('\n' + out['status'].value_counts().to_string())

OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
out.to_csv(OUT_FILE, index=False)
print(f'\nWritten to {OUT_FILE}')
