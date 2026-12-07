"""
Лабораторная работа № 1.
Основы статистических вычислений на Python.

Обычный Python-скрипт: те же расчёты, что и в lab1.ipynb.
Запуск:
    ~/venvs/statoiv-lab2/bin/python lab1.py
"""

import numpy as np
import matplotlib

matplotlib.use("Agg")  # сохраняем графики в файлы, без открытия окна
import matplotlib.pyplot as plt
from scipy import stats


# ---------------------------------------------------------------------------
# 1. Генерация выборок
# ---------------------------------------------------------------------------

# Фиксируем seed, чтобы результаты были воспроизводимыми.
rng = np.random.default_rng(42)
n = 500

normal_sample = rng.normal(loc=0, scale=1, size=n)
poisson_sample = rng.poisson(lam=3, size=n)

print(f"Объём каждой выборки: {n}")


# ---------------------------------------------------------------------------
# 2. Свои функции для статистик
# ---------------------------------------------------------------------------

def mean_manual(data):
    """Среднее арифметическое."""
    return np.sum(data) / len(data)


def variance_manual(data):
    """Несмещённая выборочная дисперсия: делим на n - 1."""
    average = mean_manual(data)
    return np.sum((data - average) ** 2) / (len(data) - 1)


def std_manual(data):
    """Стандартное отклонение — корень из дисперсии."""
    return variance_manual(data) ** 0.5


def quantile_manual(data, percent):
    """Квантиль с линейной интерполяцией."""
    ordered = np.sort(data)
    position = (len(ordered) - 1) * percent / 100
    left = int(position)
    right = min(left + 1, len(ordered) - 1)
    fraction = position - left
    return ordered[left] + fraction * (ordered[right] - ordered[left])


def median_manual(data):
    """Медиана — квантиль 50 %."""
    return quantile_manual(data, 50)


def skewness_manual(data):
    """Асимметрия — как scipy.stats.skew(bias=True)."""
    average = mean_manual(data)
    deviations = data - average
    second_moment = np.sum(deviations ** 2) / len(data)
    if second_moment == 0:
        return 0.0
    third_moment = np.sum(deviations ** 3) / len(data)
    return third_moment / second_moment ** 1.5


def excess_kurtosis_manual(data):
    """Избыточный эксцесс — как scipy.stats.kurtosis(bias=True)."""
    average = mean_manual(data)
    deviations = data - average
    second_moment = np.sum(deviations ** 2) / len(data)
    if second_moment == 0:
        return 0.0
    fourth_moment = np.sum(deviations ** 4) / len(data)
    return fourth_moment / second_moment ** 2 - 3


def calculate_statistics(data):
    """Все требуемые характеристики выборки."""
    return {
        "Среднее": mean_manual(data),
        "Дисперсия": variance_manual(data),
        "Станд. отклонение": std_manual(data),
        "Медиана": median_manual(data),
        "Квартиль 25%": quantile_manual(data, 25),
        "Квартиль 75%": quantile_manual(data, 75),
        "Асимметрия": skewness_manual(data),
        "Эксцесс": excess_kurtosis_manual(data),
    }


# ---------------------------------------------------------------------------
# 3. Проверка самописных функций
# ---------------------------------------------------------------------------

for sample_name, sample in [("Нормальная", normal_sample), ("Пуассона", poisson_sample)]:
    assert np.isclose(mean_manual(sample), np.mean(sample))
    assert np.isclose(variance_manual(sample), np.var(sample, ddof=1))
    assert np.isclose(std_manual(sample), np.std(sample, ddof=1))
    assert np.isclose(median_manual(sample), np.median(sample))
    assert np.isclose(quantile_manual(sample, 25), np.percentile(sample, 25))
    assert np.isclose(quantile_manual(sample, 75), np.percentile(sample, 75))
    assert np.isclose(skewness_manual(sample), stats.skew(sample, bias=True))
    assert np.isclose(excess_kurtosis_manual(sample), stats.kurtosis(sample, bias=True))
    print(f"{sample_name}: все 8 статистик совпали с NumPy/SciPy.")


# ---------------------------------------------------------------------------
# 4. Сравнение с теорией
# ---------------------------------------------------------------------------

theoretical = {
    "Нормальное N(0, 1)": {
        "Среднее": 0,
        "Дисперсия": 1,
        "Станд. отклонение": 1,
        "Медиана": 0,
        "Квартиль 25%": stats.norm.ppf(0.25),
        "Квартиль 75%": stats.norm.ppf(0.75),
        "Асимметрия": 0,
        "Эксцесс": 0,
    },
    "Пуассона λ=3": {
        "Среднее": 3,
        "Дисперсия": 3,
        "Станд. отклонение": np.sqrt(3),
        "Медиана": 3,
        "Квартиль 25%": stats.poisson.ppf(0.25, mu=3),
        "Квартиль 75%": stats.poisson.ppf(0.75, mu=3),
        "Асимметрия": 1 / np.sqrt(3),
        "Эксцесс": 1 / 3,
    },
}

samples = {
    "Нормальное N(0, 1)": normal_sample,
    "Пуассона λ=3": poisson_sample,
}

for name, sample in samples.items():
    print(f"\n{name}")
    print(f"{'Характеристика':<22} {'Выборочная':>14} {'Теоретическая':>16}")
    observed = calculate_statistics(sample)
    for statistic_name, observed_value in observed.items():
        theoretical_value = theoretical[name][statistic_name]
        print(f"{statistic_name:<22} {observed_value:>14.4f} {theoretical_value:>16.4f}")


# ---------------------------------------------------------------------------
# 5. Гистограмма непрерывного распределения и столбцы для дискретного
# ---------------------------------------------------------------------------

fig, axes = plt.subplots(1, 2, figsize=(12, 4))

x_normal = np.linspace(-4, 4, 400)
axes[0].hist(normal_sample, bins=25, density=True, alpha=0.65, edgecolor="black", label="Выборка")
axes[0].plot(x_normal, stats.norm.pdf(x_normal, loc=0, scale=1), color="red", lw=2, label="Теоретическая плотность")
axes[0].set_title("Непрерывное: N(0, 1)")
axes[0].set_xlabel("Значение")
axes[0].set_ylabel("Плотность")
axes[0].legend()
axes[0].grid(alpha=0.2)

poisson_values = np.arange(0, int(max(poisson_sample.max(), stats.poisson.ppf(0.999, mu=3))) + 1)
empirical_probabilities = np.array([(poisson_sample == value).mean() for value in poisson_values])
theoretical_probabilities = stats.poisson.pmf(poisson_values, mu=3)
axes[1].bar(poisson_values, empirical_probabilities, alpha=0.65, edgecolor="black", label="Доля в выборке")
axes[1].plot(poisson_values, theoretical_probabilities, "ro-", lw=1.5, label="Теоретическая вероятность")
axes[1].set_title("Дискретное: Пуассон (λ = 3)")
axes[1].set_xlabel("Целое значение")
axes[1].set_ylabel("Вероятность")
axes[1].set_xticks(poisson_values)
axes[1].legend()
axes[1].grid(axis="y", alpha=0.2)

plt.tight_layout()
plt.savefig("distributions.png", dpi=150)
plt.close(fig)
print("\nСохранён график distributions.png")


# ---------------------------------------------------------------------------
# 6. Закон больших чисел
# ---------------------------------------------------------------------------

sample_sizes = np.arange(1, 1001, 10)
if sample_sizes[-1] != 1000:
    sample_sizes = np.append(sample_sizes, 1000)

number_of_trajectories = 100
means = np.empty((number_of_trajectories, len(sample_sizes)))

for trajectory in range(number_of_trajectories):
    values = rng.poisson(lam=3, size=1000)
    cumulative_sums = np.cumsum(values)
    means[trajectory] = cumulative_sums[sample_sizes - 1] / sample_sizes

fig, ax = plt.subplots(figsize=(10, 5))
for trajectory_means in means:
    ax.plot(sample_sizes, trajectory_means, color="steelblue", alpha=0.2, lw=1)

ax.axhline(3, color="red", lw=2, label="Теоретическое среднее = 3")
ax.set_xlabel("Размер выборки n")
ax.set_ylabel("Выборочное среднее")
ax.set_title("Закон больших чисел для распределения Пуассона")
ax.legend()
ax.grid(alpha=0.25)
plt.tight_layout()
plt.savefig("law_of_large_numbers.png", dpi=150)
plt.close(fig)

print("Сохранён график law_of_large_numbers.png")
print("\nЗакон больших чисел:")
print("Теоретическое среднее: 3.0000")
print(f"Среднее по 100 траекториям при n=1000: {np.mean(means[:, -1]):.4f}")
print(f"Среднее первой траектории при n=1000: {means[0, -1]:.4f}")
print(f"Теоретическая стандартная ошибка при n=1000: {np.sqrt(3 / 1000):.4f}")


# ---------------------------------------------------------------------------
# 7. Центральная предельная теорема (дополнительная иллюстрация)
# ---------------------------------------------------------------------------

replications = 5000
clt_sizes = [1, 5, 30]
x_standard = np.linspace(-4, 4, 400)
fig, axes = plt.subplots(1, 3, figsize=(14, 4))

for ax, sample_size in zip(axes, clt_sizes):
    simulated_samples = rng.poisson(lam=3, size=(replications, sample_size))
    sample_means = simulated_samples.mean(axis=1)
    standard_means = (sample_means - 3) / np.sqrt(3 / sample_size)
    ax.hist(standard_means, bins=35, density=True, alpha=0.65, edgecolor="white", label="Моделирование")
    ax.plot(x_standard, stats.norm.pdf(x_standard), color="red", lw=2, label="Стандартная нормаль")
    ax.set_title(f"Размер выборки n = {sample_size}")
    ax.set_xlabel("Стандартизованное среднее")
    ax.set_ylabel("Плотность")
    ax.legend()
    ax.grid(alpha=0.2)

plt.suptitle("ЦПТ: распределение средних становится нормальным")
plt.tight_layout()
plt.savefig("central_limit_theorem.png", dpi=150)
plt.close(fig)
print("Сохранён график central_limit_theorem.png")
