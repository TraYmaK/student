SELECT DISTINCT spj."Д#"
FROM S AS s
JOIN SPJ AS spj ON spj."П#" = s."П#"
JOIN J AS j ON j."ПР#" = spj."ПР#"
WHERE s."Город" = 'Лондон'
  AND j."Город" = 'Лондон';
