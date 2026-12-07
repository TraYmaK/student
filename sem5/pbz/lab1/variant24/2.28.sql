SELECT j."ПР#"
FROM J AS j
WHERE NOT EXISTS (
    SELECT 1
    FROM SPJ AS spj
    JOIN S AS s ON s."П#" = spj."П#"
    JOIN P AS p ON p."Д#" = spj."Д#"
    WHERE spj."ПР#" = j."ПР#"
      AND s."Город" = 'Лондон'
      AND p."Цвет" = 'Красный'
);
