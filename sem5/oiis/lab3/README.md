# Лабораторная работа №3

## Улучшение яркостно-контрастных характеристик изображений

`main.cpp` содержит реализацию выравнивания яркости (эквализации
гистограммы) без сторонних библиотек. Программа:

1. читает бинарные PGM (P5) и PPM (P6);
2. строит гистограмму яркости;
3. строит таблицу преобразования по накопленной функции распределения;
4. применяет преобразование (для цвета — только к яркости в пространстве
   YCbCr, чтобы не искажать оттенки);
5. сохраняет результат в PGM/PPM и PNG;
6. сохраняет гистограммы яркости до и после обработки и выводит статистики
   (среднее, отклонение, минимум, максимум, энтропию).

## Сборка

```bash
g++ -std=c++17 -Wall -Wextra -pedantic main.cpp -o histogram_equalization
```

## Запуск

```bash
./histogram_equalization <input.pgm|input.ppm> <output.pgm|output.ppm>
```

Примеры:

```bash
./histogram_equalization chb.pgm chb_equalized.pgm
./histogram_equalization color.ppm color_equalized.ppm
```

Для каждого запуска создаются:

```text
<output>                        результат в растровом формате;
<output>_<ext>.png              результат в PNG;
<output>_hist_before.png        гистограмма до обработки;
<output>_hist_after.png         гистограмма после обработки.
```

Например, для `chb_equalized.pgm`:

```text
chb_equalized.pgm
chb_equalized_pgm.png
chb_equalized_hist_before.png
chb_equalized_hist_after.png
```

## Результаты

| Изображение | Среднее до/после | Отклонение до/после |
|---|---|---|
| `chb.pgm` (430×658, PGM) | 165,40 / 129,89 | 63,65 / 75,53 |
| `color.ppm` (736×734, PPM) | 64,78 / 121,74 | 52,47 / 75,12 |

## Отчёт

`report.tex` — исходный текст отчёта, `report.pdf` — собранный отчёт.

```bash
pdflatex report.tex
pdflatex report.tex
```
