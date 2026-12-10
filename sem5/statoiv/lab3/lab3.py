"""
Лабораторная работа № 3.
Доверительные интервалы и проверка гипотез.

Обычный Python-скрипт: те же расчёты, что и в lab3.ipynb.
Графики сохраняются в папку figures/.

Запуск:
    cd sem5/statoiv/lab3
    ~/venvs/statoiv-lab2/bin/python lab3.py
"""

import matplotlib
matplotlib.use("Agg")  # без открытия окна, графики сохраняются в файлы

display = print  # в скрипте заменяет Jupyter-функцию display


import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
from scipy import stats
import scipy

SEED = 42
B = 10_000
rng = np.random.default_rng(SEED)

sns.set_theme(style="whitegrid", context="notebook")
plt.rcParams["figure.figsize"] = (9, 5)
plt.rcParams["axes.titlesize"] = 12
pd.set_option("display.float_format", lambda value: f"{value:.4f}")
pd.set_option("display.max_columns", None)
pd.set_option("display.width", 160)

FIG_DIR = Path("figures")
FIG_DIR.mkdir(exist_ok=True)

print(f"numpy {np.__version__} | pandas {pd.__version__} | scipy {scipy.__version__}")
print(f"Seed = {SEED}, число бутстреп-репликаций B = {B}")


df_raw = pd.read_csv("students_performance.csv")
df_raw.columns = [
    "gender", "race", "parent_education", "lunch",
    "test_prep", "math", "reading", "writing",
]

print("Размер исходной таблицы:", df_raw.shape)
display(df_raw.head())

print("\nПропуски по столбцам:")
display(df_raw.isna().sum().to_frame("Пропусков"))

print(f"Полных дубликатов: {int(df_raw.duplicated().sum())}")
print("\nКатегориальные значения:")
for column in ["gender", "race", "parent_education", "lunch", "test_prep"]:
    print(f"\n{column}:")
    print(df_raw[column].value_counts().to_string())


n_before = len(df_raw)
df = df_raw.drop_duplicates().dropna().copy()
n = len(df)
print(f"Строк до очистки: {n_before}")
print(f"Строк после очистки: {n} (удалено {n_before - n})")
print("Пропусков осталось:", int(df.isna().sum().sum()))
print("Все три оценки — целые числа от 0 до 100:",
      bool(df[["math", "reading", "writing"]].apply(lambda s: s.between(0, 100).all()).all()))

display(df[["math", "reading", "writing"]].describe().T)


def describe_feature(series):
    values = series.to_numpy(dtype=float)
    q1, q3 = np.percentile(values, [25, 75])
    return pd.Series({
        "Объём n": len(values),
        "Среднее": values.mean(),
        "Медиана": np.median(values),
        "Стандартное отклонение": values.std(ddof=1),
        "Минимум": values.min(),
        "Q1 (25 %)": q1,
        "Q3 (75 %)": q3,
        "Максимум": values.max(),
        "Межквартильный размах": q3 - q1,
        "Коэффициент вариации, %": values.std(ddof=1) / values.mean() * 100,
        "Асимметрия": stats.skew(values, bias=False),
        "Эксцесс": stats.kurtosis(values, bias=False),
    })

math_desc = describe_feature(df["math"])
display(math_desc.to_frame("math score"))


x = df["math"].to_numpy(dtype=float)

fig, axes = plt.subplots(1, 3, figsize=(16, 4.5))

sns.histplot(x, bins=20, stat="density", kde=True, color="steelblue", ax=axes[0])
axes[0].axvline(x.mean(), color="black", linestyle="--", label=f"Среднее = {x.mean():.2f}")
axes[0].axvline(np.median(x), color="red", linestyle=":", label=f"Медиана = {np.median(x):.1f}")
axes[0].set_title("Гистограмма и KDE")
axes[0].set_xlabel("Балл по математике")
axes[0].legend(fontsize=8)

sns.boxplot(x=x, color="lightsteelblue", ax=axes[1])
axes[1].set_title("Ящик с усами")
axes[1].set_xlabel("Балл по математике")

stats.probplot(x, dist="norm", plot=axes[2])
axes[2].set_title("Q-Q график (нормальное распределение)")
axes[2].set_xlabel("Теоретические квантили")
axes[2].set_ylabel("Выборочные квантили")

fig.suptitle("Распределение баллов по математике", y=1.02)
plt.tight_layout()
plt.savefig(FIG_DIR / "01_eda_math.png", dpi=150, bbox_inches="tight")
plt.show()


shapiro = stats.shapiro(x)
dagostino = stats.normaltest(x)

print("Shapiro–Wilk:")
print(f"  W = {shapiro.statistic:.4f}, p = {shapiro.pvalue:.6f}")
print("\nD’Agostino–Pearson:")
print(f"  statistic = {dagostino.statistic:.4f}, p = {dagostino.pvalue:.6f}")
print("\nРешение при α = 0.05:",
      "отвергаем H0 о нормальности" if min(shapiro.pvalue, dagostino.pvalue) < 0.05
      else "нет оснований отвергать H0")


def mean_ci_t(data, confidence=0.95):
    values = np.asarray(data, dtype=float)
    n_values = len(values)
    alpha = 1 - confidence
    standard_error = values.std(ddof=1) / np.sqrt(n_values)
    t_critical = stats.t.ppf(1 - alpha / 2, df=n_values - 1)
    centre = values.mean()
    return centre - t_critical * standard_error, centre + t_critical * standard_error


def variance_ci_chi2(data, confidence=0.95):
    values = np.asarray(data, dtype=float)
    n_values = len(values)
    alpha = 1 - confidence
    dfree = n_values - 1
    sample_variance = values.var(ddof=1)
    chi2_low = stats.chi2.ppf(alpha / 2, df=dfree)
    chi2_high = stats.chi2.ppf(1 - alpha / 2, df=dfree)
    lower = dfree * sample_variance / chi2_high
    upper = dfree * sample_variance / chi2_low
    return lower, upper


rows = []
for confidence in (0.95, 0.99):
    lower, upper = mean_ci_t(x, confidence)
    rows.append({
        "Доверительная вероятность": f"{confidence:.0%}",
        "Нижняя граница": lower,
        "Верхняя граница": upper,
        "Ширина": upper - lower,
    })
mean_ci_table = pd.DataFrame(rows)
display(mean_ci_table)

var_low, var_high = variance_ci_chi2(x, 0.95)
print(f"95 % ДИ для дисперсии: ({var_low:.2f}; {var_high:.2f}), ширина {var_high - var_low:.2f}")
print(f"95 % ДИ для стандартного отклонения: ({np.sqrt(var_low):.2f}; {np.sqrt(var_high):.2f})")


def bootstrap_estimates(data, statistic, n_boot=B, seed=SEED):
    # B псевдовыборок с возвращением; возвращает массив значений статистики.
    values = np.asarray(data, dtype=float)
    n_values = len(values)
    local_rng = np.random.default_rng(seed)
    indices = local_rng.integers(0, n_values, size=(n_boot, n_values))
    return np.array([statistic(values[indices[i]]) for i in range(n_boot)])


def percentile_ci(estimates, confidence=0.95):
    alpha = 1 - confidence
    return np.percentile(estimates, [100 * alpha / 2, 100 * (1 - alpha / 2)])


def normal_bootstrap_ci(estimates, confidence=0.95):
    alpha = 1 - confidence
    z_critical = stats.norm.ppf(1 - alpha / 2)
    centre = estimates.mean()
    standard_error = estimates.std(ddof=1)
    return centre - z_critical * standard_error, centre + z_critical * standard_error


def bca_ci(data, statistic, estimates, confidence=0.95):
    # BCa-интервал. Возвращает границы и диагностику (z0, a).
    values = np.asarray(data, dtype=float)
    n_values = len(values)
    alpha = 1 - confidence
    theta_hat = statistic(values)

    # Jackknife: оценка ускорения a.
    jackknife = np.array([statistic(np.delete(values, i)) for i in range(n_values)])
    differences = jackknife.mean() - jackknife
    denominator = 6 * (np.sum(differences ** 2) ** 1.5)
    acceleration = np.sum(differences ** 3) / denominator if denominator > 0 else 0.0

    # Доля бутстреп-оценок ниже исходной оценки -> поправка на смещение.
    proportion = np.mean(estimates < theta_hat)
    proportion = np.clip(proportion, 0.5 / len(estimates), 1 - 0.5 / len(estimates))
    z0 = stats.norm.ppf(proportion)

    def adjusted_level(level):
        z = stats.norm.ppf(level)
        return stats.norm.cdf(z0 + (z0 + z) / (1 - acceleration * (z0 + z)))

    lower_level = adjusted_level(alpha / 2)
    upper_level = adjusted_level(1 - alpha / 2)
    bounds = np.percentile(estimates, [100 * lower_level, 100 * upper_level])
    return bounds, {"z0": z0, "acceleration": acceleration,
                    "lower_level": lower_level, "upper_level": upper_level}


boot_mean = bootstrap_estimates(x, np.mean, n_boot=B, seed=SEED)
mean_percentile = percentile_ci(boot_mean, 0.95)
mean_normal = normal_bootstrap_ci(boot_mean, 0.95)
mean_bca, bca_info = bca_ci(x, np.mean, boot_mean, 0.95)
mean_param = mean_ci_t(x, 0.95)

print(f"Бутстреп-стандартная ошибка среднего: {boot_mean.std(ddof=1):.4f}")
print(f"Параметрическая стандартная ошибка:  {x.std(ddof=1) / np.sqrt(n):.4f}")
print(f"\nПараметрический t-интервал 95 %: ({mean_param[0]:.4f}; {mean_param[1]:.4f})")
print(f"Бутстреп нормальный 95 %:        ({mean_normal[0]:.4f}; {mean_normal[1]:.4f})")
print(f"Бутстреп процентильный 95 %:     ({mean_percentile[0]:.4f}; {mean_percentile[1]:.4f})")
print(f"Бутстреп BCa 95 %:               ({mean_bca[0]:.4f}; {mean_bca[1]:.4f})")
print(f"\nBCa: z0 = {bca_info['z0']:.4f}, a = {bca_info['acceleration']:.5f}, "
      f"уровни квантилей = {bca_info['lower_level']:.4f} и {bca_info['upper_level']:.4f}")

interval_table = pd.DataFrame({
    "Метод": ["Параметрический t", "Бутстреп: нормальный",
              "Бутстреп: процентильный", "Бутстреп: BCa"],
    "Нижняя граница": [mean_param[0], mean_normal[0], mean_percentile[0], mean_bca[0]],
    "Верхняя граница": [mean_param[1], mean_normal[1], mean_percentile[1], mean_bca[1]],
})
interval_table["Ширина"] = interval_table["Верхняя граница"] - interval_table["Нижняя граница"]
display(interval_table)

fig, ax = plt.subplots(figsize=(9, 5))
sns.histplot(boot_mean, bins=50, stat="density", color="skyblue", ax=ax)
ax.axvline(x.mean(), color="black", linewidth=2, label=f"Исходное среднее = {x.mean():.3f}")
ax.axvline(mean_percentile[0], color="red", linestyle="--", label="Процентильный ДИ")
ax.axvline(mean_percentile[1], color="red", linestyle="--")
ax.axvline(mean_bca[0], color="green", linestyle=":", label="BCa ДИ")
ax.axvline(mean_bca[1], color="green", linestyle=":")
ax.set_title("Бутстреп-распределение среднего (B = 10 000)")
ax.set_xlabel("Средний балл по математике")
ax.set_ylabel("Плотность")
ax.legend(fontsize=8)
plt.tight_layout()
plt.savefig(FIG_DIR / "02_bootstrap_mean.png", dpi=150, bbox_inches="tight")
plt.show()


boot_median = bootstrap_estimates(x, np.median, n_boot=B, seed=SEED)
median_percentile = percentile_ci(boot_median, 0.95)

print(f"Выборочная медиана: {np.median(x):.2f}")
print(f"Бутстреп-стандартная ошибка медианы: {boot_median.std(ddof=1):.4f}")
print(f"Процентильный 95 % ДИ для медианы: ({median_percentile[0]:.2f}; {median_percentile[1]:.2f})")

fig, ax = plt.subplots(figsize=(9, 5))
sns.histplot(boot_median, bins=30, stat="density", color="mediumseagreen", ax=ax)
ax.axvline(np.median(x), color="black", linewidth=2, label=f"Медиана = {np.median(x):.1f}")
ax.axvline(median_percentile[0], color="red", linestyle="--", label="95 % ДИ")
ax.axvline(median_percentile[1], color="red", linestyle="--")
ax.set_title("Бутстреп-распределение медианы (B = 10 000)")
ax.set_xlabel("Медиана балла по математике")
ax.set_ylabel("Плотность")
ax.legend(fontsize=8)
plt.tight_layout()
plt.savefig(FIG_DIR / "03_bootstrap_median.png", dpi=150, bbox_inches="tight")
plt.show()


mu0 = 65
one_sample = stats.ttest_1samp(x, mu0)
cohen_d_one = (x.mean() - mu0) / x.std(ddof=1)
ci_low, ci_high = mean_ci_t(x, 0.95)

print(f"H0: μ = {mu0}; H1: μ ≠ {mu0}")
print(f"t = {one_sample.statistic:.4f}, df = {n - 1}, p = {one_sample.pvalue:.6f}")
print(f"Среднее = {x.mean():.4f}; 95 % ДИ = ({ci_low:.4f}; {ci_high:.4f})")
print(f"Содержит ли ДИ значение {mu0}? {'да' if ci_low <= mu0 <= ci_high else 'нет'}")
print(f"Cohen's d = {cohen_d_one:.4f}")
print("\nВывод:", "Отвергаем H0: средний балл значимо отличается от 65."
      if one_sample.pvalue < 0.05 else "Не отвергаем H0.")


female = df.loc[df["gender"] == "female", "math"].to_numpy(dtype=float)
male = df.loc[df["gender"] == "male", "math"].to_numpy(dtype=float)

levene = stats.levene(female, male)
student = stats.ttest_ind(female, male, equal_var=True)
welch = stats.ttest_ind(female, male, equal_var=False)
welch_ci = welch.confidence_interval(0.95)


def cohen_d_independent(a, b):
    na, nb = len(a), len(b)
    pooled_variance = ((na - 1) * a.var(ddof=1) + (nb - 1) * b.var(ddof=1)) / (na + nb - 2)
    return (a.mean() - b.mean()) / np.sqrt(pooled_variance)


d_gender = cohen_d_independent(female, male)


def bootstrap_diff_means(a, b, n_boot=B, seed=SEED):
    local_rng = np.random.default_rng(seed)
    ia = local_rng.integers(0, len(a), size=(n_boot, len(a)))
    ib = local_rng.integers(0, len(b), size=(n_boot, len(b)))
    return a[ia].mean(axis=1) - b[ib].mean(axis=1)


boot_diff_gender = bootstrap_diff_means(female, male, n_boot=B, seed=SEED)
diff_percentile = percentile_ci(boot_diff_gender, 0.95)

print(f"Женщины: n = {len(female)}, среднее = {female.mean():.3f}, s = {female.std(ddof=1):.3f}")
print(f"Мужчины:  n = {len(male)}, среднее = {male.mean():.3f}, s = {male.std(ddof=1):.3f}")
print(f"\nТест Левена: p = {levene.pvalue:.4f} -> "
      f"{'дисперсии можно считать равными' if levene.pvalue > 0.05 else 'дисперсии различаются'}")
print(f"t-тест Стьюдента: t = {student.statistic:.4f}, p = {student.pvalue:.3e}")
print(f"Welch t-тест:     t = {welch.statistic:.4f}, df = {welch.df:.2f}, p = {welch.pvalue:.3e}")
print(f"95 % ДИ для разности (Welch): ({welch_ci.low:.4f}; {welch_ci.high:.4f})")
print(f"95 % бутстреп-ДИ для разности: ({diff_percentile[0]:.4f}; {diff_percentile[1]:.4f})")
print(f"Cohen's d (female - male) = {d_gender:.4f}")

fig, ax = plt.subplots(figsize=(9, 5))
sns.histplot(boot_diff_gender, bins=50, stat="density", color="salmon", ax=ax)
ax.axvline(0, color="black", linewidth=2, label="Нулевая разность")
ax.axvline(diff_percentile[0], color="red", linestyle="--", label="95 % бутстреп-ДИ")
ax.axvline(diff_percentile[1], color="red", linestyle="--")
ax.set_title("Бутстреп-распределение разности средних (женщины − мужчины)")
ax.set_xlabel("Разность средних, баллы")
ax.set_ylabel("Плотность")
ax.legend(fontsize=8)
plt.tight_layout()
plt.savefig(FIG_DIR / "04_bootstrap_diff_gender.png", dpi=150, bbox_inches="tight")
plt.show()


diff_math_reading = df["math"].to_numpy(dtype=float) - df["reading"].to_numpy(dtype=float)

paired = stats.ttest_rel(df["math"], df["reading"])
paired_ci = stats.t.interval(
    0.95,
    df=len(diff_math_reading) - 1,
    loc=diff_math_reading.mean(),
    scale=stats.sem(diff_math_reading),
)
cohen_dz = diff_math_reading.mean() / diff_math_reading.std(ddof=1)
shapiro_diff = stats.shapiro(diff_math_reading)
wilcoxon = stats.wilcoxon(df["math"], df["reading"])

print(f"Средняя разность (math - reading): {diff_math_reading.mean():.4f}")
print(f"Стандартное отклонение разностей: {diff_math_reading.std(ddof=1):.4f}")
print(f"95 % ДИ для средней разности: ({paired_ci[0]:.4f}; {paired_ci[1]:.4f})")
print(f"Парный t-тест: t = {paired.statistic:.4f}, df = {len(diff_math_reading) - 1}, p = {paired.pvalue:.3e}")
print(f"Cohen's dz = {cohen_dz:.4f}")
print(f"Shapiro–Wilk для разностей: W = {shapiro_diff.statistic:.4f}, p = {shapiro_diff.pvalue:.4f}")
print(f"Wilcoxon signed-rank: statistic = {wilcoxon.statistic:.1f}, p = {wilcoxon.pvalue:.3e}")


def chi2_independence(data, row, column):
    table = pd.crosstab(data[row], data[column])
    chi2, p_value, dof, expected = stats.chi2_contingency(table)
    cramers_v = stats.contingency.association(table, method="cramer")
    return table, expected, chi2, p_value, dof, cramers_v


for row, column in [("gender", "test_prep"), ("lunch", "test_prep")]:
    table, expected, chi2, p_value, dof, cramers_v = chi2_independence(df, row, column)
    print(f"\n=== {row} × {column} ===")
    print("Наблюдаемые частоты:")
    display(table)
    print("Ожидаемые частоты при H0:")
    display(pd.DataFrame(expected, index=table.index, columns=table.columns).round(2))
    print(f"χ² = {chi2:.4f}, df = {dof}, p = {p_value:.4f}, V Крамера = {cramers_v:.4f}")
    print("Вывод:", "связь статистически значима" if p_value < 0.05 else "связи не обнаружено")


# Границы: первые три десятибалльных интервала объединены, чтобы E >= 5.
bin_edges = np.array([0, 30, 40, 50, 60, 70, 80, 90, 100])
observed, _ = np.histogram(x, bins=bin_edges)
expected_probabilities = np.diff(stats.norm.cdf(bin_edges, loc=x.mean(), scale=x.std(ddof=1)))
expected = expected_probabilities * n
expected = expected / expected.sum() * n  # нормировка, чтобы суммы совпали точно

gof_table = pd.DataFrame({
    "Интервал": [f"[{int(bin_edges[i])}; {int(bin_edges[i + 1])})" for i in range(len(observed))],
    "Наблюдаемая частота": observed,
    "Ожидаемая частота": np.round(expected, 2),
    "Вклад в χ²": np.round((observed - expected) ** 2 / expected, 3),
})
display(gof_table)

chi2_gof, p_gof = stats.chisquare(observed, expected, ddof=2)
df_gof = len(observed) - 1 - 2
print(f"χ² = {chi2_gof:.4f}, df = {df_gof}, p = {p_gof:.6f}")
print("Вывод:", "отвергаем H0 о нормальности" if p_gof < 0.05 else "нет оснований отвергать H0")


comparisons = [
    ("gender: female vs male", "gender", "female", "male"),
    ("lunch: standard vs free/reduced", "lunch", "standard", "free/reduced"),
    ("test_prep: completed vs none", "test_prep", "completed", "none"),
]

rows = []
for label, column, first, second in comparisons:
    a = df.loc[df[column] == first, "math"].to_numpy(dtype=float)
    b = df.loc[df[column] == second, "math"].to_numpy(dtype=float)
    result = stats.ttest_ind(a, b, equal_var=False)
    rows.append({
        "Сравнение": label,
        "Разность средних": a.mean() - b.mean(),
        "p-значение": result.pvalue,
        "Cohen's d": cohen_d_independent(a, b),
    })

multi = pd.DataFrame(rows)
m_tests = len(multi)
multi["p Бонферрони"] = np.minimum(multi["p-значение"] * m_tests, 1.0)

# Поправка Холма вручную.
holm_adjusted = np.empty(m_tests)
order = np.argsort(multi["p-значение"].to_numpy())
previous = 0.0
for rank, index in enumerate(order):
    value = (m_tests - rank) * multi["p-значение"].iloc[index]
    value = max(value, previous)
    previous = value
    holm_adjusted[index] = min(value, 1.0)
multi["p Холма"] = holm_adjusted

multi["|d|"] = multi["Cohen's d"].abs()

def effect_label(d):
    d = abs(d)
    if d < 0.2:
        return "пренебрежимо малый"
    if d < 0.5:
        return "малый"
    if d < 0.8:
        return "средний"
    return "большой"

multi["Размер эффекта"] = multi["Cohen's d"].map(effect_label)

multi_sorted = multi.sort_values("p-значение").reset_index(drop=True)
multi_display = multi_sorted.copy()
for column in ["p-значение", "p Бонферрони", "p Холма"]:
    multi_display[column] = multi_display[column].map(lambda value: f"{value:.3e}")
display(multi_display)

print("Все p-значения остаются < 0.05 после поправок:",
      bool((multi["p Холма"] < 0.05).all()))
