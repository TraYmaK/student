WITH target_subjects AS (
    SELECT DISTINCT r.Кодовый_номер_предмета
    FROM Студенческая_группа AS g
    JOIN Преподаватель_преподает_предметы_в_группах AS r
        ON r.Кодовый_номер_группы = g.Кодовый_номер_группы
    WHERE g.Название_группы = 'АС-8'
)
SELECT g.Кодовый_номер_группы
FROM Студенческая_группа AS g
WHERE NOT EXISTS (
    SELECT 1
    FROM target_subjects AS ts
    WHERE NOT EXISTS (
        SELECT 1
        FROM Преподаватель_преподает_предметы_в_группах AS r
        WHERE r.Кодовый_номер_группы = g.Кодовый_номер_группы
          AND r.Кодовый_номер_предмета = ts.Кодовый_номер_предмета
    )
);
