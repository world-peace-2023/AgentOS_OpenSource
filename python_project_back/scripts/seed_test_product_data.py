"""Seed product-oriented sample data for the MySQL `test` data source.

This script is safe to run more than once. It creates a product master table,
links existing sales orders to products, adds several realistic sales rows, and
syncs table/field comments into the app data dictionary so Text2SQL can pick the
right tables more reliably.
"""
from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path
from urllib.parse import quote_plus

from sqlalchemy import create_engine, inspect, text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from db_models.db_models import DataSource, TableMetadata, User
from utils.db import SessionLocal


DATA_SOURCE_ID = 2


PRODUCT_ROWS = [
    {
        "product_code": "P-HW-001",
        "product_name": "智能台灯",
        "category": "硬件",
        "brand": "光启智能",
        "supplier_name": "星河供应链",
        "launch_date": "2025-09-15",
        "standard_price": Decimal("199.00"),
        "cost_price": Decimal("92.00"),
        "stock_quantity": 320,
        "product_status": "在售",
        "target_customer": "家庭用户、学生、办公人群",
        "description": "支持亮度调节和护眼模式的智能照明产品。",
    },
    {
        "product_code": "P-HW-002",
        "product_name": "AI学习机",
        "category": "硬件",
        "brand": "启智未来",
        "supplier_name": "远山电子",
        "launch_date": "2025-11-01",
        "standard_price": Decimal("1299.00"),
        "cost_price": Decimal("780.00"),
        "stock_quantity": 86,
        "product_status": "在售",
        "target_customer": "K12学生、教育机构",
        "description": "面向学习辅导场景的 AI 智能终端。",
    },
    {
        "product_code": "P-CR-001",
        "product_name": "数据挖掘课程",
        "category": "课程",
        "brand": "AgentOS Academy",
        "supplier_name": "自研内容",
        "launch_date": "2025-08-10",
        "standard_price": Decimal("499.00"),
        "cost_price": Decimal("80.00"),
        "stock_quantity": 9999,
        "product_status": "在售",
        "target_customer": "数据分析师、运营人员、研发人员",
        "description": "包含数据预处理、关联分析、聚类、分类和业务案例实战。",
    },
    {
        "product_code": "P-OA-001",
        "product_name": "机械键盘",
        "category": "办公设备",
        "brand": "KeyPro",
        "supplier_name": "北辰外设",
        "launch_date": "2025-10-20",
        "standard_price": Decimal("329.00"),
        "cost_price": Decimal("185.00"),
        "stock_quantity": 140,
        "product_status": "在售",
        "target_customer": "办公人群、程序员、游戏用户",
        "description": "适合长期输入场景的办公外设。",
    },
    {
        "product_code": "P-SW-001",
        "product_name": "云存储服务",
        "category": "软件服务",
        "brand": "AgentOS Cloud",
        "supplier_name": "自研服务",
        "launch_date": "2025-06-01",
        "standard_price": Decimal("2999.00"),
        "cost_price": Decimal("900.00"),
        "stock_quantity": 9999,
        "product_status": "在售",
        "target_customer": "企业客户、项目团队",
        "description": "面向企业的云端文件存储、备份和权限管理服务。",
    },
    {
        "product_code": "P-OA-002",
        "product_name": "人体工学椅",
        "category": "办公设备",
        "brand": "坐享科技",
        "supplier_name": "海川家居",
        "launch_date": "2025-12-05",
        "standard_price": Decimal("899.00"),
        "cost_price": Decimal("520.00"),
        "stock_quantity": 42,
        "product_status": "在售",
        "target_customer": "企业行政、远程办公人群",
        "description": "适合长时间办公的人体工学座椅。",
    },
    {
        "product_code": "P-SW-002",
        "product_name": "RAG评测服务",
        "category": "软件服务",
        "brand": "AgentOS Cloud",
        "supplier_name": "自研服务",
        "launch_date": "2026-06-01",
        "standard_price": Decimal("1999.00"),
        "cost_price": Decimal("600.00"),
        "stock_quantity": 9999,
        "product_status": "预售",
        "target_customer": "AI应用团队、知识库运营团队",
        "description": "用于评估 RAG 系统召回率、忠实度、答案相关性和引用质量。",
    },
]


EXTRA_SALES_ROWS = [
    ("SO202606001", "2026-06-03", "星河科技", "华东", "企业直销", "P-SW-002", 3, "待交付"),
    ("SO202606002", "2026-06-08", "清源咨询", "华南", "线上商城", "P-CR-001", 28, "已完成"),
    ("SO202606003", "2026-06-12", "北辰制造", "华北", "企业直销", "P-HW-002", 6, "已完成"),
    ("SO202607001", "2026-07-02", "海川贸易", "西南", "渠道代理", "P-OA-002", 12, "待发货"),
    ("SO202607002", "2026-07-06", "南风设计", "华南", "线下门店", "P-OA-001", 22, "已完成"),
]


SALES_PRODUCT_NAME_MAP = {
    "智能台灯": "P-HW-001",
    "AI学习机": "P-HW-002",
    "数据挖掘课程": "P-CR-001",
    "机械键盘": "P-OA-001",
    "云存储服务": "P-SW-001",
    "人体工学椅": "P-OA-002",
    "RAG评测服务": "P-SW-002",
}


METADATA_COMMENTS: dict[tuple[str, str | None], str] = {
    ("test_products", None): (
        "标准测试表：产品主数据。保存产品编码、名称、品类、品牌、供应商、售价、成本、库存和状态；"
        "适合与 test_sales_orders 通过 product_code 联合查询产品销售、毛利和库存。"
    ),
    ("test_products", "id"): "产品主键ID，自增字段。",
    ("test_products", "product_code"): "产品编码，唯一业务编号，可与 test_sales_orders.product_code 关联。",
    ("test_products", "product_name"): "产品名称，例如智能台灯、数据挖掘课程、云存储服务。",
    ("test_products", "category"): "产品品类，例如硬件、课程、软件服务、办公设备。",
    ("test_products", "brand"): "产品品牌或服务品牌。",
    ("test_products", "supplier_name"): "供应商名称，自研产品填写自研内容或自研服务。",
    ("test_products", "launch_date"): "产品上市日期，可用于分析新品。",
    ("test_products", "standard_price"): "产品标准售价。",
    ("test_products", "cost_price"): "产品成本价，用于计算毛利和毛利率。",
    ("test_products", "stock_quantity"): "当前库存数量，软件服务和课程可使用较大虚拟库存。",
    ("test_products", "product_status"): "产品状态，例如在售、预售、停售。",
    ("test_products", "target_customer"): "目标客户群体。",
    ("test_products", "description"): "产品说明，描述产品用途和业务场景。",
    ("test_products", "created_at"): "记录创建时间。",
    ("test_products", "updated_at"): "记录更新时间。",
    ("test_sales_orders", None): (
        "标准测试表：销售订单明细。保存订单日期、客户、区域、渠道、产品、数量、金额和订单状态；"
        "通过 product_code 与 test_products 关联，适合统计销售额、销量、订单数、毛利和产品表现。"
    ),
    ("test_sales_orders", "product_code"): "产品编码，关联 test_products.product_code，优先用它匹配产品主数据。",
}


def _mysql_engine(ds: DataSource):
    url = (
        f"mysql+pymysql://{ds.username}:{quote_plus(ds.password)}"
        f"@{ds.host}:{ds.port}/{ds.database}?charset=utf8mb4"
    )
    return create_engine(
        url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 5, "ssl_disabled": True, "charset": "utf8mb4"},
    )


def _column_names(engine, table_name: str) -> set[str]:
    inspector = inspect(engine)
    if table_name not in inspector.get_table_names():
        return set()
    return {column["name"] for column in inspector.get_columns(table_name)}


def _ensure_product_schema(engine) -> None:
    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS test_products (
                id INT PRIMARY KEY AUTO_INCREMENT COMMENT '产品主键ID',
                product_code VARCHAR(32) NOT NULL UNIQUE COMMENT '产品编码',
                product_name VARCHAR(100) NOT NULL COMMENT '产品名称',
                category VARCHAR(50) NOT NULL COMMENT '产品品类',
                brand VARCHAR(80) NOT NULL COMMENT '产品品牌',
                supplier_name VARCHAR(100) NOT NULL COMMENT '供应商名称',
                launch_date DATE NOT NULL COMMENT '上市日期',
                standard_price DECIMAL(12,2) NOT NULL COMMENT '标准售价',
                cost_price DECIMAL(12,2) NOT NULL COMMENT '成本价',
                stock_quantity INT NOT NULL COMMENT '当前库存数量',
                product_status VARCHAR(30) NOT NULL COMMENT '产品状态',
                target_customer VARCHAR(120) NOT NULL COMMENT '目标客户群体',
                description VARCHAR(500) NOT NULL COMMENT '产品说明',
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
                updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
                INDEX idx_test_products_category (category),
                INDEX idx_test_products_status (product_status)
            ) DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='标准测试表：产品主数据'
        """))
        conn.execute(text("""
            ALTER TABLE test_products
            CONVERT TO CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci
        """))

    sales_columns = _column_names(engine, "test_sales_orders")
    if "test_sales_orders" in inspect(engine).get_table_names() and "product_code" not in sales_columns:
        with engine.begin() as conn:
            conn.execute(text("""
                ALTER TABLE test_sales_orders
                ADD COLUMN product_code VARCHAR(32) NULL COMMENT '产品编码，关联 test_products.product_code'
                AFTER product_name
            """))
            conn.execute(text("CREATE INDEX idx_test_sales_orders_product_code ON test_sales_orders (product_code)"))


def _seed_products_and_sales(engine) -> dict[str, int]:
    _ensure_product_schema(engine)
    product_by_code = {row["product_code"]: row for row in PRODUCT_ROWS}

    with engine.begin() as conn:
        for row in PRODUCT_ROWS:
            conn.execute(text("""
                INSERT INTO test_products
                (product_code, product_name, category, brand, supplier_name, launch_date,
                 standard_price, cost_price, stock_quantity, product_status, target_customer, description)
                VALUES
                (:product_code, :product_name, :category, :brand, :supplier_name, :launch_date,
                 :standard_price, :cost_price, :stock_quantity, :product_status, :target_customer, :description)
                ON DUPLICATE KEY UPDATE
                    product_name = VALUES(product_name),
                    category = VALUES(category),
                    brand = VALUES(brand),
                    supplier_name = VALUES(supplier_name),
                    launch_date = VALUES(launch_date),
                    standard_price = VALUES(standard_price),
                    cost_price = VALUES(cost_price),
                    stock_quantity = VALUES(stock_quantity),
                    product_status = VALUES(product_status),
                    target_customer = VALUES(target_customer),
                    description = VALUES(description)
            """), row)

        for product_name, product_code in SALES_PRODUCT_NAME_MAP.items():
            conn.execute(text("""
                UPDATE test_sales_orders
                SET product_code = :product_code
                WHERE product_name = :product_name
            """), {"product_code": product_code, "product_name": product_name})

        for order_no, order_date, customer_name, region, sales_channel, product_code, quantity, order_status in EXTRA_SALES_ROWS:
            product = product_by_code[product_code]
            conn.execute(text("""
                INSERT INTO test_sales_orders
                (order_no, order_date, customer_name, region, sales_channel, product_name,
                 product_code, category, quantity, unit_price, total_amount, order_status)
                VALUES
                (:order_no, :order_date, :customer_name, :region, :sales_channel, :product_name,
                 :product_code, :category, :quantity, :unit_price, :total_amount, :order_status)
                ON DUPLICATE KEY UPDATE
                    order_date = VALUES(order_date),
                    customer_name = VALUES(customer_name),
                    region = VALUES(region),
                    sales_channel = VALUES(sales_channel),
                    product_name = VALUES(product_name),
                    product_code = VALUES(product_code),
                    category = VALUES(category),
                    quantity = VALUES(quantity),
                    unit_price = VALUES(unit_price),
                    total_amount = VALUES(total_amount),
                    order_status = VALUES(order_status)
            """), {
                "order_no": order_no,
                "order_date": order_date,
                "customer_name": customer_name,
                "region": region,
                "sales_channel": sales_channel,
                "product_name": product["product_name"],
                "product_code": product_code,
                "category": product["category"],
                "quantity": quantity,
                "unit_price": product["standard_price"],
                "total_amount": product["standard_price"] * quantity,
                "order_status": order_status,
            })

        conn.execute(text("""
            ALTER TABLE test_sales_orders
            COMMENT = '标准测试表：销售订单明细，含产品编码，可关联产品主数据'
        """))

        return {
            "test_products": conn.execute(text("SELECT COUNT(*) FROM test_products")).scalar_one(),
            "test_sales_orders": conn.execute(text("SELECT COUNT(*) FROM test_sales_orders")).scalar_one(),
            "linked_sales_orders": conn.execute(text("""
                SELECT COUNT(*) FROM test_sales_orders WHERE product_code IS NOT NULL
            """)).scalar_one(),
        }


def _metadata_user_ids(db, ds: DataSource) -> list[int]:
    admin_ids = [row.id for row in db.query(User).filter(User.role == "admin").all()]
    all_user_ids = [row.id for row in db.query(User).all()]
    return sorted({ds.user_id, *admin_ids, *all_user_ids})


def _upsert_metadata(db, user_ids: list[int]) -> None:
    for user_id in user_ids:
        for (table_name, column_name), comment in METADATA_COMMENTS.items():
            item = db.query(TableMetadata).filter(
                TableMetadata.user_id == user_id,
                TableMetadata.data_source_id == DATA_SOURCE_ID,
                TableMetadata.table_name == table_name,
                TableMetadata.column_name == column_name,
            ).first()
            if item:
                item.comment = comment
            else:
                db.add(TableMetadata(
                    user_id=user_id,
                    data_source_id=DATA_SOURCE_ID,
                    table_name=table_name,
                    column_name=column_name,
                    comment=comment,
                ))
    db.commit()


def main() -> None:
    db = SessionLocal()
    try:
        ds = db.query(DataSource).filter(DataSource.id == DATA_SOURCE_ID).first()
        if not ds:
            raise RuntimeError(f"数据源 id={DATA_SOURCE_ID} 不存在")
        if ds.db_type.lower() != "mysql":
            raise RuntimeError(f"数据源 id={DATA_SOURCE_ID} 不是 MySQL")

        engine = _mysql_engine(ds)
        counts = _seed_products_and_sales(engine)
        user_ids = _metadata_user_ids(db, ds)
        _upsert_metadata(db, user_ids)

        print("seed_test_product_data completed")
        for key, value in counts.items():
            print(f"{key}: {value}")
        print("metadata_user_ids:", ",".join(str(user_id) for user_id in user_ids))
    finally:
        db.close()


if __name__ == "__main__":
    main()
