from reimbursement import ReimbursementCleaner, process_file

print("测试CSV文件处理...")
cleaner = ReimbursementCleaner()
result = cleaner.process_file("test_reimbursement.csv")

cleaner.print_summary()

print("\n" + "=" * 60)
print("导出结果文件...")
cleaner.export_clean_data("cleaned_data.xlsx")
cleaner.export_errors("errors.xlsx")
cleaner.export_summary("summary.txt")
print("导出完成！")

print("\n" + "=" * 60)
print("员工分组统计:")
for emp, recs in result.grouped_by_employee.items():
    total = sum(r.amount for r in recs)
    print(f"  {emp}: {len(recs)}笔, ¥{total:.2f}")

print("\n" + "=" * 60)
print("修正建议:")
for sug in result.correction_suggestions:
    print(f"  {sug}")
