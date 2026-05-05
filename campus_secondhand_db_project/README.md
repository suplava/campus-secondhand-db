# Campus Secondhand Trading Platform Database System

> 在线访问网址：部署后把你的网址填写到这里，例如 `https://campus-secondhand-db.onrender.com`

## 1. 项目简介

本项目实现“校园二手交易平台数据库系统”，使用 Flask + SQLite。系统包含首页、商品列表、用户列表、订单列表、查询展示、数据操作、购买商品等页面。

## 2. 本地运行步骤

1. 安装 Python 3.10 或更高版本。
2. 进入项目目录：
   ```bash
   cd campus_secondhand_db_project
   ```
3. 安装依赖：
   ```bash
   pip install -r requirements.txt
   ```
4. 启动网站：
   ```bash
   python app.py
   ```
5. 浏览器访问：
   ```text
   http://127.0.0.1:5000
   ```

首次访问时会自动生成 `campus_market.db`，并执行 `sql/database.sql` 创建三张表、触发器、视图和初始数据。

## 3. 在线部署步骤（Render 示例）

1. 新建 GitHub 仓库，把本项目全部文件上传。
2. 打开 Render，选择 `New` -> `Web Service`。
3. 连接 GitHub 仓库。
4. 设置：
   - Environment: Python
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `gunicorn app:app`
5. 部署成功后，Render 会给出一个可直接访问的网址。
6. 将该网址复制到 `project_report.docx` 和本 README 顶部的“在线访问网址”位置。

## 4. 数据库设计

三张主表：

- `user(user_id, user_name, phone)`
- `item(item_id, item_name, category, price, status, seller_id)`
- `orders(order_id, item_id, buyer_id, order_date)`

主要约束：

- 三张表均设置主键。
- `item.seller_id` 外键关联 `user.user_id`。
- `orders.buyer_id` 外键关联 `user.user_id`。
- `orders.item_id` 外键关联 `item.item_id`。
- `orders.item_id` 设置 `UNIQUE`，保证每个商品最多只能被交易一次。
- `item.status` 设置 `CHECK(status IN (0, 1))`。
- 触发器 `trg_orders_mark_sold` 在新增订单后自动把商品状态改为已售出。
- 触发器 `trg_item_no_unsell_when_ordered` 防止已有订单的商品被改回未售出。
- 触发器 `trg_item_delete_sold_guard` 防止删除已售商品或有订单的商品。

## 5. 功能说明

### 页面

- 首页：导航和统计卡片。
- 商品列表页面：显示 `item` 表数据。
- 用户列表页面：显示 `user` 表数据。
- 订单列表页面：显示 `orders` 表数据。
- 查询展示页面：展示基本查询、连接查询、聚合分组和视图。
- 数据操作页面：新增商品、修改价格、删除未售商品。
- 购买商品页面：新增订单并把商品状态改为已售出。

### 查询

基本查询：

1. 查询所有未售出的商品。
2. 查询价格大于 30 的商品。
3. 查询生活用品类商品，即 `DailyGoods`。
4. 查询 `u001` 发布的所有商品。

连接查询：

1. 查询所有已售商品及其买家姓名。
2. 查询每个订单：商品名 + 买家名 + 日期。
3. 查询卖家是 `u001` 的商品是否被购买。

聚合与分组：

1. 统计商品总数。
2. 统计每类商品数量。
3. 计算所有商品平均价格。
4. 查询发布商品数量最多的用户。

视图：

1. `v_sold_items`：已售商品视图，包含商品名 + 买家 ID。
2. `v_unsold_items`：未售商品视图。

业务逻辑：

- 在“购买商品”页面选择未售商品和买家。
- 系统使用事务执行：插入订单、修改商品状态为已售出。
- 如果商品已售出或已存在订单，则购买失败并回滚。

## 6. 简答：安全性

1. 如何防止普通用户删除数据？
   - 在应用层只给管理员提供删除入口，普通用户页面不提供删除按钮。
   - 在数据库层建立不同权限的账号，普通用户账号不授予 `DELETE` 权限。
   - 删除操作必须使用 POST 请求，并在后端再次检查商品状态；本项目中已售商品或已有订单商品会被触发器阻止删除。

2. 如何限制用户只能查询数据？
   - 为普通用户创建只读数据库账号，只授予 `SELECT` 权限。
   - 普通用户只能访问查询页面或只读 API。
   - 生产环境中可把写操作放到管理员角色下，并增加登录认证与角色校验。

## 7. 简答：并发与恢复

1. 两个用户同时购买同一商品会出现什么问题？
   - 如果没有事务和锁，两个用户可能同时读到商品未售出，然后都创建订单，造成同一商品被重复购买。

2. 如何解决？
   - 使用事务，把“检查状态、插入订单、修改状态”作为一个原子操作。
   - 使用 `orders.item_id UNIQUE` 约束保证商品只能出现在订单表一次。
   - 使用数据库锁或行级锁；本项目在 SQLite 中使用 `BEGIN IMMEDIATE` 提前获得写锁。

3. 如果系统崩溃，如何恢复订单数据？
   - 数据库依靠事务日志或 WAL 保证已提交事务不会丢失，未提交事务会回滚。
   - 定期备份数据库文件。
   - 服务器恢复后重新打开数据库，SQLite 会根据日志自动完成恢复。
