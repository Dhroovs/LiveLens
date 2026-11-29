-- Run as the warehouse owner after dbt build. Provision the LOGIN role with
-- an environment-supplied password before granting these permissions.
GRANT USAGE ON SCHEMA gold TO livelens_gold_reader;
GRANT SELECT ON gold.gold_daily_sources, gold.gold_daily_topics TO livelens_gold_reader;
ALTER ROLE livelens_gold_reader SET default_transaction_read_only = on;
ALTER ROLE livelens_gold_reader SET statement_timeout = '3s';
