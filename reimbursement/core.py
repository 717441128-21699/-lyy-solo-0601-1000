from typing import Any, Dict, List, Optional, Union
from datetime import date
import json
import csv
import os

from .models import ReimbursementRecord, ValidationResult, ValidationError
from .rules import ReimbursementRules
from .reader import DataReader
from .normalizer import FieldNormalizer
from .validator import ReimbursementValidator


class ReimbursementCleaner:
    def __init__(self, rules: Optional[ReimbursementRules] = None):
        self.rules = rules or ReimbursementRules()
        self.normalizer = FieldNormalizer(self.rules)
        self.validator = ReimbursementValidator(self.rules, self.normalizer)
        self.reader = DataReader()
        self._raw_data: List[Dict[str, Any]] = []
        self._normalized_records: List[ReimbursementRecord] = []
        self._result: Optional[ValidationResult] = None

    def load_file(self, file_path: str, sheet_name: Optional[str] = None) -> "ReimbursementCleaner":
        self._raw_data = self.reader.read_file(file_path, sheet_name)
        return self

    def load_data(self, data: List[Dict[str, Any]]) -> "ReimbursementCleaner":
        self._raw_data = self.reader.read_dict_list(data)
        return self

    def normalize(self) -> "ReimbursementCleaner":
        if not self._raw_data:
            raise ValueError("请先加载数据")
        self._normalized_records = self.normalizer.normalize_records(self._raw_data)
        return self

    def validate(self) -> ValidationResult:
        if not self._normalized_records:
            if self._raw_data:
                self.normalize()
            else:
                raise ValueError("请先加载数据")

        self._result = self.validator.validate(self._normalized_records)
        return self._result

    def process_file(self, file_path: str, sheet_name: Optional[str] = None) -> ValidationResult:
        return self.load_file(file_path, sheet_name).normalize().validate()

    def process_data(self, data: List[Dict[str, Any]]) -> ValidationResult:
        return self.load_data(data).normalize().validate()

    def get_result(self) -> Optional[ValidationResult]:
        return self._result

    def generate_summary_text(self) -> str:
        if not self._result or not self._result.valid_records:
            return "暂无有效数据"

        summary = self._result.summary
        text = [
            "=" * 60,
            "报销单数据清洗报告",
            "=" * 60,
            f"记录总数: {len(self._raw_data)}",
            f"有效记录: {len(self._result.valid_records)}",
            f"错误数: {len(self._result.errors)}",
            f"警告数: {len(self._result.warnings)}",
            f"总金额: ¥{self._result.total_amount:.2f}",
            "",
        ]

        if "summary_text" in summary:
            text.append(summary["summary_text"])
            text.append("")

        if "category_summary" in summary:
            text.append("各类别金额统计:")
            for cat, amt in sorted(summary["category_summary"].items(), key=lambda x: x[1], reverse=True):
                text.append(f"  {cat}: ¥{amt:.2f}")
            text.append("")

        if "department_summary" in summary:
            text.append("各部门金额统计:")
            for dept, amt in sorted(summary["department_summary"].items(), key=lambda x: x[1], reverse=True):
                text.append(f"  {dept}: ¥{amt:.2f}")
            text.append("")

        if self._result.grouped_by_employee:
            text.append("按员工分组统计:")
            for emp, recs in sorted(self._result.grouped_by_employee.items(), key=lambda x: sum(r.amount for r in x[1]), reverse=True):
                emp_total = sum(r.amount for r in recs)
                text.append(f"  {emp}: {len(recs)}笔，¥{emp_total:.2f}")
            text.append("")

        if self._result.errors:
            text.append("-" * 60)
            text.append("错误清单:")
            for err in self._result.errors[:10]:
                if err.record_index >= 0:
                    text.append(f"  第{err.record_index + 1}行 - [{err.field}] {err.message}")
                else:
                    text.append(f"  [{err.field}] {err.message}")
            if len(self._result.errors) > 10:
                text.append(f"  ... 还有{len(self._result.errors) - 10}个错误")

        if self._result.warnings:
            text.append("-" * 60)
            text.append("警告清单:")
            for warn in self._result.warnings[:5]:
                if warn.record_index >= 0:
                    text.append(f"  第{warn.record_index + 1}行 - [{warn.field}] {warn.message}")
                else:
                    text.append(f"  [{warn.field}] {warn.message}")
            if len(self._result.warnings) > 5:
                text.append(f"  ... 还有{len(self._result.warnings) - 5}个警告")

        if self._result.correction_suggestions:
            text.append("-" * 60)
            text.append("修正建议:")
            for sug in self._result.correction_suggestions:
                text.append(f"  {sug}")

        text.append("=" * 60)
        return "\n".join(text)

    def export_clean_data(self, file_path: str) -> None:
        if not self._result:
            raise ValueError("请先执行校验")

        records = [r.to_dict() for r in self._result.valid_records]
        ext = os.path.splitext(file_path)[1].lower()
        if ext == '.csv':
            self.reader.export_csv(records, file_path)
        else:
            self.reader.export_excel(records, file_path)

    def export_errors(self, file_path: str) -> None:
        if not self._result:
            raise ValueError("请先执行校验")

        errors = [e.to_dict() for e in self._result.errors]
        warnings = [w.to_dict() for w in self._result.warnings]

        for e in errors:
            e['type'] = '错误'
        for w in warnings:
            w['type'] = '警告'

        all_issues = errors + warnings
        ext = os.path.splitext(file_path)[1].lower()
        if ext == '.csv':
            self.reader.export_csv(all_issues, file_path)
        else:
            self.reader.export_excel(all_issues, file_path)

    def export_correction_suggestions(self, file_path: str) -> None:
        if not self._result:
            raise ValueError("请先执行校验")

        suggestions = [{"序号": i + 1, "建议": s} for i, s in enumerate(self._result.correction_suggestions)]
        ext = os.path.splitext(file_path)[1].lower()
        if ext == '.csv':
            self.reader.export_csv(suggestions, file_path)
        else:
            self.reader.export_excel(suggestions, file_path)

    def export_summary(self, file_path: str) -> None:
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(self.generate_summary_text())

    def to_json(self) -> str:
        if not self._result:
            raise ValueError("请先执行校验")
        return json.dumps(self._result.to_dict(), ensure_ascii=False, indent=2)

    def print_summary(self) -> None:
        print(self.generate_summary_text())


def process_file(
    file_path: str,
    sheet_name: Optional[str] = None,
    rules: Optional[ReimbursementRules] = None,
) -> ValidationResult:
    cleaner = ReimbursementCleaner(rules)
    return cleaner.process_file(file_path, sheet_name)


def process_data(
    data: List[Dict[str, Any]],
    rules: Optional[ReimbursementRules] = None,
) -> ValidationResult:
    cleaner = ReimbursementCleaner(rules)
    return cleaner.process_data(data)
