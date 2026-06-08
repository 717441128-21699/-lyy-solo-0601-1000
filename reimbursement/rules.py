from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Callable
import re


@dataclass
class ReimbursementRules:
    required_fields: List[str] = field(default_factory=lambda: [
        "employee_name", "expense_date", "expense_category", "amount", "invoice_number"
    ])

    category_limits: Dict[str, float] = field(default_factory=lambda: {
        "交通费": 500.0,
        "餐饮费": 800.0,
        "住宿费": 2000.0,
        "办公费": 1000.0,
        "差旅费": 5000.0,
        "通讯费": 300.0,
        "招待费": 3000.0,
    })

    valid_categories: List[str] = field(default_factory=lambda: [
        "交通费", "餐饮费", "住宿费", "办公费", "差旅费",
        "通讯费", "招待费", "培训费", "会议费", "其他"
    ])

    department_budgets: Dict[str, float] = field(default_factory=lambda: {
        "技术部": 50000.0,
        "市场部": 30000.0,
        "销售部": 80000.0,
        "行政部": 20000.0,
        "财务部": 15000.0,
        "人事部": 15000.0,
    })

    date_range: Optional[tuple] = None

    single_reimbursement_limit: float = 10000.0

    special_approval_threshold: float = 5000.0

    special_approval_categories: List[str] = field(default_factory=lambda: ["招待费", "会议费"])

    category_aliases: Dict[str, str] = field(default_factory=lambda: {
        "打车": "交通费", "出租车": "交通费", "公交": "交通费", "地铁": "交通费",
        "吃饭": "餐饮费", "餐费": "餐饮费", "聚餐": "餐饮费",
        "酒店": "住宿费", "住宿": "住宿费",
        "办公用品": "办公费", "文具": "办公费",
        "出差": "差旅费",
        "话费": "通讯费", "电话": "通讯费",
        "招待": "招待费", "应酬": "招待费",
        "培训": "培训费",
        "会议": "会议费",
    })

    field_aliases: Dict[str, List[str]] = field(default_factory=lambda: {
        "employee_id": ["员工编号", "工号", "employee_id", "emp_id"],
        "employee_name": ["员工姓名", "姓名", "申请人", "employee_name", "name"],
        "department": ["部门", "所属部门", "department", "dept"],
        "expense_date": ["日期", "发生日期", "消费日期", "expense_date", "date"],
        "expense_category": ["费用类别", "类别", "项目", "expense_category", "category"],
        "amount": ["金额", "报销金额", "费用", "amount", "total"],
        "invoice_number": ["发票号", "发票号码", "票据号", "invoice_number", "invoice"],
        "attachment_count": ["附件数", "附件数量", "张数", "attachment_count"],
        "has_attachment": ["有无附件", "是否有附件", "has_attachment"],
        "description": ["摘要", "说明", "事由", "description", "remark"],
        "approver": ["审批人", "审核人", "approver"],
        "approval_status": ["审批状态", "状态", "approval_status", "status"],
        "remark": ["备注", "remark"],
    })

    attachment_required_categories: List[str] = field(default_factory=lambda: [
        "住宿费", "差旅费", "招待费", "会议费", "培训费"
    ])

    date_format_patterns: List[str] = field(default_factory=lambda: [
        "%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d",
        "%Y年%m月%d日", "%m/%d/%Y", "%d/%m/%Y",
        "%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S",
    ])

    invoice_format_pattern: str = r'^[0-9A-Z]{8,20}$'

    special_validation: Optional[Callable[[Dict[str, Any]], Optional[str]]] = None

    def set_date_range(self, start_date: date, end_date: date) -> None:
        self.date_range = (start_date, end_date)

    def add_category_limit(self, category: str, limit: float) -> None:
        self.category_limits[category] = limit

    def add_department_budget(self, department: str, budget: float) -> None:
        self.department_budgets[department] = budget

    def add_required_field(self, field: str) -> None:
        if field not in self.required_fields:
            self.required_fields.append(field)

    def remove_required_field(self, field: str) -> None:
        if field in self.required_fields:
            self.required_fields.remove(field)

    def normalize_category(self, category_input: str) -> str:
        if not category_input:
            return ""
        category = str(category_input).strip()
        if category in self.valid_categories:
            return category
        if category in self.category_aliases:
            return self.category_aliases[category]
        for alias, standard in self.category_aliases.items():
            if alias in category or category in alias:
                return standard
        return "其他"

    def is_special_approval_needed(self, amount: float, category: str) -> bool:
        if amount >= self.special_approval_threshold:
            return True
        if category in self.special_approval_categories and amount >= self.category_limits.get(category, 0) * 0.8:
            return True
        return False

    def validate_invoice_format(self, invoice_number: str) -> bool:
        if not invoice_number:
            return False
        return bool(re.match(self.invoice_format_pattern, str(invoice_number).strip().upper()))

    def get_field_standard_name(self, input_name: str) -> Optional[str]:
        input_lower = str(input_name).strip().lower()
        for standard, aliases in self.field_aliases.items():
            if input_lower == standard.lower():
                return standard
            for alias in aliases:
                if input_lower == alias.lower():
                    return standard
        return None

    @classmethod
    def from_dict(cls, config: Dict[str, Any]) -> "ReimbursementRules":
        rules = cls()
        for key, value in config.items():
            if hasattr(rules, key):
                setattr(rules, key, value)
        return rules

    def to_dict(self) -> Dict[str, Any]:
        return {
            "required_fields": self.required_fields,
            "category_limits": self.category_limits,
            "valid_categories": self.valid_categories,
            "department_budgets": self.department_budgets,
            "date_range": [d.isoformat() for d in self.date_range] if self.date_range else None,
            "single_reimbursement_limit": self.single_reimbursement_limit,
            "special_approval_threshold": self.special_approval_threshold,
            "special_approval_categories": self.special_approval_categories,
        }
