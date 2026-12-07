SELECT s."П#"
FROM S AS s
WHERE s."Статус" < (
    SELECT "Статус"
    FROM S
    WHERE "П#" = 'П1'
);
