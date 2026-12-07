SELECT DISTINCT p."Цвет"
FROM SPJ AS spj
JOIN P AS p ON p."Д#" = spj."Д#"
WHERE spj."П#" = 'П1';
