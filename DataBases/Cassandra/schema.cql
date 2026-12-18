CREATE KEYSPACE IF NOT EXISTS smartenergy
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'datacenter1': 1
};

USE smartenergy;

CREATE TABLE IF NOT EXISTS measurements_by_sensor_day (
    sensor_id TEXT,
    day DATE,
    time TIMESTAMP,
    measure_id UUID,
    power_w FLOAT,
    voltage_v FLOAT,
    current_a FLOAT,
    PRIMARY KEY ((sensor_id, day), time, measure_id)
)
WITH CLUSTERING ORDER BY (time DESC, measure_id ASC);