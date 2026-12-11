ALTER TABLE crop_lots ADD COLUMN lot_version INTEGER NOT NULL DEFAULT 1 CHECK (lot_version > 0);
CREATE TRIGGER inventory_no_update BEFORE UPDATE ON inventory_movements
BEGIN SELECT RAISE(ABORT, 'inventory history is append-only'); END;
CREATE TRIGGER inventory_no_delete BEFORE DELETE ON inventory_movements
BEGIN SELECT RAISE(ABORT, 'inventory history is append-only'); END;
CREATE TRIGGER sale_no_update BEFORE UPDATE ON sales
BEGIN SELECT RAISE(ABORT, 'sale history is append-only'); END;
CREATE TRIGGER sale_no_delete BEFORE DELETE ON sales
BEGIN SELECT RAISE(ABORT, 'sale history is append-only'); END;
CREATE TRIGGER verification_no_update BEFORE UPDATE ON verification_events
BEGIN SELECT RAISE(ABORT, 'review history is append-only'); END;
CREATE TRIGGER verification_no_delete BEFORE DELETE ON verification_events
BEGIN SELECT RAISE(ABORT, 'review history is append-only'); END;
