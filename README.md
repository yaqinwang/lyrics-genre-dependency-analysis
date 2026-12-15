# Linguistic variation across song genres

This repository accompanies a study of eight lexical, dependency-based, and structural measures in 561 songs across seven genres: Pop, Rock, Gospel, R&B, Rap, Country, and Reggae. It provides song-level analytical data, analysis code, figures, and supplementary tables for interpreting and reproducing the reported genre comparisons.

## Repository contents and supplementary materials

- `data/`: public analytical dataset (`final_analysis_dataset_public.csv`), song inventory, display-title corrections, and sensitivity-analysis inputs. Historical song IDs remain the join keys.
- `code/`: statistical analyses, feature-extraction modules (`features/`), figure scripts (`figures/`), and revision analyses with saved results (`analysis/`).
- `figures/`: publication figures.
- `supplementary/`: the four workbooks listed below, named `Supplementary_Table_S1.xlsx` through `Supplementary_Table_S4.xlsx`.
- `requirements.txt`: statistical dependencies; `requirements-features.txt`: optional feature-extraction dependencies.

| Table | Contents and manuscript correspondence |
|---|---|
| S1 | Song inventory, artist distribution and concentration, and Grammy ceremony-year summaries; corpus composition (§3.1) and artist and temporal sensitivity (footnote 8). |
| S2 | Primary models (A–D; §§3.4 and 4.2); MDD slopes and conditional comparisons at 8 and 9 tokens (E–H; §4.2); line eligibility and aggregation sensitivity (I, J, K1–K2; §3.3 and footnotes 7–8); eight-measure artist-balanced genre-only and ceremony-year-adjusted models (L–M); line-length-adjusted artist and temporal sensitivity for MDD and MHD (N1–N2, O, P1–P2; §§4.2 and 5.1); and influence and MHD diagnostics (Q1–Q2 and R; §4.2). |
| S3 | Pairwise genre comparisons and correlations supporting the reported results. |
| S4 | Two aggregate sheets covering genre-level manual parsing assessment and inter-annotator agreement (§3.3). |

## Linguistic measures

CoreNLP uses newline-only splitting and basic dependencies. Fragments are not completed, and sentences on the same line remain one parsing unit. Structural measures retain punctuation and split clitics; lengths are measured in parsed tokens rather than whitespace-delimited words.

| Measure | Operational definition |
|---|---|
| Lexical diversity (MATTR) | Mean type–token ratio over 50-token windows of lowercased tokens containing alphabetic characters, including retained clitics; whole-text TTR for texts of 50 tokens or fewer. |
| Lexical density | Proportion of retained lexical tokens tagged with Penn NN/VB/JJ/RB prefixes. Tagged auxiliaries and copulas may count; MD modals do not. |
| Lexical sophistication | Proportion of content-token lemmas outside the set derived from the first 5,000 COCA rows, without POS-matched reference lookup. |
| Average word length | Mean syllables per retained lexical token, using lowercase ASCII a–z normalization, the first CMU pronunciation, a heuristic fallback, and a minimum of one syllable per retained token. |
| Mean dependency distance (MDD) | Mean absolute head–dependent token distance, excluding head=0 arcs, calculated per eligible line and then averaged equally across lines within a song. |
| Mean hierarchical distance (MHD) | Mean positive root-reaching depth, excluding root depth zero, calculated per eligible line and then averaged equally across lines within a song. |
| Average line length | Mean parsed-token count across all nonempty lines, including punctuation and singleton lines. |
| Line repetition rate | Percentage of nonempty lines that repeat an earlier lowercased token sequence, including punctuation; first occurrences are excluded from the repetition count. |

MDD and MHD exclude the same 363 singleton lines out of 30,340 lines (1.20%). Pooled aggregation and alternative line-length covariates are sensitivity analyses rather than replacements for the primary definitions.

## Reproduction

The original analysis used Python 3.12.14. In a separate working copy, create a virtual environment and run the following from the repository root:

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -B code/reproduce_all.py
```

The runner executes `code/reproduce.py` for the original analyses, PCA, and Figures 2–5, followed by scripts in `code/analysis/revision/` covering revision regressions, sensitivity analyses, selected diagnostics, and aggregate inter-annotator agreement. The eight-measure omnibus tests and genre estimates are reproduced by `code/analysis/revision/reproduce_eight_measure_sensitivity.py`. Outputs are written within analysis result directories and `reproduced_figures/`; use a separate working copy to preserve supplied reference outputs. The runner does not regenerate the publication workbooks or input data. The S2 Contents sheet links directly to the result panels. To rebuild the S2 presentation from saved results, run `python -B code/figures/build_supplementary_s2.py /path/to/rebuilt_S2.xlsx` in a Git clone with the release history. Period models, some supplementary diagnostics, and complete table construction are not fully regenerated by this runner. Numerical and rendering differences may occur across software environments.

End-to-end feature extraction from lyrics has not been reproduced from the public package. The supplied modules require independently licensed exact lyric versions, preprocessing decisions, CoreNLP 4.5.9 with its models, Java 21.0.6, and the COCA reference list. Optional feature-extraction dependencies are listed in `requirements-features.txt`; they are not required to reproduce analyses from the supplied data. Feature definitions and supplied analytical values are not rebuilt by the reproduction runner.

## Methodological notes

Primary MDD inference includes a genre-by-line-length interaction; common-slope additive contrasts provide a separate summary. The designated primary MHD model is additive, with interaction assessed as a sensitivity analysis. HC3 and primary-artist-clustered CR1 inference are reported separately. Conditional comparisons and slope comparisons use Bonferroni adjustments within their stated families; pointwise conditional intervals differ from simultaneous primary-model intervals. Full specifications and results are provided in S2 and the analysis code.

Supplementary Table S4 presents the manual assessment of 140 lyrical lines from 140 distinct songs (20 per genre). Genre-level results are based on the first annotator’s judgments, with uncertain cases not counted as favorable. Inter-annotator agreement was calculated using three nominal categories (Yes, No, and Uncertain). The potential effects of parsing errors on MDD and MHD were assessed qualitatively.

Assessment independence and blinding could not be confirmed, and five parser/POS fields differed between the returned workbooks. These conditions may have affected inter-annotator agreement.

The corpus consists of Grammy-recognized songs. Artist-balanced genre-only models and models adjusted for continuous Grammy ceremony year cover all eight measures. Separate line-length-adjusted sensitivities for MDD and MHD examine artist balancing and ceremony year. Other checks examine alternative aggregation methods and influential observations. Detailed results are provided in Supplementary Table S2.

## AI use

Generative AI tools assisted with code development, statistical checking, and language editing. AI-generated suggestions were available during manual assessment. The authors take full responsibility for the analyses and their interpretation.

## Data availability and copyright

The public dataset contains song-level analytical values and metadata. Copyrighted lyrics, full parsed texts, internal provenance records, and private annotation records are not distributed. Reproducing feature extraction requires obtaining the relevant materials and permissions independently. The COCA list used for lexical sophistication is available from the [COCA word-frequency reference repository](https://github.com/brucewlee/COCA-WordFrequency); it is not redistributed here because redistribution permission has not been established.
