from __future__ import annotations

import os
import sqlite3
from datetime import date
from pathlib import Path
from flask import Flask, g, render_template, request, redirect, url_for, flash

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("DB_PATH", BASE_DIR / "campus_market.db"))

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "campus-secondhand-demo-secret")


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def dict_rows(cursor):
    return [dict(row) for row in cursor.fetchall()]


def query_all(sql: str, args: tuple = ()):
    return dict_rows(get_db().execute(sql, args))


def init_db(force: bool = False) -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if force and DB_PATH.exists():
        DB_PATH.unlink()
    if DB_PATH.exists():
        return

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    schema_path = BASE_DIR / "sql" / "database.sql"
    conn.executescript(schema_path.read_text(encoding="utf-8"))
    conn.commit()
    conn.close()


def generate_id(table: str, column: str, prefix: str) -> str:
    row = get_db().execute(
        f"SELECT MAX(CAST(SUBSTR({column}, 2) AS INTEGER)) AS max_num FROM {table}"
    ).fetchone()
    next_num = (row["max_num"] or 0) + 1
    return f"{prefix}{next_num:03d}"


@app.before_request
def ensure_database_exists():
    init_db(force=False)


@app.template_filter("status_text")
def status_text(value):
    return "已售出" if int(value) == 1 else "未售出"


@app.route("/")
def home():
    stats = {}
    stats["user_count"] = query_all('SELECT COUNT(*) AS c FROM "user"')[0]["c"]
    stats["item_count"] = query_all("SELECT COUNT(*) AS c FROM item")[0]["c"]
    stats["order_count"] = query_all("SELECT COUNT(*) AS c FROM orders")[0]["c"]
    stats["unsold_count"] = query_all("SELECT COUNT(*) AS c FROM item WHERE status = 0")[0]["c"]
    return render_template("home.html", stats=stats)


@app.route("/users")
def users():
    rows = query_all('SELECT user_id, user_name, phone FROM "user" ORDER BY user_id')
    return render_template("table.html", title="用户列表", rows=rows)


@app.route("/items")
def items():
    rows = query_all(
        '''
        SELECT item_id, item_name, category, price, status, seller_id
        FROM item
        ORDER BY item_id
        '''
    )
    return render_template("items.html", rows=rows)


@app.route("/orders")
def orders():
    rows = query_all(
        '''
        SELECT order_id, item_id, buyer_id, order_date
        FROM orders
        ORDER BY order_id
        '''
    )
    return render_template("table.html", title="订单列表", rows=rows)


@app.route("/operations", methods=["GET", "POST"])
def operations():
    db = get_db()

    if request.method == "POST":
        action = request.form.get("action", "")

        try:
            if action == "add_item":
                item_id = request.form.get("item_id", "").strip() or generate_id("item", "item_id", "i")
                item_name = request.form.get("item_name", "").strip()
                category = request.form.get("category", "").strip()
                price = float(request.form.get("price", "0"))
                seller_id = request.form.get("seller_id", "").strip()

                if not item_name or not category or not seller_id:
                    raise ValueError("商品名、类别和卖家不能为空。")
                if price < 0:
                    raise ValueError("价格不能小于 0。")

                db.execute(
                    '''
                    INSERT INTO item (item_id, item_name, category, price, status, seller_id)
                    VALUES (?, ?, ?, ?, 0, ?)
                    ''',
                    (item_id, item_name, category, price, seller_id),
                )
                db.commit()
                flash(f"已新增商品 {item_id}：{item_name}", "success")

            elif action == "update_price":
                item_id = request.form.get("item_id", "").strip()
                new_price = float(request.form.get("new_price", "0"))
                if new_price < 0:
                    raise ValueError("价格不能小于 0。")
                cur = db.execute("UPDATE item SET price = ? WHERE item_id = ?", (new_price, item_id))
                db.commit()
                if cur.rowcount == 0:
                    flash("没有找到对应商品。", "warning")
                else:
                    flash(f"已将商品 {item_id} 的价格修改为 {new_price:g}", "success")

            elif action == "delete_unsold":
                item_id = request.form.get("item_id", "").strip()
                row = db.execute("SELECT status FROM item WHERE item_id = ?", (item_id,)).fetchone()
                if row is None:
                    flash("没有找到对应商品。", "warning")
                elif int(row["status"]) != 0:
                    flash("该商品已售出，不能删除。", "danger")
                else:
                    db.execute("DELETE FROM item WHERE item_id = ?", (item_id,))
                    db.commit()
                    flash(f"已删除未售出商品 {item_id}", "success")
            else:
                flash("未知操作。", "warning")

        except sqlite3.IntegrityError as exc:
            db.rollback()
            flash(f"数据库完整性约束阻止了本次操作：{exc}", "danger")
        except ValueError as exc:
            db.rollback()
            flash(str(exc), "danger")
        except Exception as exc:
            db.rollback()
            flash(f"操作失败：{exc}", "danger")

        return redirect(url_for("operations"))

    users = query_all('SELECT user_id, user_name FROM "user" ORDER BY user_id')
    unsold_items = query_all("SELECT item_id, item_name FROM item WHERE status = 0 ORDER BY item_id")
    all_items = query_all("SELECT item_id, item_name, price, status FROM item ORDER BY item_id")
    return render_template("operations.html", users=users, unsold_items=unsold_items, all_items=all_items)


QUERY_CONFIG = {
    "unsold": {
        "title": "查询所有未售出的商品",
        "sql": "SELECT item_id, item_name, category, price, status, seller_id FROM item WHERE status = 0 ORDER BY item_id",
    },
    "price_gt_30": {
        "title": "查询价格大于 30 的商品",
        "sql": "SELECT item_id, item_name, category, price, status, seller_id FROM item WHERE price > 30 ORDER BY price DESC",
    },
    "daily_goods": {
        "title": "查询生活用品类商品（DailyGoods）",
        "sql": "SELECT item_id, item_name, category, price, status, seller_id FROM item WHERE category IN ('DailyGoods', '生活用品') ORDER BY item_id",
    },
    "seller_u001": {
        "title": "查询 u001 发布的所有商品",
        "sql": "SELECT item_id, item_name, category, price, status FROM item WHERE seller_id = 'u001' ORDER BY item_id",
    },
    "sold_buyers": {
        "title": "连接查询：所有已售商品及其买家姓名",
        "sql": '''
            SELECT i.item_id, i.item_name, i.price, u.user_name AS buyer_name, o.order_date
            FROM orders o
            JOIN item i ON o.item_id = i.item_id
            JOIN "user" u ON o.buyer_id = u.user_id
            ORDER BY o.order_id
        ''',
    },
    "order_details": {
        "title": "连接查询：每个订单的商品名 + 买家名 + 日期",
        "sql": '''
            SELECT o.order_id, i.item_name, u.user_name AS buyer_name, o.order_date
            FROM orders o
            JOIN item i ON o.item_id = i.item_id
            JOIN "user" u ON o.buyer_id = u.user_id
            ORDER BY o.order_id
        ''',
    },
    "seller_u001_purchased": {
        "title": "连接查询：卖家是 u001 的商品是否被购买",
        "sql": '''
            SELECT i.item_id, i.item_name, i.category, i.price,
                   CASE WHEN o.order_id IS NULL THEN '未购买' ELSE '已购买' END AS purchased_status,
                   o.buyer_id,
                   o.order_date
            FROM item i
            LEFT JOIN orders o ON i.item_id = o.item_id
            WHERE i.seller_id = 'u001'
            ORDER BY i.item_id
        ''',
    },
    "stats_total": {
        "title": "聚合：统计商品总数",
        "sql": "SELECT COUNT(*) AS item_total FROM item",
    },
    "stats_category": {
        "title": "聚合与分组：统计每类商品数量",
        "sql": "SELECT category, COUNT(*) AS item_count FROM item GROUP BY category ORDER BY item_count DESC, category",
    },
    "stats_avg_price": {
        "title": "聚合：计算所有商品平均价格",
        "sql": "SELECT ROUND(AVG(price), 2) AS average_price FROM item",
    },
    "stats_top_seller": {
        "title": "聚合与分组：查询发布商品数量最多的用户",
        "sql": '''
            SELECT u.user_id, u.user_name, COUNT(i.item_id) AS item_count
            FROM "user" u
            JOIN item i ON u.user_id = i.seller_id
            GROUP BY u.user_id, u.user_name
            ORDER BY item_count DESC, u.user_id
            LIMIT 1
        ''',
    },
    "view_sold": {
        "title": "视图：已售商品视图（商品名 + 买家 ID）",
        "sql": "SELECT * FROM v_sold_items ORDER BY item_name",
    },
    "view_unsold": {
        "title": "视图：未售商品视图",
        "sql": "SELECT * FROM v_unsold_items ORDER BY item_id",
    },
}


@app.route("/queries")
def queries():
    query_type = request.args.get("type", "unsold")
    config = QUERY_CONFIG.get(query_type, QUERY_CONFIG["unsold"])
    rows = query_all(config["sql"])
    return render_template(
        "queries.html",
        query_type=query_type,
        query_config=QUERY_CONFIG,
        title=config["title"],
        rows=rows,
    )


@app.route("/purchase", methods=["GET", "POST"])
def purchase():
    db = get_db()
    if request.method == "POST":
        item_id = request.form.get("item_id", "").strip()
        buyer_id = request.form.get("buyer_id", "").strip()
        order_date = request.form.get("order_date", "").strip() or date.today().isoformat()

        try:
            db.execute("BEGIN IMMEDIATE")

            item = db.execute("SELECT item_id, status FROM item WHERE item_id = ?", (item_id,)).fetchone()
            if item is None:
                raise ValueError("商品不存在。")
            if int(item["status"]) == 1:
                raise ValueError("该商品已售出，不能再次购买。")

            existing_order = db.execute("SELECT order_id FROM orders WHERE item_id = ?", (item_id,)).fetchone()
            if existing_order is not None:
                raise ValueError("该商品已经存在订单，不能重复购买。")

            order_id = generate_id("orders", "order_id", "o")
            db.execute(
                "INSERT INTO orders (order_id, item_id, buyer_id, order_date) VALUES (?, ?, ?, ?)",
                (order_id, item_id, buyer_id, order_date),
            )
            db.execute("UPDATE item SET status = 1 WHERE item_id = ?", (item_id,))
            db.commit()
            flash(f"购买成功：订单 {order_id} 已创建，商品 {item_id} 状态已改为已售出。", "success")

        except sqlite3.IntegrityError as exc:
            db.rollback()
            flash(f"购买失败：数据库约束阻止重复或非法交易。{exc}", "danger")
        except ValueError as exc:
            db.rollback()
            flash(f"购买失败：{exc}", "danger")
        except Exception as exc:
            db.rollback()
            flash(f"购买失败：{exc}", "danger")

        return redirect(url_for("purchase"))

    users = query_all('SELECT user_id, user_name FROM "user" ORDER BY user_id')
    unsold_items = query_all("SELECT item_id, item_name, price FROM item WHERE status = 0 ORDER BY item_id")
    all_items = query_all("SELECT item_id, item_name, price, status FROM item ORDER BY item_id")
    return render_template("purchase.html", users=users, unsold_items=unsold_items, all_items=all_items)


@app.route("/reset", methods=["POST"])
def reset():
    init_db(force=True)
    flash("数据库已恢复为初始数据。", "success")
    return redirect(url_for("home"))


if __name__ == "__main__":
    init_db(force=False)
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=True)
