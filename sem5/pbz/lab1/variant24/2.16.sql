SELECT COALESCE(SUM("S"), 0) AS "Общее_количество"
FROM SPJ
WHERE "П#" = 'П1'
  AND "Д#" = 'Д1';
