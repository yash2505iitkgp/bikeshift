-- Same hour keyed on the local timestamps published in the archive.
-- This January-only window has no daylight-saving change.
CREATE TEMP VIEW events AS
SELECT start_station AS station, substr(started_at,1,13)||':00:00' AS hour, 0 AS arrivals, 1 AS departures
FROM rides WHERE start_station <> '' AND started_at >= '2025-01-02' AND started_at < '2025-02-01'
UNION ALL
SELECT end_station, substr(ended_at,1,13)||':00:00', 1, 0
FROM rides WHERE end_station <> '' AND ended_at >= '2025-01-02' AND ended_at < '2025-02-01';

CREATE TEMP VIEW selected AS
SELECT station, COUNT(*) AS training_events
FROM events WHERE hour < '2025-01-16' GROUP BY station
ORDER BY training_events DESC, station ASC LIMIT 12;

CREATE TEMP VIEW station_hours AS
WITH RECURSIVE hours(hour) AS (
  SELECT '2025-01-02 00:00:00'
  UNION ALL SELECT datetime(hour,'+1 hour') FROM hours
  WHERE hour < '2025-01-31 23:00:00'
), counts AS (
  SELECT e.station,e.hour,SUM(arrivals) arrivals,SUM(departures) departures
  FROM events e JOIN selected s USING(station) GROUP BY e.station,e.hour
)
SELECT s.station,h.hour,COALESCE(c.arrivals,0) AS arrivals,
       COALESCE(c.departures,0) AS departures,
       COALESCE(c.arrivals,0)-COALESCE(c.departures,0) AS net
FROM selected s CROSS JOIN hours h LEFT JOIN counts c ON c.station=s.station AND c.hour=h.hour;
