from datetime import date, timedelta
from reimbursement import (
    ReimbursementCleaner,
    ReimbursementRules,
    process_file,
    process_data,
)


def example_1_simple_file_processing():
    print("=" * 60)
    print("示例1: 简单的文件处理（CSV或Excel）")
    print("=" * 60)

    sample_data = [
        {
            "员工姓名": "张三",
            "部门": "技术部",
            "日期": "2026-06-01",
            "类别": "打车",
            "金额": "¥150.00",
            "发票号": "FP20260001",
            "附件数": 2,
            "说明": "客户拜访交通费",
        },
        {
            "员工姓名": "李四",
            "部门": "销售部",
            "日期": "2026-06-02",
            "类别": "餐饮费",
            "金额": 650,
            "发票号": "FP20260002",
            "附件数": 1,
            "说明": "客户招待餐费",
        },
    ]

    cleaner = ReimbursementCleaner()
    result = cleaner.process_data(sample_data)

    cleaner.print_summary()
    print()

    print("清洗后的数据（前2条）:")
    for rec in result.valid_records[:2]:
        print(f"  {rec.employee_name} | {rec.expense_category} | ¥{rec.amount} | {rec.invoice_number}")
    print()


def example_2_custom_rules():
    print("=" * 60)
    print("示例2: 自定义规则配置")
    print("=" * 60)

    rules = ReimbursementRules()

    rules.set_date_range(
        start_date=date(2026, 6, 1),
        end_date=date(2026, 6, 30),
    )

    rules.add_category_limit("交通费", 800.0)
    rules.add_department_budget("研发部", 60000.0)

    rules.add_required_field("department")

    rules.special_approval_threshold = 3000.0

    sample_data = [
        {
            "员工姓名": "王五",
            "部门": "技术部",
            "日期": "2026-06-15",
            "类别": "差旅费",
            "金额": 5500,
            "发票号": "FP20260003",
            "附件数": 5,
            "说明": "出差北京5天",
        },
        {
            "员工姓名": "赵六",
            "部门": "研发部",
            "日期": "2026-07-01",
            "类别": "办公费",
            "金额": 200,
            "发票号": "FP20260004",
            "附件数": 1,
            "说明": "购买办公用品",
        },
    ]

    result = process_data(sample_data, rules=rules)

    print(f"总记录: {len(sample_data)}")
    print(f"有效记录: {len(result.valid_records)}")
    print(f"错误数: {len(result.errors)}")
    print(f"警告数: {len(result.warnings)}")
    print()

    for err in result.errors:
        print(f"❌ 第{err.record_index + 1}行: {err.message}")
        print(f"   建议: {err.suggestion}")
    for warn in result.warnings:
        print(f"⚠️  第{warn.record_index + 1}行: {warn.message}")
    print()


def example_3_special_validation():
    print("=" * 60)
    print("示例3: 自定义校验逻辑")
    print("=" * 60)

    def check_tech_travel_limit(record):
        if record.get("department") == "技术部" and record.get("expense_category") == "差旅费":
            if record.get("amount", 0) > 3000:
                return "技术部单次差旅费不得超过3000元"
        return None

    rules = ReimbursementRules()
    rules.special_validation = check_tech_travel_limit

    sample_data = [
        {
            "员工姓名": "孙七",
            "部门": "技术部",
            "日期": "2026-06-10",
            "类别": "差旅费",
            "金额": 3500,
            "发票号": "FP20260005",
            "附件数": 3,
            "说明": "技术交流出差",
        },
        {
            "员工姓名": "周八",
            "部门": "销售部",
            "日期": "2026-06-10",
            "类别": "差旅费",
            "金额": 4500,
            "发票号": "FP20260006",
            "附件数": 4,
            "说明": "客户拜访出差",
        },
    ]

    result = process_data(sample_data, rules=rules)

    for err in result.errors:
        print(f"❌ 自定义校验失败: {err.message}")
    print()

    print(f"通过校验记录: {len(result.valid_records)}条")
    for rec in result.valid_records:
        print(f"  ✅ {rec.employee_name} - {rec.expense_category}: ¥{rec.amount}")
    print()


def example_4_duplicate_invoice_check():
    print("=" * 60)
    print("示例4: 发票号去重检查")
    print("=" * 60)

    sample_data = [
        {
            "员工姓名": "张三",
            "部门": "技术部",
            "日期": "2026-06-01",
            "类别": "交通费",
            "金额": 300,
            "发票号": "FP20260001",
            "附件数": 1,
        },
        {
            "员工姓名": "李四",
            "部门": "销售部",
            "日期": "2026-06-02",
            "类别": "办公费",
            "金额": 300,
            "发票号": "FP20260001",
            "附件数": 1,
        },
        {
            "员工姓名": "王五",
            "部门": "市场部",
            "日期": "2026-06-03",
            "类别": "通讯费",
            "金额": 200,
            "发票号": "FP20260007",
            "附件数": 1,
        },
    ]

    result = process_data(sample_data)

    print("发票重复检查结果:")
    for err in result.errors:
        if err.error_type == "duplicate_invoice":
            print(f"❌ {err.message}")

    print(f"\n有效记录: {len(result.valid_records)}条")
    for rec in result.valid_records:
        print(f"  ✅ {rec.invoice_number} - {rec.employee_name}")
    print()


def example_5_group_by_employee():
    print("=" * 60)
    print("示例5: 按员工分组统计")
    print("=" * 60)

    sample_data = [
        {"员工姓名": "张三", "部门": "技术部", "日期": "2026-06-01", "类别": "交通费", "金额": 150, "发票号": "FP20260011", "附件数": 1},
        {"员工姓名": "张三", "部门": "技术部", "日期": "2026-06-02", "类别": "餐饮费", "金额": 200, "发票号": "FP20260012", "附件数": 1},
        {"员工姓名": "李四", "部门": "销售部", "日期": "2026-06-01", "类别": "差旅费", "金额": 2500, "发票号": "FP20260013", "附件数": 3},
        {"员工姓名": "李四", "部门": "销售部", "日期": "2026-06-03", "类别": "招待费", "金额": 1200, "发票号": "FP20260014", "附件数": 2},
        {"员工姓名": "王五", "部门": "市场部", "日期": "2026-06-02", "类别": "办公费", "金额": 350, "发票号": "FP20260015", "附件数": 1},
    ]

    cleaner = ReimbursementCleaner()
    result = cleaner.process_data(sample_data)

    print("按员工分组统计:")
    for emp, records in result.grouped_by_employee.items():
        total = sum(r.amount for r in records)
        print(f"\n【{emp}】共{len(records)}笔，合计¥{total:.2f}")
        for r in records:
            print(f"  {r.expense_date} | {r.expense_category} | ¥{r.amount}")

    print()
    cleaner.print_summary()
    print()


def example_6_export_functions():
    print("=" * 60)
    print("示例6: 数据导出功能")
    print("=" * 60)

    sample_data = [
        {"员工姓名": "张三", "部门": "技术部", "日期": "2026-06-01", "类别": "交通费", "金额": 150, "发票号": "FP20260021", "附件数": 1},
        {"员工姓名": "李四", "部门": "销售部", "日期": "2026-06-02", "类别": "餐饮费", "金额": 850, "发票号": "FP20260022", "附件数": 1},
        {"员工姓名": "王五", "部门": "市场部", "日期": "2026-06-03", "类别": "招待费", "金额": 3500, "发票号": "FP20260023", "附件数": 0},
        {"员工姓名": "赵六", "部门": "技术部", "日期": "2026-06-04", "类别": "差旅费", "金额": 12000, "发票号": "FP20260024", "附件数": 5},
    ]

    cleaner = ReimbursementCleaner()
    result = cleaner.process_data(sample_data)

    print("导出清洗后的数据到 cleaned_data.csv...")
    cleaner.export_clean_data("cleaned_data.csv")

    print("导出错误清单到 errors.csv...")
    cleaner.export_errors("errors.csv")

    print("导出修正建议到 suggestions.csv...")
    cleaner.export_correction_suggestions("suggestions.csv")

    print("导出汇总报告到 summary.txt...")
    cleaner.export_summary("summary.txt")

    print("导出JSON格式结果到 result.json...")
    json_data = cleaner.to_json()
    with open("result.json", "w", encoding="utf-8") as f:
        f.write(json_data)

    print("\n✅ 所有文件已导出完成！")
    print()

    print("修正建议:")
    for sug in result.correction_suggestions:
        print(f"  {sug}")
    print()


def example_7_office_workflow_integration():
    print("=" * 60)
    print("示例7: 嵌入财务办公流程的完整示例")
    print("=" * 60)

    def process_monthly_reimbursement(file_path, month):
        print(f"正在处理{month}月份报销单...")

        from datetime import datetime
        year = datetime.now().year
        month_num = int(month.replace("月", ""))
        start_date = date(year, month_num, 1)
        if month_num == 12:
            end_date = date(year + 1, 1, 1) - timedelta(days=1)
        else:
            end_date = date(year, month_num + 1, 1) - timedelta(days=1)

        rules = ReimbursementRules()
        rules.set_date_range(start_date, end_date)

        cleaner = ReimbursementCleaner(rules)

        if isinstance(file_path, str) and file_path.endswith(('.xlsx', '.xls', '.csv')):
            result = cleaner.process_file(file_path)
        else:
            result = cleaner.process_data(file_path)

        print(f"\n处理完成！")
        print(f"- 提交记录: {len(cleaner._raw_data)}条")
        print(f"- 通过审核: {len(result.valid_records)}条")
        print(f"- 总报销金额: ¥{result.total_amount:.2f}")
        print(f"- 问题记录: {len(result.errors)}条")

        if result.errors:
            print(f"\n需要退回修正的记录:")
            for err in result.errors[:5]:
                if err.record_index >= 0:
                    print(f"  第{err.record_index + 1}行: {err.message}")

        if result.warnings:
            print(f"\n需要关注的警告:")
            for warn in result.warnings[:3]:
                if warn.record_index >= 0:
                    print(f"  第{warn.record_index + 1}行: {warn.message}")

        base_name = f"{month}月报销审核结果"
        cleaner.export_clean_data(f"{base_name}_通过.xlsx")
        cleaner.export_errors(f"{base_name}_问题.xlsx")
        cleaner.export_summary(f"{base_name}_汇总.txt")

        print(f"\n✅ 结果已导出为:")
        print(f"  - {base_name}_通过.xlsx")
        print(f"  - {base_name}_问题.xlsx")
        print(f"  - {base_name}_汇总.txt")

        return result

    sample_monthly_data = [
        {"员工姓名": "张三", "部门": "技术部", "日期": "2026-06-01", "类别": "交通费", "金额": 150, "发票号": "FP20260031", "附件数": 1},
        {"员工姓名": "李四", "部门": "销售部", "日期": "2026-06-02", "类别": "餐饮费", "金额": 450, "发票号": "FP20260032", "附件数": 1},
        {"员工姓名": "王五", "部门": "市场部", "日期": "2026-06-03", "类别": "住宿费", "金额": 1800, "发票号": "FP20260033", "附件数": 2},
        {"员工姓名": "赵六", "部门": "行政部", "日期": "2026-06-04", "类别": "办公费", "金额": 600, "发票号": "FP20260034", "附件数": 1},
        {"员工姓名": "孙七", "部门": "技术部", "日期": "2026-06-05", "类别": "培训费", "金额": 2500, "发票号": "FP20260035", "附件数": 3},
    ]

    result = process_monthly_reimbursement(sample_monthly_data, "6月")
    print()


if __name__ == "__main__":
    example_1_simple_file_processing()
    example_2_custom_rules()
    example_3_special_validation()
    example_4_duplicate_invoice_check()
    example_5_group_by_employee()
    example_6_export_functions()
    example_7_office_workflow_integration()

    print("=" * 60)
    print("所有示例运行完成！")
    print("=" * 60)
