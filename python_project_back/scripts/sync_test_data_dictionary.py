"""Synchronize the `test` data source dictionary for Text2SQL.

The app's Text2SQL table selection relies on `table_metadata`, so this script
keeps every table and column in the MySQL test database documented there. It
also repairs the dedicated `test_*` sample tables created for manual testing.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import quote_plus

from sqlalchemy import create_engine, inspect, text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from db_models.db_models import DataSource, TableMetadata, User
from utils.db import SessionLocal


DATA_SOURCE_ID = 2


TABLE_COMMENTS = {
    "agent_knowledge": "智能体知识源管理表，保存智能体可召回的文档、问答和 FAQ 知识内容。",
    "ces_order_goods": "订单商品明细表，保存订单下每个商品的名称、价格、数量和单品总价；适合测试商品明细查询。",
    "d_car": "车辆信息表，保存车辆基础资料、定位、状态、保险、里程、报警等车辆管理数据。",
    "demo": "人员演示样例表，保存姓名、工资、奖金、打卡时间、年龄、邮箱等测试字段。",
    "house_info": "房屋/土地资产台账表，保存房屋资产、使用单位、面积、价值、权证、位置和出租状态等信息。",
    "jeecg_order_ticket": "机票订单明细表，保存航班号、航班时间和关联订单编号。",
    "maintenance_record": "房产维修工单表，保存维修状态、工单状态、审批状态、负责人和完成时间等信息。",
    "rent_info": "租赁信息表，保存房屋租赁合同、租赁金额、承租单位、租赁期限和到期时间等数据。",
    "result_message": "考试题库题目表，保存题目、角色、难度、年级、题型、选项、答案、解析和考试类别。",
    "sys_depart": "组织机构表，保存公司、部门、子部门等组织架构信息。",
    "test_employee_attendance": "标准测试表：员工考勤记录。用于测试迟到、加班、请假、年假、部门出勤统计。",
    "test_expense_reimbursements": "标准测试表：员工报销记录。用于测试按部门、报销类型、状态、项目统计报销金额和报销单数量。",
    "test_sales_orders": "标准测试表：销售订单明细。用于测试按时间、地区、客户、商品、品类、渠道统计销售额、销量、订单数。",
}


COLUMN_COMMENTS = {
    "agent_knowledge": {
        "id": "知识记录主键ID",
        "agent_id": "关联的智能体ID",
        "title": "知识标题，用于页面展示和检索识别",
        "type": "知识类型：DOCUMENT 文档、QA 问答、FAQ 常见问题",
        "question": "问题内容，仅 QA 或 FAQ 类型使用",
        "content": "知识正文或答案内容",
        "is_recall": "是否参与召回，1 表示召回，0 表示不召回",
        "embedding_status": "向量化状态：PENDING、PROCESSING、COMPLETED、FAILED",
        "error_msg": "处理失败时的错误信息",
        "source_filename": "上传时的原始文件名",
        "file_path": "文件在服务器上的存储路径",
        "file_size": "文件大小，单位字节",
        "file_type": "文件类型，例如 pdf、md、markdown、doc",
        "splitter_type": "文档分块策略，例如 token、recursive、sentence、semantic",
        "created_time": "创建时间",
        "updated_time": "更新时间",
        "is_deleted": "逻辑删除标识，0 未删除，1 已删除",
        "is_resource_cleaned": "物理资源清理状态，0 未清理，1 已清理",
    },
    "ces_order_goods": {
        "id": "商品明细ID",
        "create_by": "创建人",
        "create_time": "创建时间",
        "update_by": "更新人",
        "update_time": "更新时间",
        "sys_org_code": "所属组织或部门编码",
        "good_name": "商品名称",
        "price": "商品单价",
        "num": "商品数量",
        "zong_price": "单品总价",
        "order_main_id": "所属订单主表ID",
    },
    "d_car": {
        "ID": "车辆ID",
        "CAR_NUMBER": "车牌号",
        "DEPT_ID": "所属部门ID",
        "CAR_BRAND": "车辆品牌",
        "GASOLINE_CAR_NUM": "燃油车辆编号",
        "TYPE": "车辆型号",
        "DISPLACEMENT": "排量",
        "GASOLINE_TYPE": "燃油类型",
        "KEEP_DATE": "保养日期",
        "MACHINENUMBER": "机械编号",
        "KEEP_CYCLE_MONTH": "保养周期（月）",
        "KEEP_CYCLE_MILEAGE": "保养周期（里程）",
        "BUY_TIME": "购买时间",
        "INSURANRE_START_TIME": "保险开始时间",
        "CAR_TYPE": "车辆类型",
        "UPDATE_TIME": "更新时间",
        "STATUS": "车辆状态，0 停用或报废，1 正常",
        "LONGITUDE": "当前经度",
        "LATITUDE": "当前纬度",
        "LOCTION_TIME": "定位时间",
        "LOCTION_ADDRESS": "定位地址",
        "FIXED_ADDRESS": "固定停放地址",
        "PROPERTY_UNIT": "产权单位",
        "REGISTRANT": "登记人",
        "CREATE_TIME": "创建时间",
        "BUY_PRICE": "购买价格",
        "CAR_IMAGE": "车辆图片ID",
        "APPLE_ID": "苹果设备ID",
        "DEVICEID": "定位设备ID",
        "ACC": "ACC 状态",
        "START_TIME": "开始时间",
        "END_TIME": "结束时间",
        "SPEED": "车辆速度",
        "IS_SPECIAL_VEHICLE": "是否特种车辆，0 否，1 是",
        "CAR_STOP_TIME": "停车时间",
        "SEAT_NUMBER": "座位数",
        "LONGITUDE2": "备用经度",
        "LATITUDE2": "备用纬度",
        "STOP_LONGITUDE": "停车经度",
        "STOP_LATITUDE": "停车纬度",
        "EXCEPTION": "异常状态或异常类型",
        "EXCEPTION_SEND": "异常消息发送状态",
        "PORT": "设备通信端口",
        "REMARK": "备注",
        "SERVICE_SEND": "服务消息发送状态",
        "SPEEDALARM": "超速报警状态",
        "VOLTAGEALARM": "电压报警状态",
        "POWERALARM": "电量报警状态",
        "POSITIONING": "定位状态",
        "SIGNAL_": "信号强度",
        "SATELLITES": "卫星数量",
        "MILEAGE": "里程数",
        "MOVE": "移动状态",
        "WEEKCTRL_ST": "周控状态",
        "IS_WEEKCTRL_ST": "是否启用周控",
        "EXCEPTION_TIME": "异常发生时间",
        "STYPE": "业务类型",
        "S_TIME": "业务时间参数",
        "S_INFO": "业务信息参数",
    },
    "demo": {
        "id": "主键ID",
        "name": "姓名",
        "key_word": "关键词",
        "punch_time": "打卡时间",
        "salary_money": "工资金额",
        "bonus_money": "奖金金额",
        "sex": "性别编码，1 男，2 女",
        "age": "年龄",
        "birthday": "生日",
        "email": "邮箱",
        "content": "个人简介",
        "create_by": "创建人",
        "create_time": "创建时间",
        "update_by": "修改人",
        "update_time": "修改时间",
        "sys_org_code": "所属部门编码",
        "tenant_id": "租户ID",
    },
    "jeecg_order_ticket": {
        "id": "机票明细主键ID",
        "ticket_code": "航班号",
        "tickect_date": "航班时间",
        "order_id": "关联订单ID",
        "create_by": "创建人",
        "create_time": "创建时间",
        "update_by": "修改人",
        "update_time": "修改时间",
    },
    "maintenance_record": {
        "ID": "维修工单主键ID",
        "WORK_ORDER": "维修工单号",
        "HOUSE_ID": "关联房屋资产ID",
        "MAINTENANCE_STATUS": "维修状态，0 未开始，1 维修中，2 已完成，3 停工",
        "ORDER_STATUS": "工单状态，0 未派单，1 已派单，2 已完成",
        "DEPT_ID": "负责单位或部门ID",
        "HEAD_ID": "负责人或维修人ID",
        "CREATE_TIME": "创建时间",
        "CREATE_BY": "创建人",
        "FINISH_TIME": "工单完成时间",
        "APPROVAL_STATUS": "审批状态，0 未提交，1 提交审批，2 通过，3 拒绝",
        "WORK_TYPE": "工单类型，0 计划，1 检查，2 报修",
        "REMARK": "备注",
        "MAINTENANCE_ITEMS": "维修项目，通常关联数据字典",
        "PLANNED_FINISH_TIME": "计划完成时间",
        "BUSINESS_WORK_ORDER": "关联巡检或小程序业务工单号",
        "MODULE_TYPE": "模块类型，1 房产维修，2 房产装修",
        "WORK_NAME": "工单名称",
    },
    "rent_info": {
        "RENT_ID": "租赁记录ID",
        "SIGN_LOCATION": "签约地点",
        "SIGN_TIME": "签约时间",
        "RENT_LIMIT": "租赁期限",
        "RENT_AMOUNT": "租金金额",
        "AMOUNT_NAME": "金额凭证名称",
        "AMOUNT_PATH": "金额凭证路径",
        "AMOUNT_TYPE": "金额类型",
        "LESSEE_ID": "承租人ID",
        "HOUSE_ID": "关联房屋ID",
        "CONTRACT_NAME": "合同名称",
        "CONTRACT_PATH": "合同文件路径",
        "CONTRACT_TYPE": "合同类型",
        "RENT_UNIT": "租赁单位",
        "RENT_FREE": "免租期",
        "EXPIRE_TIME": "租赁到期时间",
        "START_TIME": "租赁开始时间",
        "END_TIME": "租赁结束时间",
        "BUSINESS_FORMAT": "经营业态",
        "CREATE_ID": "创建人ID",
        "CREATE_USER": "创建人姓名",
        "CREATE_TIME": "创建时间",
        "RENT_TYPE": "租赁类型",
        "SIGN_TYPE": "签约类型",
        "CONTRACT": "合同相关标识",
    },
    "result_message": {
        "id": "题目ID",
        "create_by": "创建人",
        "create_time": "创建时间",
        "update_by": "更新人",
        "update_time": "更新时间",
        "sys_org_code": "所属组织编码",
        "sys_depart_code": "所属部门编码",
        "year": "题目年份",
        "topic": "题目内容",
        "role": "适用角色或岗位",
        "difficulty": "题目难度",
        "grade": "题目分值或等级",
        "type": "题型，例如单选、多选、判断",
        "option_num": "选项数量",
        "option_content": "选项内容，通常为 JSON 数组",
        "answer": "标准答案，通常为 JSON 数组",
        "gist": "答案依据",
        "analysis": "答案解析",
        "exam_kind": "考试类别",
    },
    "sys_depart": {
        "id": "组织机构ID",
        "parent_id": "父级组织机构ID",
        "depart_name": "机构或部门名称",
        "depart_name_en": "英文名称",
        "depart_name_abbr": "简称",
        "depart_order": "排序号",
        "description": "机构描述",
        "org_category": "机构类别，1 公司，2 组织机构或岗位",
        "org_type": "机构类型，1 一级部门，2 子部门",
        "org_code": "机构编码",
        "mobile": "联系电话",
        "fax": "传真",
        "address": "地址",
        "memo": "备注",
        "status": "启用状态，1 启用，0 停用",
        "del_flag": "删除状态，0 正常，1 已删除",
        "qywx_identifier": "企业微信机构ID",
        "create_by": "创建人",
        "create_time": "创建时间",
        "update_by": "更新人",
        "update_time": "更新时间",
    },
    "test_sales_orders": {
        "id": "销售订单明细主键ID",
        "order_no": "订单编号，唯一业务编号",
        "order_date": "下单日期，可用于按月、季度、年份统计",
        "customer_name": "客户名称",
        "region": "销售区域，例如华东、华北、华南、西南",
        "sales_channel": "销售渠道，例如线上商城、线下门店、企业直销、渠道代理",
        "product_name": "商品或产品名称",
        "category": "商品品类，例如硬件、软件服务、课程、办公设备",
        "quantity": "销售数量",
        "unit_price": "商品单价",
        "total_amount": "订单销售金额，等于数量乘以单价",
        "order_status": "订单状态，例如已完成、已退款、待发货",
    },
    "test_expense_reimbursements": {
        "id": "报销记录主键ID",
        "expense_no": "报销单号，唯一业务编号",
        "employee_name": "员工姓名",
        "department": "员工所属部门",
        "expense_type": "报销类型，例如差旅、办公用品、培训、招待",
        "amount": "报销金额",
        "status": "报销状态，例如已通过、审批中、已驳回",
        "submit_date": "提交日期",
        "approve_date": "审批日期",
        "project_name": "所属项目名称",
    },
    "test_employee_attendance": {
        "id": "考勤记录主键ID",
        "employee_name": "员工姓名",
        "department": "部门名称",
        "work_date": "考勤日期",
        "check_in_time": "上班打卡时间",
        "check_out_time": "下班打卡时间",
        "leave_type": "请假类型，例如无、年假、病假、调休",
        "overtime_hours": "加班小时数",
        "is_late": "是否迟到，1 表示迟到，0 表示未迟到",
    },
}


HOUSE_PREFIX_COMMENTS = {
    "HOUSE_ID": "房屋资产主键ID",
    "HOUSE_BUILD_DATE": "建账日期",
    "HOUSE_NUMBER": "资产编号",
    "HOUSE_NAME": "资产名称",
    "HOUSE_UNIT_ID": "所属单位ID",
    "HOUSE_UNIT": "所属单位名称",
    "HOUSE_TYPE": "资产类别",
    "HOUSE_STATUS": "资产状态",
    "HOUSE_HEADER": "负责人",
    "HOUSE_USING_UNIT_ID": "使用单位ID",
    "HOUSE_USING_UNIT": "使用单位名称",
    "HOUSE_USING_DEPT": "使用部门",
    "HOUSE_USING_PERSON": "使用人",
    "HOUSE_FIXED_NUMBER": "固定资产编号",
    "HOUSE_FIXED_NAME": "固定资产名称",
    "HOUSE_COUNT": "资产数量",
    "HOUSE_ORIGINAL_VALUE": "资产原值",
    "HOUSE_RESIDUAL_VALUE": "资产残值",
    "HOUSE_OLD_VALUE": "累计折旧",
    "HOUSE_NET_WORTH": "资产净值",
    "HOUSE_NET_AMOUNT": "资产净额",
    "HOUSE_MONTH_ENABLE": "可使用月份",
    "HOUSE_MONTH_USED": "已使用月份",
    "HOUSE_NET_SALVAGE": "净残值率",
    "HOUSE_PROJECT": "所属项目",
    "HOUSE_NATURE": "使用性质",
    "HOUSE_START_DATE": "开始使用日期",
    "HOUSE_WHOLE": "是否完好",
    "HOUSE_LEVEL": "资产级别",
    "HOUSE_SECRET": "是否涉密",
    "HOUSE_METER_UNIT": "计量单位",
    "HOUSE_PRINT_COUNT": "打印次数",
    "HOUSE_PRINT_PARENT": "父资产编号",
    "HOUSE_REMARK": "备注",
    "HOUSE_INNER_NUMBER": "公司内部编码",
    "HOUSE_SAVE_POSITION": "存放位置",
    "HOUSE_FIXED": "是否固定资产",
    "HOUSE_FINANCE_NUMBER": "财务资产编号",
    "HOUSE_CONTACT_UNIT": "往来单位名称",
    "HOUSE_OLD_WAY_FUNC": "折旧方法",
    "HOUSE_OLD_WAY_NUMBER": "折旧方法编号",
    "HOUSE_OLD_WAY_NAME": "折旧方法名称",
    "HOUSE_HOUSE_AREA": "房产面积",
    "HOUSE_LAND_AREA": "土地面积",
    "HOUSE_DISTRICT": "行政区域",
    "HOUSE_STREET": "所属街道",
    "HOUSE_HOUSE_NATURE0": "房屋性质",
    "HOUSE_BUILD_YEAR": "建筑年份",
    "HOUSE_HOUSE_CARD": "房产证号",
    "HOUSE_LAND_CARD": "土地证号",
    "HOUSE_OWNER_NATURE": "产权性质",
    "HOUSE_OWNER_FROM": "产权所属",
    "HOUSE_ACCOUNT": "是否在账",
    "HOUSE_FACE": "是否门脸",
    "HOUSE_CURRENT_NUMBER": "当前状态编号",
    "HOUSE_CURRENT_NAME": "当前状态名称",
    "HOUSE_LAND_USE_NAME": "土地使用权类型名称",
    "HOUSE_NATURE_NUMBER": "房屋性质编号",
    "HOUSE_NATURE_NAME": "房屋性质名称",
    "HOUSE_TYPE_NUMBER": "房屋类型编号",
    "HOUSE_TYPE_NAME": "房屋类型名称",
    "HOUSE_OWNER_NUMBER": "产权归属编号",
    "HOUSE_OWNER_NAME": "产权归属名称",
    "HOUSE_USING_DEPT1": "使用部门扩展字段",
    "HOUSE_FROM_DEPT1": "所属部门扩展字段",
    "HOUSE_LEDGER": "台账名称",
    "HOUSE_ADDRESS": "详细地址",
    "PARENT_ID": "上级资产ID",
    "HOUSE_GROUND_AREA": "土地面积（手填）",
    "HOUSE_HOME_AREA": "房产面积（手填）",
    "HOUSE_DISTRICT_CODE": "行政区编码",
    "HOUSE_LAND_NATURE": "土地性质",
    "HOUSE_CARD_USER": "产证权利人",
    "HOUSE_WARRANT_CARD": "权证号",
    "HOUSE_LAND_MANAGER": "土地房产管理人",
    "HOUSE_LAND_SOURCE": "土地房产来源",
    "HOUSE_LAND_TYPE": "土地房产类别",
    "HOUSE_FILE_PATH_VIDEO": "影像附件路径",
    "HOUSE_FILE_PATH_WARRANT": "权证附件路径",
    "HOUSE_FILE_PATH_HISTORY": "历史资料附件路径",
    "HOUSE_FILE_PATH_OTHER": "其他附件路径",
    "HOUSE_LAND_STATUS": "土地房产状态，1 满租，2 部分出租，3 闲置",
    "HOUSE_USE_STATUS": "用途，1 自用，2 租赁",
    "HOUSE_RENT_BUILDING": "可出租房产面积",
    "HOUSE_RENT_BUILDING_VALUE": "整体租赁价值",
    "HOUSE_RENT_LAND": "可出租土地面积",
    "HOUSE_RENT_LAND_VALUE": "整体租赁价值",
    "HOUSE_REAL_BUILDING": "实际房产面积",
    "HOUSE_REAL_LAND": "实际土地面积",
    "HOUSE_LAND_MARK": "资产标识，1 土地房产，2 构筑物",
    "HOUSE_WARRANT_TYPE": "权证类别",
    "HOUSE_LAND_NUMBER": "土地权证号",
    "HOUSE_BUILDING_NUMBER": "房产权证号",
    "HOUSE_CARD_ID": "BIP 数据ID",
    "LONGITUDE": "房屋位置经度",
    "LATITUDE": "房屋位置纬度",
}
COLUMN_COMMENTS["house_info"] = HOUSE_PREFIX_COMMENTS


def _is_bad_comment(value: str | None) -> bool:
    if not value:
        return True
    stripped = value.strip()
    if not stripped:
        return True
    question_count = stripped.count("?")
    return question_count > 0 and question_count >= max(2, len(stripped) // 3)


def _fallback_comment(table_name: str, column_name: str, native_comment: str | None) -> str:
    override = COLUMN_COMMENTS.get(table_name, {}).get(column_name)
    if override:
        return override
    if not _is_bad_comment(native_comment):
        return native_comment.strip()
    readable = column_name.replace("_", " ").strip()
    return f"{TABLE_COMMENTS.get(table_name, table_name)}字段：{readable}"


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


def _repair_test_tables(conn) -> None:
    # Remove two early corrupted rows that were inserted before UTF-8 was forced.
    conn.execute(text("""
        DELETE FROM test_employee_attendance
        WHERE employee_name LIKE '%?%' OR department LIKE '%?%' OR leave_type LIKE '%?%'
    """))
    conn.execute(text("""
        ALTER TABLE test_sales_orders COMMENT = '标准测试表：销售订单明细'
    """))
    conn.execute(text("""
        ALTER TABLE test_expense_reimbursements COMMENT = '标准测试表：员工报销记录'
    """))
    conn.execute(text("""
        ALTER TABLE test_employee_attendance COMMENT = '标准测试表：员工考勤记录'
    """))


def _set_table_comments(conn) -> None:
    for table_name, comment in TABLE_COMMENTS.items():
        escaped = comment.replace("'", "''")
        conn.execute(text(f"ALTER TABLE `{table_name}` COMMENT = '{escaped}'"))


def _upsert_metadata(db, user_id: int, table_name: str, column_name: str | None, comment: str) -> bool:
    item = db.query(TableMetadata).filter(
        TableMetadata.user_id == user_id,
        TableMetadata.data_source_id == DATA_SOURCE_ID,
        TableMetadata.table_name == table_name,
        TableMetadata.column_name == column_name,
    ).first()
    if item:
        changed = item.comment != comment
        item.comment = comment
        return changed
    db.add(TableMetadata(
        user_id=user_id,
        data_source_id=DATA_SOURCE_ID,
        table_name=table_name,
        column_name=column_name,
        comment=comment,
    ))
    return True


def _metadata_user_ids(db, ds: DataSource) -> list[int]:
    admin_ids = [row.id for row in db.query(User).filter(User.role == "admin").all()]
    return sorted({ds.user_id, *admin_ids})


def sync_dictionary() -> tuple[int, int, int]:
    db = SessionLocal()
    try:
        ds = db.query(DataSource).filter(DataSource.id == DATA_SOURCE_ID).first()
        if not ds:
            raise RuntimeError(f"数据源 id={DATA_SOURCE_ID} 不存在")
        engine = _mysql_engine(ds)
        changed_records = 0
        table_count = 0
        column_count = 0

        with engine.begin() as conn:
            _repair_test_tables(conn)
            _set_table_comments(conn)

        inspector = inspect(engine)
        with engine.connect() as conn:
            mysql_table_comments = {
                row.table_name: row.table_comment
                for row in conn.execute(text("""
                    SELECT table_name, table_comment
                    FROM information_schema.tables
                    WHERE table_schema = DATABASE()
                """)).fetchall()
            }

        user_ids = _metadata_user_ids(db, ds)
        for table_name in inspector.get_table_names():
            table_count += 1
            table_comment = TABLE_COMMENTS.get(table_name)
            if not table_comment:
                native = mysql_table_comments.get(table_name)
                table_comment = native if not _is_bad_comment(native) else f"{table_name} 业务数据表"
            for user_id in user_ids:
                if _upsert_metadata(db, user_id, table_name, None, table_comment):
                    changed_records += 1
            for col in inspector.get_columns(table_name):
                column_count += 1
                column_comment = _fallback_comment(table_name, col["name"], col.get("comment"))
                for user_id in user_ids:
                    if _upsert_metadata(db, user_id, table_name, col["name"], column_comment):
                        changed_records += 1

        db.commit()
        return table_count, column_count, changed_records
    finally:
        db.close()


def main() -> None:
    table_count, column_count, changed_records = sync_dictionary()
    print(f"tables={table_count}")
    print(f"columns={column_count}")
    print(f"metadata_changed={changed_records}")


if __name__ == "__main__":
    main()
