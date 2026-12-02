-- MySQL schema for the EV Charging Records Manager (Lab Exercise 10)
-- Run in MySQL Workbench / the mysql client, or let `python setup_db.py mysql ...` do it for you.
-- Requires MySQL 8.0.16+ for CHECK constraints to be enforced.

CREATE DATABASE IF NOT EXISTS ev_charging;
USE ev_charging;

CREATE TABLE IF NOT EXISTS charging_records (
    record_id                      INT AUTO_INCREMENT PRIMARY KEY,
    date_time                      DATETIME    NOT NULL,
    city_zone                      VARCHAR(20) NOT NULL,
    station_type                   VARCHAR(20) NOT NULL,
    vehicles_charged               INT         NOT NULL,
    avg_charging_duration_minutes  DOUBLE      NOT NULL,
    energy_dispensed_kwh           DOUBLE      NOT NULL,
    grid_load_mw                   DOUBLE      NOT NULL,
    renewable_energy_pct           DOUBLE      NOT NULL,
    peak_demand_risk               VARCHAR(10) NOT NULL,
    CONSTRAINT chk_zone     CHECK (city_zone IN ('Central','East','North','South','West')),
    CONSTRAINT chk_station  CHECK (station_type IN ('Fast','Normal','Supercharger')),
    CONSTRAINT chk_risk     CHECK (peak_demand_risk IN ('Low','Medium','High')),
    CONSTRAINT chk_vehicles CHECK (vehicles_charged >= 0),
    CONSTRAINT chk_renew    CHECK (renewable_energy_pct BETWEEN 0 AND 100),
    INDEX idx_dt (date_time),
    INDEX idx_zone (city_zone)
) ENGINE=InnoDB;

-- Sample row (the 2,800 records are loaded by setup_db.py or the app's "Load sample data" button):
-- INSERT INTO charging_records (date_time, city_zone, station_type, vehicles_charged,
--   avg_charging_duration_minutes, energy_dispensed_kwh, grid_load_mw, renewable_energy_pct, peak_demand_risk)
-- VALUES ('2024-01-01 00:00:00', 'Central', 'Supercharger', 9, 101.6, 238.64, 179.28, 59.1, 'Medium');
