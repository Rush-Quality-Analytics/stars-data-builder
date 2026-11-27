"""
Compare 2026 ACTUAL Overall Star Ratings (official CMS release, May 2026)
with 2027 PREDICTED ratings (R_pack_for_2027 run on Nov 2026 Care Compare data).

Part A - RUMC (PROVIDER_ID 140119), 2026 actual vs 2027 predicted:
    RUMC_2026_vs_2027_measures.csv  one row per measure (used in either year): raw value,
                                    national mean/SD, z-score, and contribution to the
                                    summary score in each year
    RUMC_2026_vs_2027_groups.csv    one row per measure group: group score, weight and
                                    contribution to the summary score in each year
    RUMC_2026_vs_2027_summary.csv   summary score, peer group, star, and the summary-score
                                    range of each star cluster in RUMC's peer group

Part B - all hospitals, 2026 actual star -> 2027 predicted star:
    Star_transitions_counts_final.csv            counts (2027 = after Safety penalty)
    Star_transitions_rowpct_final.csv            % of each 2026 star level
    Star_transitions_counts_before_penalty.csv   counts (2027 = k-means star, before penalty)
    Star_transitions_rowpct_before_penalty.csv   % of each 2026 star level
    Star_2026_5star_predicted_3_or_lower.csv     2026 5-star hospitals predicted <= 3 stars

Notes
- Contribution of a measure to the summary score:
      summary = sum over groups g of  w_g * (avg_g - mean_g) / sd_g
  where avg_g is the hospital's average of its standardized measure values in group g,
  and mean_g, sd_g are the national mean and SD of those averages. So measure m in group g
  contributes  w_g * z_m / (n_g * sd_g)  (n_g = number of measures the hospital reports in
  g), and each group adds a constant  -w_g * mean_g / sd_g.  These pieces sum exactly to
  the summary score; the script checks this.
- "k-means star" = the star from clustering, before the Safety rule.
    2027: taken from Hospitals_With_Star_Reduction_2026Nov.csv (original_star).
    2026: the 2026 4-star cap moved some 5-star-cluster hospitals to 4 stars. They are
          recovered as 4-star hospitals whose summary score is >= the lowest summary score
          among 5-star hospitals in the same peer group.
- PROVIDER_IDs are standardized the same way as in Nov_2026_PredictInputFile.py
  (6 characters, trailing 'F' -> '666666', then numeric) so both years line up.

Run with:  python3 RUMC_2026_vs_Nov2026.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

pd.set_option('display.width', 250)
pd.set_option('display.max_columns', None)
pd.set_option('display.max_rows', None)

# =============================================================================
# Configuration
# =============================================================================
RUMC_ID = 140119
TOL = 1e-6

ANALYSIS_DIR = Path(__file__).resolve().parent
PRED_DIR = ANALYSIS_DIR.parent                         # .../Years/2027/predictions_From_Nov_2026
YEARS_DIR = PRED_DIR.parent.parent                     # .../Years
REL_2026 = YEARS_DIR / '2026' / '2026-05_Stars_Release'

YEARS = {
    '2026': dict(label='2026 actual',
                 input=REL_2026 / 'stars_alldata_2026apr.csv',
                 rout=REL_2026 / 'R_CSV_output', sfx='2026apr', reduction=None),
    '2027': dict(label='2027 predicted',
                 input=PRED_DIR / 'data_for_2027_predictions_from_Nov2026.csv',
                 rout=PRED_DIR / 'R_CSV_output', sfx='2026Nov',
                 reduction='Hospitals_With_Star_Reduction_2026Nov.csv'),
}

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

STAR_ORDER = ['1 star', '2 star', '3 star', '4 star', '5 star', 'not rated', 'not in file']


# =============================================================================
# Helpers
# =============================================================================
def num(x):
    return pd.to_numeric(x, errors='coerce')


def norm_id(x):
    s = str(x).strip()
    if s.endswith('.0'):
        s = s[:-2]
    s = s.zfill(6)
    if s.endswith('F'):
        s = s[:-1] + '666666'
    return pd.to_numeric(s, errors='coerce')


def read(path):
    df = pd.read_csv(path, dtype={'PROVIDER_ID': str})
    df['PID'] = df['PROVIDER_ID'].map(norm_id)
    return df


def rumc(df, label):
    rows = df[df['PID'] == RUMC_ID]
    if len(rows) != 1:
        raise ValueError(f'{label}: expected 1 row for RUMC ({RUMC_ID}), found {len(rows)}')
    return rows.iloc[0]


def agree(a, b):
    a, b = num(a), num(b)
    if pd.isna(a) and pd.isna(b):
        return True
    if pd.isna(a) or pd.isna(b):
        return False
    return abs(a - b) <= TOL


def star_label(v):
    return 'not rated' if pd.isna(v) else f'{int(v)} star'


# =============================================================================
# Load both years
# =============================================================================
def load(cfg):
    Y = dict(cfg)
    Y['inp'] = read(cfg['input'])
    Y['nat'] = pd.read_csv(cfg['rout'] / f"Measure_average_stddev_{cfg['sfx']}.csv").set_index('variable')
    Y['star'] = read(cfg['rout'] / f"Star_{cfg['sfx']}.csv")
    Y['groups'] = {g: read(cfg['rout'] / spec[0]) for g, spec in GROUPS.items()}

    st = Y['star']
    st['star'] = num(st['star'])
    st['summary_score'] = num(st['summary_score'])
    st['kstar'] = st['star']
    if cfg['reduction'] is not None:
        red = read(cfg['rout'] / cfg['reduction'])
        orig = red.set_index('PID')['original_star']
        hit = st['PID'].isin(orig.index)
        st.loc[hit, 'kstar'] = st.loc[hit, 'PID'].map(orig).astype(float)
        Y['reduced_ids'] = set(orig.index)
    else:
        rated = st[st['report_indicator'] == 1]
        min5 = rated[rated['star'] == 5].groupby('cnt_grp')['summary_score'].min()
        capped = ((st['report_indicator'] == 1) & (st['star'] == 4)
                  & (st['summary_score'] >= st['cnt_grp'].map(min5)))
        st.loc[capped, 'kstar'] = 5.0
        Y['reduced_ids'] = set(st.loc[capped, 'PID'])
    return Y


D = {k: load(v) for k, v in YEARS.items()}


# =============================================================================
# Part A - RUMC
# =============================================================================
def rumc_breakdown(Y):
    """Per-measure and per-group pieces of RUMC's summary score for one year."""
    s = rumc(Y['star'], f"Star ({Y['label']})")
    inp = rumc(Y['inp'], f"input ({Y['label']})")
    meas, grps = {}, {}
    for g, (fname, score_col, cnt_col, w_col) in GROUPS.items():
        r = rumc(Y['groups'][g], f"{fname} ({Y['label']})")
        std_cols = [c for c in r.index if c.startswith('std_')]
        zs = num(r[std_cols])
        n = int(zs.notna().sum())
        w = num(s[w_col])
        gm, gsd = num(r['mean']), num(r['sd'])
        gscore = num(r['grp_score'])
        usable = n > 0 and pd.notna(w) and pd.notna(gsd) and gsd != 0
        m_sum = 0.0
        for c in std_cols:
            m = c[4:]
            z = num(r[c])
            contrib = w * z / (n * gsd) if usable and pd.notna(z) else np.nan
            if pd.notna(contrib):
                m_sum += contrib
            raw = num(inp[m]) if m in inp.index else np.nan
            mean = Y['nat'].loc[m, 'mean'] if m in Y['nat'].index else np.nan
            sd = Y['nat'].loc[m, 'sd'] if m in Y['nat'].index else np.nan
            meas[m] = dict(group=g, raw=raw, nat_mean=mean, nat_sd=sd, z=z, contrib=contrib)
        offset = -w * gm / gsd if usable else 0.0
        g_contrib = w * gscore if usable and pd.notna(gscore) else 0.0
        grps[g] = dict(n=n, avg=zs.mean() if n else np.nan, nat_mean_avg=gm, nat_sd_avg=gsd,
                       score=gscore, weight=w, contrib=g_contrib, offset=offset,
                       pieces_agree=agree(m_sum + offset, g_contrib))
    summary = dict(summary=num(s['summary_score']), star=s['star'], kstar=s['kstar'],
                   peer=s['cnt_grp'], report=s['report_indicator'],
                   reduced=RUMC_ID in Y['reduced_ids'],
                   groups_sum=sum(v['contrib'] for v in grps.values()))
    return meas, grps, summary


A = {k: rumc_breakdown(D[k]) for k in D}
(m26, g26, s26), (m27, g27, s27) = A['2026'], A['2027']

# Measures
rows = []
for m in list(m26) + [x for x in m27 if x not in m26]:
    a, b = m26.get(m, {}), m27.get(m, {})
    status = ('both years' if a and b else 'dropped for 2027' if a else 'new for 2027')
    rows.append({
        'measure': m, 'status': status,
        'group': a.get('group', b.get('group')),
        'raw_2026': a.get('raw', np.nan), 'raw_2027': b.get('raw', np.nan),
        'nat_mean_2026': a.get('nat_mean', np.nan), 'nat_mean_2027': b.get('nat_mean', np.nan),
        'nat_sd_2026': a.get('nat_sd', np.nan), 'nat_sd_2027': b.get('nat_sd', np.nan),
        'z_2026': a.get('z', np.nan), 'z_2027': b.get('z', np.nan),
        'contrib_2026': a.get('contrib', np.nan), 'contrib_2027': b.get('contrib', np.nan),
    })
mdf = pd.DataFrame(rows)
mdf['z_change'] = mdf['z_2027'] - mdf['z_2026']
mdf['contrib_change'] = mdf['contrib_2027'].fillna(0) - mdf['contrib_2026'].fillna(0)
mdf = mdf.sort_values('contrib_change').reset_index(drop=True)

# Groups
rows = []
for g in GROUPS:
    a, b = g26[g], g27[g]
    rows.append({
        'group': g,
        'n_measures_2026': a['n'], 'n_measures_2027': b['n'],
        'avg_z_2026': a['avg'], 'avg_z_2027': b['avg'],
        'nat_mean_of_avg_2026': a['nat_mean_avg'], 'nat_mean_of_avg_2027': b['nat_mean_avg'],
        'nat_sd_of_avg_2026': a['nat_sd_avg'], 'nat_sd_of_avg_2027': b['nat_sd_avg'],
        'group_score_2026': a['score'], 'group_score_2027': b['score'],
        'weight_2026': a['weight'], 'weight_2027': b['weight'],
        'contrib_2026': a['contrib'], 'contrib_2027': b['contrib'],
        'contrib_change': b['contrib'] - a['contrib'],
        'pieces_sum_check_2026': a['pieces_agree'], 'pieces_sum_check_2027': b['pieces_agree'],
    })
gdf = pd.DataFrame(rows)

# Summary + star cluster ranges in RUMC's peer group
def cluster_ranges(Y, peer):
    st = Y['star']
    p = st[(st['report_indicator'] == 1) & (st['cnt_grp'] == peer)]
    return p.groupby('kstar')['summary_score'].agg(['count', 'min', 'max'])

items = []
for k, s in [('2026', s26), ('2027', s27)]:
    lab = YEARS[k]['label']
    rng = cluster_ranges(D[k], s['peer'])
    items += [
        (lab, 'summary_score', s['summary']),
        (lab, 'summary_recomputed_from_groups', s['groups_sum']),
        (lab, 'summary_agrees', agree(s['summary'], s['groups_sum'])),
        (lab, 'peer_group', s['peer']),
        (lab, 'kmeans_star_before_Safety_rule', s['kstar']),
        (lab, 'final_star', s['star']),
        (lab, 'affected_by_Safety_rule', s['reduced']),
    ]
    for ks, r in rng.iterrows():
        items.append((lab, f'peer-group {int(ks)}-star cluster: n / min / max summary',
                      f"{int(r['count'])} / {r['min']:.4f} / {r['max']:.4f}"))
    nxt = int(s['kstar']) + 1 if pd.notna(s['kstar']) else None
    if nxt in rng.index:
        items.append((lab, f'gap to lowest {nxt}-star summary score', rng.loc[nxt, 'min'] - s['summary']))
sdf = pd.DataFrame(items, columns=['year', 'item', 'value'])


# =============================================================================
# Part B - all hospitals: 2026 actual star -> 2027 predicted star
# =============================================================================
s1 = D['2026']['star'][['PID', 'star', 'summary_score', 'cnt_grp']].rename(
    columns={'star': 'star_2026', 'summary_score': 'summary_2026', 'cnt_grp': 'peer_2026'})
s2 = D['2027']['star'][['PID', 'star', 'kstar', 'summary_score', 'cnt_grp']].rename(
    columns={'star': 'star_2027', 'kstar': 'kstar_2027', 'summary_score': 'summary_2027',
             'cnt_grp': 'peer_2027'})
both = s1.merge(s2, on='PID', how='outer', indicator=True)
in26 = both['_merge'].isin(['both', 'left_only'])
in27 = both['_merge'].isin(['both', 'right_only'])
both['from_2026'] = np.where(in26, both['star_2026'].map(star_label), 'not in file')
both['to_2027_final'] = np.where(in27, both['star_2027'].map(star_label), 'not in file')
both['to_2027_before_penalty'] = np.where(in27, both['kstar_2027'].map(star_label), 'not in file')
both['safety_penalty_2027'] = both['PID'].isin(D['2027']['reduced_ids'])


def transitions(col):
    ct = pd.crosstab(both['from_2026'], both[col])
    ct = ct.reindex(index=[s for s in STAR_ORDER if s in ct.index],
                    columns=[s for s in STAR_ORDER if s in ct.columns], fill_value=0)
    pct = ct.div(ct.sum(axis=1), axis=0) * 100
    ct['Total'] = ct.sum(axis=1)
    ct.loc['Total'] = ct.sum(axis=0)
    pct['Total'] = pct.sum(axis=1)
    ct.index.name = pct.index.name = '2026 actual \\ 2027 predicted'
    return ct, pct.round(1)


ct_final, pct_final = transitions('to_2027_final')
ct_pre, pct_pre = transitions('to_2027_before_penalty')

drop5 = both[(both['star_2026'] == 5) & (both['star_2027'] <= 3)].copy()
drop5['is_RUMC'] = drop5['PID'] == RUMC_ID
drop5 = drop5.drop(columns=['_merge', 'from_2026', 'to_2027_final', 'to_2027_before_penalty'])
drop5 = drop5.sort_values(['star_2027', 'summary_2027']).rename(columns={'PID': 'PROVIDER_ID'})


# =============================================================================
# Output
# =============================================================================
mdf.to_csv(ANALYSIS_DIR / 'RUMC_2026_vs_2027_measures.csv', index=False)
gdf.to_csv(ANALYSIS_DIR / 'RUMC_2026_vs_2027_groups.csv', index=False)
sdf.to_csv(ANALYSIS_DIR / 'RUMC_2026_vs_2027_summary.csv', index=False)
ct_final.to_csv(ANALYSIS_DIR / 'Star_transitions_counts_final.csv')
pct_final.to_csv(ANALYSIS_DIR / 'Star_transitions_rowpct_final.csv')
ct_pre.to_csv(ANALYSIS_DIR / 'Star_transitions_counts_before_penalty.csv')
pct_pre.to_csv(ANALYSIS_DIR / 'Star_transitions_rowpct_before_penalty.csv')
drop5.to_csv(ANALYSIS_DIR / 'Star_2026_5star_predicted_3_or_lower.csv', index=False)

print('\n=== RUMC: measures, sorted by change in contribution to summary score ===')
print(mdf.round(4).to_string(index=False))
print('\n=== RUMC: groups ===')
print(gdf.round(4).to_string(index=False))
print('\n=== RUMC: summary score and star ===')
print(sdf.to_string(index=False))
print('\n=== All hospitals: 2026 actual -> 2027 predicted (final), counts ===')
print(ct_final.to_string())
print('\n=== ... row % (each row = 100% of that 2026 star level) ===')
print(pct_final.to_string())
print('\n=== All hospitals: 2026 actual -> 2027 predicted (before Safety penalty), counts ===')
print(ct_pre.to_string())
print('\n=== ... row % ===')
print(pct_pre.to_string())
print(f'\n2026 5-star hospitals predicted <= 3 stars in 2027: {len(drop5)} '
      f'(RUMC included: {bool(drop5["is_RUMC"].any())})')

checks = [not gdf['pieces_sum_check_2026'].all(), not gdf['pieces_sum_check_2027'].all(),
          not agree(s26['summary'], s26['groups_sum']), not agree(s27['summary'], s27['groups_sum'])]
print(f'Internal consistency failures: {sum(checks)}')
print(f'CSVs written to {ANALYSIS_DIR}')
