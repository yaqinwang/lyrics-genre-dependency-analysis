"""Reproduce the M0 reference tests and fit the two Comment 4 extensions."""
from pathlib import Path
import hashlib

import numpy as np
import pandas as pd
from scipy.stats import f
import statsmodels.formula.api as smf

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
OUT = HERE / "regenerated"
GENRES = ['pop', 'rock', 'gospel', 'r&b', 'rap', 'country', 'reggae']
MEASURES = ['MATTR', 'lexical_density', 'avg_syllables', 'lexical_sophistication',
            'MDD', 'MHD', 'avg_line_length', 'line_repetition_rate']
ALPHA = .05


def check_inference(result, artist, covariance, restriction):
    """Independently reconstruct the sandwich and the joint F statistic."""
    x = result.model.wexog
    u = np.asarray(result.wresid)
    n, k = x.shape
    groups = artist.nunique()
    bread = np.linalg.inv(x.T @ x)
    if covariance == 'HC3':
        leverage = (x @ bread * x).sum(axis=1)
        scores = x * (u / (1 - leverage))[:, None]
        df = n - k
        correction = 1
    else:
        scores = pd.DataFrame(x * u[:, None]).groupby(artist.to_numpy()).sum().to_numpy()
        df = groups - 1
        correction = groups / (groups - 1) * (n - 1) / (n - k)
    vcov = correction * bread @ (scores.T @ scores) @ bread
    np.testing.assert_allclose(vcov, result.cov_params(), rtol=1e-8, atol=1e-12)
    estimate = restriction @ result.params
    joint_cov = restriction @ vcov @ restriction.T
    stat = estimate @ np.linalg.solve(joint_cov, estimate) / len(restriction)
    test = result.f_test(restriction)
    assert (test.df_num, test.df_denom) == (6, df)
    np.testing.assert_allclose([test.fvalue, test.pvalue], [stat, f.sf(stat, 6, df)],
                               rtol=1e-8, atol=0)
    return dict(F=float(test.fvalue), df_num=6, df_denom=df, p=float(test.pvalue))


def main():
    dataset = REPO / 'data/final_analysis_dataset_public.csv'
    inputs = REPO / 'data/revision_sensitivity_inputs.csv'
    saved = REPO / 'code/analysis/round1/results'
    originals = pd.concat([
        pd.read_csv(saved / 'hc3_models.csv').query("model == 'M0'"),
        pd.read_csv(saved / 's2_panel_a_artist_clustered.csv')
    ]).set_index(['outcome', 'covariance'])
    digest = hashlib.sha256(dataset.read_bytes()).hexdigest()
    assert digest == '8bd4009cd2c2f6136e2b99ebb21cd496399b9b899a553f2acec0b78aeba9f963'
    songs = pd.read_csv(dataset)
    metadata = pd.read_csv(inputs)[['song_id', 'ceremony_year', 'artist_weight']]
    d = songs.merge(metadata, on='song_id', validate='one_to_one')
    assert len(d) == len(songs) == len(metadata) == 561
    assert d.primary_artist.notna().all() and d.primary_artist.str.strip().ne('').all()
    assert set(d.genre) == set(GENRES)
    assert np.isfinite(d[MEASURES + ['ceremony_year', 'artist_weight']]).all().all()
    counts = d.groupby('primary_artist').song_id.transform('size')
    d['weight'] = 1 / counts
    assert d.primary_artist.nunique() == 231
    np.testing.assert_allclose(d.weight, d.artist_weight, rtol=0, atol=1e-15)
    np.testing.assert_allclose(d.groupby('primary_artist').weight.sum(), 1, rtol=0, atol=1e-15)
    center = d.ceremony_year.mean()
    d['year_c'] = d.ceremony_year - center
    d['genre'] = pd.Categorical(d.genre, categories=GENRES)
    by_genre = d.groupby('genre', observed=True)
    tables = {'artist_balanced': [], 'temporal': []}
    estimates = []
    slopes = []
    for measure in MEASURES:
        formula = f'{measure} ~ C(genre)'
        models = {'M0': smf.ols(formula, d),
                  'artist_balanced': smf.wls(formula, d, weights=d.weight),
                  'temporal': smf.ols(formula + ' + year_c', d)}
        predictions = {}
        baselines = {}
        for model, fit in models.items():
            assert fit.exog.shape == (561, 8 if model == 'temporal' else 7)
            assert np.linalg.matrix_rank(fit.exog) == fit.exog.shape[1]
            for covariance in ['HC3', 'CR1']:
                if covariance == 'HC3':
                    result = fit.fit(cov_type='HC3', use_t=True)
                else:
                    result = fit.fit(cov_type='cluster', use_t=True, cov_kwds={
                        'groups': d.primary_artist, 'use_correction': True, 'df_correction': True})
                terms = [i for i,t in enumerate(result.params.index) if t.startswith('C(genre)')]
                test = check_inference(result, d.primary_artist, covariance,
                                       np.eye(len(result.params))[terms])
                if model == 'M0':
                    key = (measure, covariance)
                    source = 'saved M0'
                    if key in originals.index:
                        original = originals.loc[key]
                        np.testing.assert_allclose(list(test.values()),
                            original[['genre_F','genre_df_num','genre_df_denom','genre_p']].astype(float),
                            rtol=1e-8, atol=0)
                    else:
                        source = 'refitted M0'
                    baselines[covariance] = (test, source)
                else:
                    baseline, source = baselines[covariance]
                    tables[model].append(dict(measure=measure, covariance=covariance,
                        M0_source=source,
                        **{f'M0_{key}': value for key,value in baseline.items()},
                        **{f'sensitivity_{key}': value for key,value in test.items()},
                        significance_changes=(baseline['p'] < ALPHA) != (test['p'] < ALPHA)))
                if model == 'temporal':
                    slopes.append(dict(measure=measure, covariance=covariance,
                        estimate_per_year=result.params['year_c'], SE=result.bse['year_c']))
            predictions[model] = result.predict(pd.DataFrame({'genre': GENRES, 'year_c': 0}))
        np.testing.assert_allclose(predictions['M0'], by_genre[measure].mean(), atol=1e-12)
        weighted = [np.average(g[measure], weights=g.weight) for _, g in by_genre]
        np.testing.assert_allclose(predictions['artist_balanced'], weighted, atol=1e-12)
        slope = result.params['year_c']
        expected = by_genre[measure].mean() - slope * by_genre.year_c.mean()
        np.testing.assert_allclose(predictions['temporal'], expected, atol=1e-12)
        for i, genre in enumerate(GENRES):
            row = {model: values.iloc[i] for model, values in predictions.items()}
            estimates.append(dict(measure=measure, genre=genre, **row,
                                  artist_delta=row['artist_balanced']-row['M0'],
                                  temporal_delta=row['temporal']-row['M0']))
    OUT.mkdir(exist_ok=True)
    for model, rows in tables.items():
        pd.DataFrame(rows).to_csv(OUT / f'C4_eight_measure_{model}_omnibus.csv', index=False)
    means = pd.DataFrame(estimates)
    for model in ['M0', *tables]:
        means[f'{model}_rank'] = means.groupby('measure')[model].rank(ascending=False)
    means.to_csv(OUT / 'C4_eight_measure_genre_estimates.csv', index=False)
    pd.DataFrame(slopes).to_csv(OUT / 'C4_eight_measure_temporal_year_slopes.csv', index=False)
    print('Saved eight-measure sensitivity results in', OUT.relative_to(REPO))


if __name__ == '__main__':
    main()
