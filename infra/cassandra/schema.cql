-- Campus Meal Pass — Cassandra High-Volume Event History Schema

CREATE KEYSPACE IF NOT EXISTS campus_meal_pass
WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1};

USE campus_meal_pass;

-- Partitioned by (kitchen_id, meal_date), clustered by event_time DESC
CREATE TABLE IF NOT EXISTS meal_events_by_kitchen_day (
    kitchen_id      text,
    meal_date       date,
    event_time      timestamp,
    event_id        text,
    meal_slot_id    text,
    user_id         text,
    meal_type       text,
    is_nonveg       boolean,
    event_type      text,
    details_json    text,
    PRIMARY KEY ((kitchen_id, meal_date), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);

-- Partitioned by (user_id, month 'YYYY-MM'), clustered by event_time DESC
CREATE TABLE IF NOT EXISTS meal_events_by_user (
    user_id         text,
    month           text,
    event_time      timestamp,
    event_id        text,
    kitchen_id      text,
    meal_slot_id    text,
    meal_type       text,
    event_type      text,
    amount_paise    bigint,
    details_json    text,
    PRIMARY KEY ((user_id, month), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);

-- Partitioned by order_id (or meal_slot_id), clustered by event_time ASC
CREATE TABLE IF NOT EXISTS delivery_events_by_order (
    order_id        text,
    event_time      timestamp,
    event_id        text,
    kitchen_id      text,
    drop_point      text,
    status          text,
    actor           text,
    details_json    text,
    PRIMARY KEY ((order_id), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time ASC, event_id ASC);
