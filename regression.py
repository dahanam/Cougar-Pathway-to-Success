
import pandas as pd
import numpy as np
from scipy import stats
import statsmodels.api as sm
import warnings

warnings.filterwarnings('ignore')

# ── Load data ──────────────────────────────────────────────────────

profile5 = pd.read_excel(
    'dataset.xlsx',
    sheet_name='Full_Profile_List_5_updated'
)

achievements = pd.read_excel(
    'dataset.xlsx',
    sheet_name='achievements'
)

achievements = achievements[achievements['Year'] >= 2019].copy()

df = profile5[
    (profile5['StudentID'] > 0)
].dropna(subset=['StudentID']).copy()


# ── Recalculate engagement counts ──────────────────────────────────
# Use the maximum of profile counts vs. achievements counts

re_counts = (
    achievements[achievements['Type'] == 'RE']
    .groupby('Kean ID')
    .size()
    .rename('ach_RE')
)

ex_counts = (
    achievements[achievements['Type'] == 'Ex']
    .groupby('Kean ID')
    .size()
    .rename('ach_EX')
)

df = df.join(re_counts, on='StudentID')
df = df.join(ex_counts, on='StudentID')

df['Num_RE'] = df[['Num_RE', 'ach_RE']].max(axis=1).fillna(0)
df['Num_EX'] = df[['Num_EX', 'ach_EX']].max(axis=1).fillna(0)

df['Total_RE_EX'] = df['Num_RE'] + df['Num_EX']

df = df.drop(columns=['ach_RE', 'ach_EX'])


# ── Outcome flags ──────────────────────────────────────────────────
# 1 = Yes (recorded achievement)
# 0 = No (no matching achievement record)

job_ids = set(
    achievements[achievements['Type'] == 'Job Offer']['Kean ID'].dropna()
)

intern_ids = set(
    achievements[achievements['Type'] == 'Intern']['Kean ID'].dropna()
)

ro_ids = set(
    achievements[achievements['Type'] == 'RO']['Kean ID'].dropna()
)

df['has_job'] = df['StudentID'].isin(job_ids).astype(int)
df['has_intern'] = df['StudentID'].isin(intern_ids).astype(int)
df['has_ro'] = df['StudentID'].isin(ro_ids).astype(int)

df['is_hispanic'] = (
    df['Ethnic Descs'] == 'Hispanic/Latino'
).astype(int)

df['is_female'] = (
    df['Gender'] == 'F'
).astype(int)


# ── Total outcomes score ───────────────────────────────────────────

df['total_outcomes'] = (
    df['has_job'] +
    df['has_intern'] +
    df['has_ro']
)


# ── Helper function: Cohen's d ──────────────────────────────────────

def cohens_d(group1, group2):

    n1 = len(group1)
    n2 = len(group2)

    if n1 < 2 or n2 < 2:
        return np.nan

    pooled_var = (
        (n1 - 1) * group1.var() +
        (n2 - 1) * group2.var()
    ) / (n1 + n2 - 2)

    if pooled_var <= 0 or np.isnan(pooled_var):
        return np.nan

    return (group1.mean() - group2.mean()) / np.sqrt(pooled_var)


def effect_size(d):

    if np.isnan(d):
        return 'N/A'

    if abs(d) < 0.2:
        return 'small'
    elif abs(d) < 0.5:
        return 'medium'
    else:
        return 'large'


# ── Header ─────────────────────────────────────────────────────────

print('=' * 65)
print('REGRESSION ANALYSIS — COUGAR PATHWAY TO SUCCESS')
print('=' * 65)

print(f'N = {len(df)} students\n')


# ══════════════════════════════════════════════════════════════════
# 1. SIMPLE LINEAR REGRESSION — Total Activities → Total Outcomes
# ══════════════════════════════════════════════════════════════════

print('=' * 65)
print('1. SIMPLE REGRESSION: Total RE+EX → Total Outcomes')
print('=' * 65)

reg_df = df[['Total_RE_EX', 'total_outcomes']].dropna()

X = sm.add_constant(reg_df['Total_RE_EX'])
y = reg_df['total_outcomes']

model = sm.OLS(y, X).fit()

print(f'  N = {len(reg_df)}')
print(f'  R² = {model.rsquared:.3f}')
print(f'  Adjusted R² = {model.rsquared_adj:.3f}')
print(f'  F-statistic = {model.fvalue:.2f}, p = {model.f_pvalue:.4f}')
print(f'  Intercept = {model.params["const"]:.3f}')
print(f'  Slope (Total_RE_EX) = {model.params["Total_RE_EX"]:.3f}')
print(f'  p-value (slope) = {model.pvalues["Total_RE_EX"]:.4f}')

print('\n  Interpretation: Each additional RE+EX activity is associated')
print(f'  with a {model.params["Total_RE_EX"]:.3f} increase in predicted outcomes.')


# ══════════════════════════════════════════════════════════════════
# 2. SIMPLE REGRESSION — GPA → Total Outcomes
# ══════════════════════════════════════════════════════════════════

print()
print('=' * 65)
print('2. SIMPLE REGRESSION: GPA → Total Outcomes')
print('=' * 65)

gpa_df = df[['To Term Gpa Ug', 'total_outcomes']].dropna()

X_gpa = sm.add_constant(gpa_df['To Term Gpa Ug'])
y_gpa = gpa_df['total_outcomes']

model_gpa = sm.OLS(y_gpa, X_gpa).fit()

print(f'  N = {len(gpa_df)}')
print(f'  R² = {model_gpa.rsquared:.3f}')
print(f'  Adjusted R² = {model_gpa.rsquared_adj:.3f}')
print(f'  F-statistic = {model_gpa.fvalue:.2f}, p = {model_gpa.f_pvalue:.4f}')
print(f'  Slope (GPA) = {model_gpa.params["To Term Gpa Ug"]:.3f}')
print(f'  p-value (slope) = {model_gpa.pvalues["To Term Gpa Ug"]:.4f}')

if model_gpa.rsquared > 0:
    print(f'\n  Activities R² ({model.rsquared:.3f}) vs GPA R² ({model_gpa.rsquared:.3f})')
    print(f'  Activities R² is {model.rsquared / model_gpa.rsquared:.1f}x the GPA R².')


# ══════════════════════════════════════════════════════════════════
# 3. LOGISTIC REGRESSION — Activities + GPA → Each Outcome
# ══════════════════════════════════════════════════════════════════

print()
print('=' * 65)
print('3. LOGISTIC REGRESSION — Activities + GPA → Each Outcome')
print('   (Odds Ratios with 95% Confidence Intervals)')
print('=' * 65)

preds_clean = [
    'Total_RE_EX',
    'To Term Gpa Ug',
    'is_hispanic',
    'is_female'
]

labels_clean = [
    'Total RE+EX',
    'GPA',
    'Hispanic/Latino',
    'Female'
]

outcomes = [
    ('Professional Offer', 'has_job'),
    ('Internship', 'has_intern'),
    ('Research Outcome', 'has_ro')
]

for outcome, col in outcomes:

    model_df = df[preds_clean + [col]].dropna()

    y_log = model_df[col].astype(int)

    print(f'\n--- {outcome} (n={len(model_df)}, events={int(y_log.sum())}) ---')

    # Skip if outcome has no variation
    if y_log.nunique() < 2:
        print('  Logistic regression skipped: outcome has only one category.')
        continue

    X_log = sm.add_constant(model_df[preds_clean])

    try:
        log_model = sm.Logit(y_log, X_log).fit(disp=0)

        print(f'  Pseudo R² (McFadden) = {log_model.prsquared:.3f}')
        print(f'  {"Predictor":<20} {"OR":>8} {"95% CI":>20} {"p-value":>10} {"Sig":>5}')
        print(f'  {"-" * 65}')

        ci = log_model.conf_int()

        for predictor, label in zip(preds_clean, labels_clean):

            OR = np.exp(log_model.params[predictor])
            ci_low = np.exp(ci.loc[predictor, 0])
            ci_high = np.exp(ci.loc[predictor, 1])

            pval = log_model.pvalues[predictor]

            sig = (
                '***' if pval < 0.001
                else '**' if pval < 0.01
                else '*' if pval < 0.05
                else 'ns'
            )

            print(
                f'  {label:<20} {OR:>8.3f} '
                f'[{ci_low:>6.3f} – {ci_high:>6.3f}] '
                f'{pval:>10.4f} {sig:>5}'
            )

    except Exception as e:
        print(f'  Logistic regression could not be completed: {e}')


# ══════════════════════════════════════════════════════════════════
# 4. CHI-SQUARE — Engagement Tier × Each Outcome
# ══════════════════════════════════════════════════════════════════

print()
print('=' * 65)
print('4. CHI-SQUARE — Engagement Tier × Outcome')
print('   (Tests whether outcome rates differ significantly across tiers)')
print('=' * 65)


def tier(x):

    if x == 0:
        return '0'
    elif x == 1:
        return '1'
    elif x == 2:
        return '2'
    elif x == 3:
        return '3'
    elif x <= 6:
        return '4-6'
    else:
        return '7+'


df['tier'] = df['Total_RE_EX'].apply(tier)

TIER_ORDER = ['0', '1', '2', '3', '4-6', '7+']

for outcome, col in outcomes:

    # Create contingency table
    ct = pd.crosstab(df['tier'], df[col])

    # Ensure both outcome columns exist
    ct = ct.reindex(columns=[0, 1], fill_value=0)

    # Maintain tier ordering and remove empty tiers
    ct = ct.reindex(TIER_ORDER, fill_value=0)
    ct = ct.loc[ct.sum(axis=1) > 0]

    print(f'\n  {outcome}:')

    # Check for outcome variation
    if ct[0].sum() == 0 or ct[1].sum() == 0:
        print('    Chi-square test skipped: no variation in recorded outcomes.')
        continue

    # Run chi-square test
    chi2, p, dof, expected = stats.chi2_contingency(ct)

    n = ct.to_numpy().sum()

    cramers_v = np.sqrt(
        chi2 / (n * (min(ct.shape) - 1))
    )

    sig = (
        '***' if p < 0.001
        else '**' if p < 0.01
        else '*' if p < 0.05
        else 'ns'
    )

    effect = (
        'small' if cramers_v < 0.1
        else 'medium' if cramers_v < 0.3
        else 'large'
    )

    print(f'    Chi-square = {chi2:.3f}, df = {dof}, p = {p:.6f} {sig}')
    print(f"    Cramer's V = {cramers_v:.3f} ({effect} effect)")
    print(f'    Minimum expected frequency = {expected.min():.2f}')

    if (expected < 5).any():
        print('    NOTE: Some expected frequencies are below 5.')
        print('    Consider an alternative test or justified tier grouping.')


# ══════════════════════════════════════════════════════════════════
# 5. COHEN'S D — GPA Differences by Engagement
# ══════════════════════════════════════════════════════════════════

print()
print('=' * 65)
print("5. COHEN'S D — GPA Differences by Engagement")
print('=' * 65)

gpa_col = 'To Term Gpa Ug'

not_eng = df[df['Total_RE_EX'] == 0][gpa_col].dropna()
engaged = df[df['Total_RE_EX'] > 0][gpa_col].dropna()

d_overall = cohens_d(engaged, not_eng)

if not np.isnan(d_overall):

    t_stat, t_p = stats.ttest_ind(
        engaged,
        not_eng,
        equal_var=True
    )

    print(
        f'\n  Not Engaged (0 activities): mean GPA = {not_eng.mean():.3f}, '
        f'SD = {not_eng.std():.3f}, n = {len(not_eng)}'
    )

    print(
        f'  Engaged (1+ activities):    mean GPA = {engaged.mean():.3f}, '
        f'SD = {engaged.std():.3f}, n = {len(engaged)}'
    )

    print(f"  Cohen's d = {d_overall:.3f} ({effect_size(d_overall)} effect)")

    print(
        f'  t({len(engaged) + len(not_eng) - 2}) = '
        f'{t_stat:.3f}, p = {t_p:.6f}'
    )

else:
    print('  Overall Cohen\'s d skipped: insufficient observations.')


# ── Per-tier Cohen's d ─────────────────────────────────────────────

print("\n  Per-tier Cohen's d vs Not Engaged:")
print(f'  {"Tier":<15} {"Mean GPA":>10} {"SD":>7} {"n":>5} {"d":>8} {"Effect":>8}')
print(f'  {"-" * 55}')

TIER_ORDER_FULL = ['1', '2', '3', '4-6', '7+']

TIER_LABELS_FULL = [
    'Engaged 1',
    'Engaged 2',
    'Engaged 3',
    'Medium (4-6)',
    'Highly (7+)'
]

for t, label in zip(TIER_ORDER_FULL, TIER_LABELS_FULL):

    sub = df[df['tier'] == t][gpa_col].dropna()

    if len(sub) < 2 or len(not_eng) < 2:
        continue

    d_t = cohens_d(sub, not_eng)

    if np.isnan(d_t):
        continue

    interp = effect_size(d_t)

    print(
        f'  {label:<15} {sub.mean():>10.3f} '
        f'{sub.std():>7.3f} {len(sub):>5} '
        f'{d_t:>8.3f} {interp:>8}'
    )


# ── Cohen's d: Outcome Achievers vs Non-Achievers ──────────────────

print("\n  Cohen's d — Outcome Achievers vs Non-Achievers (GPA):")
print(f'  {"Outcome":<22} {"Ach Mean":>10} {"Non Mean":>10} {"d":>8} {"Effect":>8}')
print(f'  {"-" * 60}')

for outcome, col in [
    ('Job Offer', 'has_job'),
    ('Internship', 'has_intern'),
    ('Research Outcome', 'has_ro')
]:

    ach = df[df[col] == 1][gpa_col].dropna()
    non = df[df[col] == 0][gpa_col].dropna()

    d_o = cohens_d(ach, non)

    if np.isnan(d_o):
        print(f'  {outcome:<22} Skipped: insufficient observations')
        continue

    interp = effect_size(d_o)

    print(
        f'  {outcome:<22} {ach.mean():>10.3f} '
        f'{non.mean():>10.3f} {d_o:>8.3f} {interp:>8}'
    )


# ── Finish ─────────────────────────────────────────────────────────

print()
print('=' * 65)
print('DONE')
print('=' * 65)

# print(df[['has_job', 'has_intern', 'has_ro']].sum())
