SELECT spj."Д#"
FROM S AS s
JOIN SPJ AS spj ON spj."П#" = s."П#"
WHERE s."Город" = 'Лондон'
UNION
SELECT spj."Д#"
FROM SPJ AS spj
JOIN J AS j ON j."ПР#" = spj."ПР#"
WHERE j."Город" = 'Лондон';
