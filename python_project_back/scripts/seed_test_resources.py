"""Seed stable test resources for RAG/Text2SQL manual testing.

This script is intentionally non-destructive for existing project data. It only
creates or repairs dedicated `test_*` business tables in the configured MySQL
test data source, then writes table/field comments for both the owner and admin.
"""
from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path
from urllib.parse import quote_plus

from sqlalchemy import create_engine, text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from db_models.db_models import DataSource, TableMetadata, User
from utils.db import SessionLocal


DATA_SOURCE_ID = 2


TABLE_COMMENTS: dict[tuple[str, str | None], str] = {
    ("test_sales_orders", None): "标准测试表：销售订单明细。用于测试按时间、地区、客户、商品、品类、渠道统计销售额、销量、订单数。不要和 ces_order_goods、jeecg_order_ticket 混淆。",
    ("test_sales_orders", "id"): "主键ID",
    ("test_sales_orders", "order_no"): "订单编号，唯一业务编号",
    ("test_sales_orders", "order_date"): "下单日期，可用于按月、季度、年份统计",
    ("test_sales_orders", "customer_name"): "客户名称",
    ("test_sales_orders", "region"): "销售区域，例如华东、华北、华南、西南",
    ("test_sales_orders", "sales_channel"): "销售渠道，例如线上商城、线下门店、企业直销、渠道代理",
    ("test_sales_orders", "product_name"): "商品或产品名称",
    ("test_sales_orders", "category"): "商品品类，例如硬件、软件服务、课程、办公设备",
    ("test_sales_orders", "quantity"): "销售数量",
    ("test_sales_orders", "unit_price"): "单价",
    ("test_sales_orders", "total_amount"): "订单销售金额，等于数量乘以单价",
    ("test_sales_orders", "order_status"): "订单状态，例如已完成、已退款、待发货",
    ("test_expense_reimbursements", None): "标准测试表：员工报销记录。用于测试按部门、报销类型、状态、项目统计报销金额和报销单数量。",
    ("test_expense_reimbursements", "id"): "主键ID",
    ("test_expense_reimbursements", "expense_no"): "报销单号，唯一业务编号",
    ("test_expense_reimbursements", "employee_name"): "员工姓名",
    ("test_expense_reimbursements", "department"): "员工所属部门",
    ("test_expense_reimbursements", "expense_type"): "报销类型，例如差旅、办公用品、培训、招待",
    ("test_expense_reimbursements", "amount"): "报销金额",
    ("test_expense_reimbursements", "status"): "报销状态，例如已通过、审批中、已驳回",
    ("test_expense_reimbursements", "submit_date"): "提交日期",
    ("test_expense_reimbursements", "approve_date"): "审批日期",
    ("test_expense_reimbursements", "project_name"): "所属项目名称",
    ("test_employee_attendance", None): "标准测试表：员工考勤记录。用于测试迟到、加班、请假、年假、部门出勤统计。",
    ("test_employee_attendance", "id"): "主键ID",
    ("test_employee_attendance", "employee_name"): "员工姓名",
    ("test_employee_attendance", "department"): "部门名称",
    ("test_employee_attendance", "work_date"): "考勤日期",
    ("test_employee_attendance", "check_in_time"): "上班打卡时间",
    ("test_employee_attendance", "check_out_time"): "下班打卡时间",
    ("test_employee_attendance", "leave_type"): "请假类型，例如无、年假、病假、调休",
    ("test_employee_attendance", "overtime_hours"): "加班小时数",
    ("test_employee_attendance", "is_late"): "是否迟到，1表示迟到，0表示未迟到",
}


SALES_ROWS = [
    ("SO202601001", "2026-01-08", "星河科技", "华东", "线上商城", "智能台灯", "硬件", 12, Decimal("199.00"), "已完成"),
    ("SO202601002", "2026-01-15", "远山教育", "华北", "企业直销", "AI学习机", "硬件", 8, Decimal("1299.00"), "已完成"),
    ("SO202602001", "2026-02-03", "清源咨询", "华南", "渠道代理", "数据挖掘课程", "课程", 20, Decimal("499.00"), "已完成"),
    ("SO202602002", "2026-02-18", "星河科技", "华东", "线下门店", "机械键盘", "办公设备", 15, Decimal("329.00"), "已退款"),
    ("SO202603001", "2026-03-05", "北辰制造", "华北", "企业直销", "云存储服务", "软件服务", 6, Decimal("2999.00"), "已完成"),
    ("SO202603002", "2026-03-21", "海川贸易", "西南", "线上商城", "人体工学椅", "办公设备", 10, Decimal("899.00"), "已完成"),
    ("SO202604001", "2026-04-09", "远山教育", "华北", "线上商城", "数据挖掘课程", "课程", 35, Decimal("499.00"), "已完成"),
    ("SO202604002", "2026-04-22", "南风设计", "华南", "线下门店", "智能台灯", "硬件", 18, Decimal("199.00"), "待发货"),
    ("SO202605001", "2026-05-06", "星河科技", "华东", "企业直销", "云存储服务", "软件服务", 9, Decimal("2999.00"), "已完成"),
    ("SO202605002", "2026-05-19", "北辰制造", "华北", "渠道代理", "机械键盘", "办公设备", 30, Decimal("329.00"), "已完成"),
    ("SO202512001", "2025-12-12", "海川贸易", "西南", "线上商城", "AI学习机", "硬件", 5, Decimal("1299.00"), "已完成"),
]


EXPENSE_ROWS = [
    ("EX202601001", "张晨", "研发部", "差旅", Decimal("2680.00"), "已通过", "2026-01-12", "2026-01-15", "智能问答平台"),
    ("EX202601002", "李想", "销售部", "招待", Decimal("1360.00"), "审批中", "2026-01-20", None, "华东客户拓展"),
    ("EX202602001", "王宁", "产品部", "培训", Decimal("980.00"), "已通过", "2026-02-11", "2026-02-13", "AI产品培训"),
    ("EX202602002", "赵敏", "研发部", "办公用品", Decimal("560.00"), "已通过", "2026-02-18", "2026-02-20", "智能问答平台"),
    ("EX202603001", "陈默", "销售部", "差旅", Decimal("3420.00"), "已驳回", "2026-03-05", "2026-03-07", "华北渠道走访"),
    ("EX202603002", "周岚", "人事部", "培训", Decimal("1200.00"), "已通过", "2026-03-18", "2026-03-20", "新员工训练营"),
    ("EX202604001", "张晨", "研发部", "培训", Decimal("1500.00"), "审批中", "2026-04-08", None, "RAG评测优化"),
    ("EX202605001", "李想", "销售部", "差旅", Decimal("2860.00"), "已通过", "2026-05-10", "2026-05-12", "华南客户拜访"),
]


ATTENDANCE_ROWS = [
    ("张晨", "研发部", "2026-05-06", "09:03:00", "19:20:00", "无", Decimal("1.5"), 0),
    ("赵敏", "研发部", "2026-05-06", "09:18:00", "18:10:00", "无", Decimal("0.0"), 1),
    ("王宁", "产品部", "2026-05-06", "08:55:00", "18:30:00", "无", Decimal("0.5"), 0),
    ("李想", "销售部", "2026-05-06", None, None, "年假", Decimal("0.0"), 0),
    ("陈默", "销售部", "2026-05-06", "09:25:00", "20:00:00", "无", Decimal("2.0"), 1),
    ("周岚", "人事部", "2026-05-06", None, None, "调休", Decimal("0.0"), 0),
    ("张晨", "研发部", "2026-05-07", "08:58:00", "21:10:00", "无", Decimal("3.0"), 0),
    ("赵敏", "研发部", "2026-05-07", None, None, "病假", Decimal("0.0"), 0),
    ("王宁", "产品部", "2026-05-07", "09:10:00", "18:20:00", "无", Decimal("0.0"), 1),
    ("李想", "销售部", "2026-05-07", "08:50:00", "18:05:00", "无", Decimal("0.0"), 0),
    ("陈默", "销售部", "2026-05-07", None, None, "年假", Decimal("0.0"), 0),
    ("周岚", "人事部", "2026-05-07", "09:01:00", "18:00:00", "无", Decimal("0.0"), 0),
]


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


def _create_tables(conn) -> None:
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS test_sales_orders (
            id INT PRIMARY KEY AUTO_INCREMENT,
            order_no VARCHAR(32) NOT NULL UNIQUE COMMENT '订单编号',
            order_date DATE NOT NULL COMMENT '下单日期',
            customer_name VARCHAR(100) NOT NULL COMMENT '客户名称',
            region VARCHAR(50) NOT NULL COMMENT '销售区域',
            sales_channel VARCHAR(50) NOT NULL COMMENT '销售渠道',
            product_name VARCHAR(100) NOT NULL COMMENT '商品名称',
            category VARCHAR(50) NOT NULL COMMENT '商品品类',
            quantity INT NOT NULL COMMENT '销售数量',
            unit_price DECIMAL(12,2) NOT NULL COMMENT '商品单价',
            total_amount DECIMAL(12,2) NOT NULL COMMENT '销售金额',
            order_status VARCHAR(30) NOT NULL COMMENT '订单状态'
        ) DEFAULT CHARSET=utf8mb4 COMMENT='标准测试表：销售订单明细'
    """))
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS test_expense_reimbursements (
            id INT PRIMARY KEY AUTO_INCREMENT,
            expense_no VARCHAR(32) NOT NULL UNIQUE COMMENT '报销单号',
            employee_name VARCHAR(50) NOT NULL COMMENT '员工姓名',
            department VARCHAR(50) NOT NULL COMMENT '部门',
            expense_type VARCHAR(50) NOT NULL COMMENT '报销类型',
            amount DECIMAL(12,2) NOT NULL COMMENT '报销金额',
            status VARCHAR(30) NOT NULL COMMENT '审批状态',
            submit_date DATE NOT NULL COMMENT '提交日期',
            approve_date DATE NULL COMMENT '审批日期',
            project_name VARCHAR(100) NOT NULL COMMENT '项目名称'
        ) DEFAULT CHARSET=utf8mb4 COMMENT='标准测试表：员工报销记录'
    """))
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS test_employee_attendance (
            id INT PRIMARY KEY AUTO_INCREMENT,
            employee_name VARCHAR(50) NOT NULL COMMENT '员工姓名',
            department VARCHAR(50) NOT NULL COMMENT '部门',
            work_date DATE NOT NULL COMMENT '考勤日期',
            check_in_time TIME NULL COMMENT '上班打卡时间',
            check_out_time TIME NULL COMMENT '下班打卡时间',
            leave_type VARCHAR(30) NOT NULL DEFAULT '无' COMMENT '请假类型',
            overtime_hours DECIMAL(5,1) NOT NULL DEFAULT 0 COMMENT '加班小时数',
            is_late TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否迟到',
            UNIQUE KEY uq_attendance_person_date (employee_name, work_date)
        ) DEFAULT CHARSET=utf8mb4 COMMENT='标准测试表：员工考勤记录'
    """))
    for table_name in ("test_sales_orders", "test_expense_reimbursements", "test_employee_attendance"):
        conn.execute(text(f"ALTER TABLE {table_name} CONVERT TO CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"))


def _seed_mysql_tables(engine) -> dict[str, int]:
    with engine.begin() as conn:
        _create_tables(conn)
        for row in SALES_ROWS:
            conn.execute(text("""
                INSERT INTO test_sales_orders
                (order_no, order_date, customer_name, region, sales_channel, product_name, category, quantity, unit_price, total_amount, order_status)
                VALUES (:order_no, :order_date, :customer_name, :region, :sales_channel, :product_name, :category, :quantity, :unit_price, :total_amount, :order_status)
                ON DUPLICATE KEY UPDATE
                    order_date = VALUES(order_date),
                    customer_name = VALUES(customer_name),
                    region = VALUES(region),
                    sales_channel = VALUES(sales_channel),
                    product_name = VALUES(product_name),
                    category = VALUES(category),
                    quantity = VALUES(quantity),
                    unit_price = VALUES(unit_price),
                    total_amount = VALUES(total_amount),
                    order_status = VALUES(order_status)
            """), {
                "order_no": row[0],
                "order_date": row[1],
                "customer_name": row[2],
                "region": row[3],
                "sales_channel": row[4],
                "product_name": row[5],
                "category": row[6],
                "quantity": row[7],
                "unit_price": row[8],
                "total_amount": row[7] * row[8],
                "order_status": row[9],
            })
        for row in EXPENSE_ROWS:
            conn.execute(text("""
                INSERT INTO test_expense_reimbursements
                (expense_no, employee_name, department, expense_type, amount, status, submit_date, approve_date, project_name)
                VALUES (:expense_no, :employee_name, :department, :expense_type, :amount, :status, :submit_date, :approve_date, :project_name)
                ON DUPLICATE KEY UPDATE
                    employee_name = VALUES(employee_name),
                    department = VALUES(department),
                    expense_type = VALUES(expense_type),
                    amount = VALUES(amount),
                    status = VALUES(status),
                    submit_date = VALUES(submit_date),
                    approve_date = VALUES(approve_date),
                    project_name = VALUES(project_name)
            """), {
                "expense_no": row[0],
                "employee_name": row[1],
                "department": row[2],
                "expense_type": row[3],
                "amount": row[4],
                "status": row[5],
                "submit_date": row[6],
                "approve_date": row[7],
                "project_name": row[8],
            })
        for row in ATTENDANCE_ROWS:
            conn.execute(text("""
                INSERT INTO test_employee_attendance
                (employee_name, department, work_date, check_in_time, check_out_time, leave_type, overtime_hours, is_late)
                VALUES (:employee_name, :department, :work_date, :check_in_time, :check_out_time, :leave_type, :overtime_hours, :is_late)
                ON DUPLICATE KEY UPDATE
                    department = VALUES(department),
                    check_in_time = VALUES(check_in_time),
                    check_out_time = VALUES(check_out_time),
                    leave_type = VALUES(leave_type),
                    overtime_hours = VALUES(overtime_hours),
                    is_late = VALUES(is_late)
            """), {
                "employee_name": row[0],
                "department": row[1],
                "work_date": row[2],
                "check_in_time": row[3],
                "check_out_time": row[4],
                "leave_type": row[5],
                "overtime_hours": row[6],
                "is_late": row[7],
            })
        return {
            "test_sales_orders": conn.execute(text("SELECT COUNT(*) FROM test_sales_orders")).scalar_one(),
            "test_expense_reimbursements": conn.execute(text("SELECT COUNT(*) FROM test_expense_reimbursements")).scalar_one(),
            "test_employee_attendance": conn.execute(text("SELECT COUNT(*) FROM test_employee_attendance")).scalar_one(),
        }


def _upsert_metadata(db, user_ids: list[int]) -> None:
    for user_id in user_ids:
        for (table_name, column_name), comment in TABLE_COMMENTS.items():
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
        counts = _seed_mysql_tables(engine)

        users = db.query(User).filter(User.username.in_(["admin", "哈哈哈哈哈哈"])).all()
        user_ids = sorted({1, *(user.id for user in users)})
        _upsert_metadata(db, user_ids)

        print("seeded_tables")
        for table_name, count in counts.items():
            print(f"{table_name}: {count}")
        print("metadata_user_ids:", ",".join(str(user_id) for user_id in user_ids))
    finally:
        db.close()


if __name__ == "__main__":
    main()
