PRAGMA foreign_keys = ON;

DROP VIEW IF EXISTS v_sold_items;
DROP VIEW IF EXISTS v_unsold_items;
DROP TRIGGER IF EXISTS trg_orders_mark_sold;
DROP TRIGGER IF EXISTS trg_orders_item_unique;
DROP TRIGGER IF EXISTS trg_item_no_unsell_when_ordered;
DROP TRIGGER IF EXISTS trg_item_delete_sold_guard;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS item;
DROP TABLE IF EXISTS "user";

CREATE TABLE "user" (
    user_id   TEXT PRIMARY KEY,
    user_name TEXT NOT NULL,
    phone     TEXT NOT NULL UNIQUE
);

CREATE TABLE item (
    item_id   TEXT PRIMARY KEY,
    item_name TEXT NOT NULL,
    category  TEXT NOT NULL,
    price     REAL NOT NULL CHECK (price >= 0),
    status    INTEGER NOT NULL DEFAULT 0 CHECK (status IN (0, 1)),
    seller_id TEXT NOT NULL,
    FOREIGN KEY (seller_id) REFERENCES "user"(user_id)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
);

CREATE TABLE orders (
    order_id   TEXT PRIMARY KEY,
    item_id    TEXT NOT NULL UNIQUE,
    buyer_id   TEXT NOT NULL,
    order_date TEXT NOT NULL,
    FOREIGN KEY (item_id) REFERENCES item(item_id)
        ON UPDATE CASCADE
        ON DELETE RESTRICT,
    FOREIGN KEY (buyer_id) REFERENCES "user"(user_id)
        ON UPDATE CASCADE
        ON DELETE RESTRICT
);

CREATE TRIGGER trg_orders_mark_sold
AFTER INSERT ON orders
FOR EACH ROW
BEGIN
    UPDATE item SET status = 1 WHERE item_id = NEW.item_id;
END;

CREATE TRIGGER trg_orders_item_unique
BEFORE INSERT ON orders
FOR EACH ROW
WHEN EXISTS (SELECT 1 FROM orders WHERE item_id = NEW.item_id)
BEGIN
    SELECT RAISE(ABORT, 'This item already has an order.');
END;

CREATE TRIGGER trg_item_no_unsell_when_ordered
BEFORE UPDATE OF status ON item
FOR EACH ROW
WHEN NEW.status = 0 AND EXISTS (SELECT 1 FROM orders WHERE item_id = OLD.item_id)
BEGIN
    SELECT RAISE(ABORT, 'Ordered item must keep status = 1.');
END;

CREATE TRIGGER trg_item_delete_sold_guard
BEFORE DELETE ON item
FOR EACH ROW
WHEN OLD.status = 1 OR EXISTS (SELECT 1 FROM orders WHERE item_id = OLD.item_id)
BEGIN
    SELECT RAISE(ABORT, 'Sold or ordered item cannot be deleted.');
END;

INSERT INTO "user" (user_id, user_name, phone) VALUES
('u001', 'ZhangSan', '13800000001'),
('u002', 'LiSi',     '13800000002'),
('u003', 'WangWu',   '13800000003'),
('u004', 'ZhaoLiu',  '13800000004');

INSERT INTO item (item_id, item_name, category, price, status, seller_id) VALUES
('i001', 'CalculusBook',     'Book',        20, 0, 'u001'),
('i002', 'DeskLamp',         'DailyGoods',  35, 1, 'u002'),
('i003', 'Microcontroller',  'Electronics', 80, 0, 'u001'),
('i004', 'Chair',            'Furniture',   50, 1, 'u003'),
('i005', 'WaterBottle',      'DailyGoods',  15, 0, 'u004');

INSERT INTO orders (order_id, item_id, buyer_id, order_date) VALUES
('o001', 'i002', 'u001', '2024-05-01'),
('o002', 'i004', 'u002', '2024-05-03');

CREATE VIEW v_sold_items AS
SELECT i.item_name, o.buyer_id
FROM item i
JOIN orders o ON i.item_id = o.item_id;

CREATE VIEW v_unsold_items AS
SELECT item_id, item_name, category, price, status, seller_id
FROM item
WHERE status = 0;
