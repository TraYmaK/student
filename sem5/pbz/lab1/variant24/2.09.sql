SELECT DISTINCT spj."Д#"
FROM S AS s
JOIN SPJ AS spj ON spj."П#" = s."П#"
WHERE s."Город" = 'Лондон';
