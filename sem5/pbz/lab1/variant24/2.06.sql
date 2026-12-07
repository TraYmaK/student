SELECT DISTINCT s."П#", spj."Д#", spj."ПР#"
FROM S AS s
JOIN SPJ AS spj ON spj."П#" = s."П#"
JOIN P AS p ON p."Д#" = spj."Д#"
JOIN J AS j ON j."ПР#" = spj."ПР#"
WHERE s."Город" = p."Город"
  AND p."Город" = j."Город";
