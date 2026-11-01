---
title: Score Fuzzy Name Matches in a CTE, With Exact Tiers Above pg_trgm
impact: HIGH
impactDescription: exact hits never dropped by the fuzzy threshold; no silent mislabels or refused matches at tier boundaries
tags: pg_trgm, similarity, fuzzy-matching, name-resolution, float4, numeric
---

## Score Fuzzy Name Matches in a CTE, With Exact Tiers Above pg_trgm

A name resolver that mixes exact, alias, substring and `pg_trgm` tiers must compute every tier
before filtering, compare tier constants in `numeric`, and keep the exact-match tokens out of the
column the trigram tier reads. Each of these bit InfoWest's site resolver (366 sites, eight
consumers) in 2026-09, and every failure was silent: a wrong label, a refused match, or a missing
row — never an error.

**Incorrect (fuzzy threshold in the WHERE drops stronger hits; float4 labels; tokens in the fuzzy column):**

```sql
-- 1. an aliases[] hit (the 0.95 tier) whose trigram similarity is low is filtered out:
--    the WHERE never mentions aliases, so that tier is never reached
select site_key, ams_name
from site_directory
where lower(ams_alias) = $1 or similarity(search_text, $2) >= 0.3
order by similarity(search_text, $2) desc;

-- 2. similarity() is float4, so GREATEST promotes the constants to float4 and
--    float4 0.95 sits a hair UNDER numeric 0.95: the 'exact' label is unreachable
select *, case when sim >= 0.95 then 'exact' else 'fuzzy' end as matched_via
from (select greatest(case when $1 = any(aliases) then 0.95 else 0 end,
                      similarity(search_text, $2)) as sim from site_directory) s;
```

**Correct (score in a CTE, filter on the computed column, numeric cast, exact tokens outside the fuzzy column):**

```sql
with scored as (
  select site_key, ams_name,
         greatest(
           case when lower(ams_alias) = $1 then 1.0 else 0 end,                 -- exact
           case when $1 = any(aliases) or $2 = any(aliases) then 0.95 else 0 end, -- alias
           case when position($2 in lower(ams_name)) > 0 then 0.9 else 0 end,    -- substring
           similarity(search_text, $2)::numeric                                  -- fuzzy
         ) as sim
  from site_directory)
select *, case when sim >= 1.0 then 'exact' when sim >= 0.95 then 'alias'
               when sim >= 0.9 then 'substring' else 'trigram' end as matched_via
from scored
where sim >= 0.3
order by sim desc
limit 10;
```

- `position()` instead of `LIKE` so `%` and `_` in user input need no escaping.
- Normalize BOTH sides the same way (lowercase, apostrophes removed, punctuation runs to one
  space) — `Jacks Peak` must meet `Jack's Peak`, and `CDC Main St. Office` must equal itself.
- `aliases text[]` is the exact tier; `search_text` is the trigram tier. Adding short tokens
  (bare alias suffixes such as `wbh`) to `aliases` is safe; letting them bleed into
  `search_text` dilutes the trigram space for every other query. Build the fuzzy column first,
  then append exact-only tokens — the ordering is the whole safety argument.
- Decide match / ambiguous / none in application code on the returned scores, and write the
  margin with an epsilon: `1.0 - 0.9 >= 0.1` is **false** in IEEE doubles (0.0999…98), so a
  bare `>= 0.1` refuses the exact-over-substring case the margin exists for. Pin the boundary
  pair in a test (`1.0` over `0.9` matches; `0.95` over `0.9` is ambiguous).
- Before changing the scoring, diff verdicts over every name in the table with the old and new
  SQL against the live data; a confident match that moves to a different row is the regression
  that matters, new matches where there were none are the point.

Reference: [pg_trgm](https://www.postgresql.org/docs/current/pgtrgm.html)
