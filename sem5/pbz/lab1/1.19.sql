SELECT DISTINCT g.Кодовый_номер_группы
FROM Студенческая_группа AS g
JOIN Преподаватель AS t
    ON instr(
        upper(replace(t.Специальность, '_', ' ')),
        upper(replace(g.Специальность, '_', ' '))
    ) > 0;
