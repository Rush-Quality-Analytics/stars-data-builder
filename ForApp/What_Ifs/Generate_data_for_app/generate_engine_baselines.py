"""Precompute the what-if engine's baseline results (the engine run on the unchanged
what-if data) for the app's improvement path, so the app does not compute them at startup.

Run again whenever the what-if pickles or the app's what_if_fxn.py change:

    python generate_engine_baselines.py --app-dir ~/GitHub/cms-stars

Inputs:  ForApp/Output_Data/<year>_data_for_whatifs.pkl, and what_if_fxn.py from --app-dir
Output:  ForApp/Output_Data/engine_baselines.pkl, a dict:
           'fingerprints': md5 of each what-if pickle and of what_if_fxn.py (the app uses
                           these to detect a stale file and then computes the baselines itself)
           'years':        {year: DataFrame with PROVIDER_ID, cnt_grp, summary_score, star,
                           Std_Outcomes_Safety_score}
Copy the output into the app's dataframe_data/ folder.
"""
import argparse, hashlib, os, sys, time
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.normpath(os.path.join(HERE, '..', '..', 'Output_Data'))
YEARS = (2026, 2027)
COLS = ['PROVIDER_ID', 'cnt_grp', 'summary_score', 'star', 'Std_Outcomes_Safety_score']


def md5(path):
    with open(path, 'rb') as f:
        return hashlib.md5(f.read()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--app-dir', default=os.path.expanduser('~/GitHub/cms-stars'))
    args = ap.parse_args()
    engine = os.path.join(args.app_dir, 'what_if_fxn.py')

    sys.dont_write_bytecode = True          # leave no __pycache__ in the app's folder
    sys.path.insert(0, args.app_dir)
    import what_if_fxn

    fingerprints = {'what_if_fxn.py': md5(engine)}
    years = {}
    for yr in YEARS:
        name = f'{yr}_data_for_whatifs.pkl'
        path = os.path.join(OUT_DIR, name)
        fingerprints[name] = md5(path)
        t = time.perf_counter()
        out = what_if_fxn.run_whatif(pd.read_pickle(path), None, yr)
        years[yr] = out[COLS].reset_index(drop=True)
        print(f'{yr}: {len(years[yr])} hospitals, {time.perf_counter() - t:.1f} s')

    dest = os.path.join(OUT_DIR, 'engine_baselines.pkl')
    pd.to_pickle({'fingerprints': fingerprints, 'years': years}, dest)
    print('wrote', dest)
    print(fingerprints)


if __name__ == '__main__':
    main()
