-- Store the reader-reported signal strength for each RFID detection.
-- Nullable so historical events and readings without RSSI remain valid.
ALTER TABLE rfid_events ADD COLUMN rssi_dbm REAL;