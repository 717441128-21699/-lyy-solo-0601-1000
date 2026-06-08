from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple
from .models import ReimbursementRecord
from .rules import ReimbursementRules


class FieldNormalizer:
    def __init__(self, rules: ReimbursementRules):
        self.rules = rules

    def normalize_field_name(self, field_name: str) -> Optional[str]:
        return self.rules.get_field_standard_name(field_name)

    def normalize_record(self, raw_data: Dict[str, Any]) -> ReimbursementRecord:
        normalized_data = {}
        for key, value in raw_data.items():
            standard_name = self.normalize_field_name(str(key))
            if standard_name:
                normalized_data[standard_name] = value

        record = ReimbursementRecord(raw_data=raw_data)

        for field in ['employee_id', 'employee_name', 'department', 'description', 'approver', 'approval_status', 'remark']:
            if field in normalized_data and normalized_data[field] is not None:
                setattr(record, field, str(normalized_data[field]).strip())

        if 'expense_date' in normalized_data and normalized_data['expense_date'] is not None:
            record.expense_date = self._parse_date(normalized_data['expense_date'])

        if 'expense_category' in normalized_data and normalized_data['expense_category'] is not None:
            record.expense_category = self.rules.normalize_category(normalized_data['expense_category'])

        if 'amount' in normalized_data and normalized_data['amount'] is not None:
            record.amount = self._parse_amount(normalized_data['amount'])

        if 'invoice_number' in normalized_data and normalized_data['invoice_number'] is not None:
            record.invoice_number = str(normalized_data['invoice_number']).strip().upper()

        if 'attachment_count' in normalized_data and normalized_data['attachment_count'] is not None:
            try:
                record.attachment_count = int(normalized_data['attachment_count'])
            except (ValueError, TypeError):
                record.attachment_count = 0

        if 'has_attachment' in normalized_data and normalized_data['has_attachment'] is not None:
            record.has_attachment = self._parse_bool(normalized_data['has_attachment'])

        if record.attachment_count > 0:
            record.has_attachment = True

        return record

    def normalize_records(self, raw_records: List[Dict[str, Any]]) -> List[ReimbursementRecord]:
        return [self.normalize_record(r) for r in raw_records]

    def _parse_date(self, value: Any) -> Optional[date]:
        if value is None or value == '':
            return None

        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value

        str_value = str(value).strip()
        if not str_value:
            return None

        for pattern in self.rules.date_format_patterns:
            try:
                dt = datetime.strptime(str_value, pattern)
                return dt.date()
            except ValueError:
                continue

        try:
            import pandas as pd
            dt = pd.to_datetime(str_value)
            return dt.date()
        except:
            pass

        return None

    def _parse_amount(self, value: Any) -> float:
        if value is None or value == '':
            return 0.0

        if isinstance(value, (int, float)):
            return float(value)

        str_value = str(value).strip()
        str_value = str_value.replace('¥', '').replace('￥', '').replace(',', '').replace(' ', '')
        str_value = str_value.replace('元', '').replace('块', '')

        try:
            return float(str_value)
        except ValueError:
            return 0.0

    def _parse_bool(self, value: Any) -> bool:
        if isinstance(value, bool):
            return value

        if isinstance(value, (int, float)):
            return value > 0

        str_value = str(value).strip().lower()
        return str_value in ['是', '有', 'true', 'yes', 'y', '1', '有附件', '已上传']

    def generate_summary(self, record: ReimbursementRecord) -> str:
        parts = []
        if record.employee_name:
            parts.append(record.employee_name)
        if record.expense_date:
            parts.append(record.expense_date.strftime('%Y-%m-%d'))
        if record.expense_category:
            parts.append(record.expense_category)
        if record.amount > 0:
            parts.append(f"¥{record.amount:.2f}")
        if record.description:
            parts.append(record.description[:30])

        return " | ".join(parts)

    def generate_full_summary(self, records: List[ReimbursementRecord]) -> Dict[str, Any]:
        total_amount = sum(r.amount for r in records)
        category_summary = {}
        department_summary = {}

        for r in records:
            cat = r.expense_category or '未分类'
            dept = r.department or '未分配'
            category_summary[cat] = category_summary.get(cat, 0) + r.amount
            department_summary[dept] = department_summary.get(dept, 0) + r.amount

        employees = list(set(r.employee_name for r in records if r.employee_name))
        categories = list(set(r.expense_category for r in records if r.expense_category))

        date_range = None
        dates = [r.expense_date for r in records if r.expense_date]
        if dates:
            date_range = (min(dates), max(dates))

        return {
            "total_records": len(records),
            "total_amount": total_amount,
            "employee_count": len(employees),
            "category_count": len(categories),
            "employees": employees,
            "categories": categories,
            "category_summary": category_summary,
            "department_summary": department_summary,
            "date_range": date_range,
            "summary_text": self._generate_summary_text(
                total_amount, len(records), category_summary, employees, date_range
            ),
        }

    def _generate_summary_text(
        self,
        total_amount: float,
        record_count: int,
        category_summary: Dict[str, float],
        employees: List[str],
        date_range: Optional[tuple],
    ) -> str:
        parts = [f"共{record_count}条报销记录，总金额¥{total_amount:.2f}。"]

        if employees:
            if len(employees) <= 5:
                parts.append(f"涉及员工：{'、'.join(employees)}。")
            else:
                parts.append(f"涉及{len(employees)}名员工。")

        if date_range:
            parts.append(
                f"日期范围：{date_range[0].strftime('%Y-%m-%d')}至{date_range[1].strftime('%Y-%m-%d')}。"
            )

        if category_summary:
            top_cats = sorted(category_summary.items(), key=lambda x: x[1], reverse=True)[:3]
            cat_parts = [f"{cat}¥{amt:.2f}" for cat, amt in top_cats]
            parts.append(f"主要类别：{'、'.join(cat_parts)}。")

        return "".join(parts)
