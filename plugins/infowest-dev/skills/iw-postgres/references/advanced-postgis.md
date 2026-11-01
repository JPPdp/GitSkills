---
title: Index PostGIS Geometry and Use ST_DWithin for Spatial Queries
impact: MEDIUM
impactDescription: 100-1000x faster proximity queries on OSP/fiber data
tags: postgis, gist, spatial, st_dwithin, geography, gis
---

## Index PostGIS Geometry and Use ST_DWithin for Spatial Queries

Spatial columns need a GiST index, and the query has to be written so the planner can use it. The classic mistake is putting `ST_Distance(...) < x` in the `WHERE` clause: that computes distance for every row and cannot use the index. `ST_DWithin` is index-aware and does the bounding-box prefilter for you.

**Incorrect (ST_Distance in WHERE forces a full scan):**

```sql
create table service_locations (
  id bigint primary key,
  geom geometry(point, 4326)
);
-- no spatial index, and a distance function the index cannot help with
select id from service_locations
where st_distance(geom, st_setsrid(st_makepoint(-113.58, 37.10), 4326)) < 0.01;
-- Seq Scan: ST_Distance runs per row; the 0.01 is also degrees, not meters
```

**Correct (GiST index + ST_DWithin, geography for real-world distance):**

```sql
-- geography stores lon/lat and measures in meters; geometry measures in the SRID's
-- units (degrees for 4326). Use geography when "within 500 m" must mean meters.
-- Changing the type rewrites the table under an ACCESS EXCLUSIVE lock; schedule it.
alter table service_locations
  alter column geom type geography(point, 4326) using geom::geography;

create index service_locations_geom_gist
  on service_locations using gist (geom);

-- ST_DWithin uses the GiST index (bounding-box prefilter, then exact test)
select id from service_locations
where st_dwithin(geom, st_makepoint(-113.58, 37.10)::geography, 500);  -- 500 meters
```

geography vs geometry: use `geography` for correct distances/areas over lon/lat (fiber drops within N meters of a pole). Use `geometry` in a projected SRID when you need fast planar math or operators PostGIS only supports on geometry. Do not mix them in one predicate.

The `&&` operator tests bounding-box overlap only, not true geometry intersection. It is fast (pure index) and useful as a coarse filter, but `a && b` being true does not mean the shapes actually intersect; follow it with `ST_Intersects` when you need the exact answer.

Keep statistics fresh after bulk loads. GiST selectivity estimates come from `ANALYZE`; right after importing a Vetro/OSP extract the planner has stale or empty stats and may ignore the spatial index or pick a bad join. Run `analyze` before judging a plan:

```sql
analyze service_locations;
explain (analyze, buffers)
select id from service_locations
where st_dwithin(geom, st_makepoint(-113.58, 37.10)::geography, 500);
-- expect: Index Scan using service_locations_geom_gist
```

Reference: [PostGIS Spatial Indexing](https://postgis.net/workshops/postgis-intro/indexing.html)
