# Лабораторная работа №2

## Первая часть

`main.cpp` содержит самостоятельно реализованный медианный фильтр без
сторонних библиотек.

## Вторая часть

`opencv_filters.cpp` использует библиотеку OpenCV и применяет к исходному
изображению пять фильтров:

1. медианный;
2. усредняющий;
3. гауссов;
4. повышения резкости;
5. Собеля для выделения границ.

Поддерживаются изображения, которые умеет читать OpenCV, включая PNG, JPEG,
PGM и PPM.

## Сборка

```bash
g++ -std=c++17 -Wall -Wextra -pedantic main.cpp -o median_filter
g++ $(pkg-config --cflags opencv5) -std=c++17 -Wall -Wextra \
    opencv_filters.cpp $(pkg-config --libs opencv5) -o opencv_filters
```

## Запуск первой части

```bash
./median_filter <input.pgm|input.ppm> <output.pgm|output.ppm>
```

Пример:

```bash
./median_filter chb.pgm chb_result.pgm
```

Результаты:

```text
chb_result.pgm
chb_result_pgm.png
```

## Запуск второй части

```text
./opencv_filters color.png color_result
```

Будут созданы:

```text
color_result_median.png
color_result_mean.png
color_result_gaussian.png
color_result_sharpen.png
color_result_sobel.png
```
