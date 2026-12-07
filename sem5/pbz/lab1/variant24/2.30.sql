SELECT DISTINCT spj."Д#"
FROM SPJ AS spj
JOIN J AS j ON j."ПР#" = spj."ПР#"
WHERE j."Город" = 'Лондон';
