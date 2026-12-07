WITH qualifying_projects AS (
    SELECT DISTINCT spj."ПР#"
    FROM SPJ AS spj
    JOIN S AS s ON s."П#" = spj."П#"
    JOIN J AS j ON j."ПР#" = spj."ПР#"
    WHERE s."Город" = j."Город"
),
parts_per_project AS (
    SELECT DISTINCT "Д#", "ПР#"
    FROM SPJ
)
SELECT p."Д#"
FROM P AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM qualifying_projects AS q
    WHERE NOT EXISTS (
        SELECT 1
        FROM parts_per_project AS pp
        WHERE pp."ПР#" = q."ПР#"
          AND pp."Д#" = p."Д#"
    )
);
