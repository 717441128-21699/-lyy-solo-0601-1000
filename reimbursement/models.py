from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Dict, List, Optional


@dataclass
class ReimbursementRecord:
    employee_id: str = ""
    employee_name: str = ""
    department: str = ""
    expense_date: Optional[date] = None
    expense_category: str = ""
    amount: float = 0.0
    invoice_number: str = ""
    attachment_count: int = 0
    has_attachment: bool = False
    description: str = ""
    approver: str = ""
    approval_status: str = ""
    remark: str = ""
    raw_data: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "employee_id": self.employee_id,
            "employee_name": self.employee_name,
            "department": self.department,
            "expense_date": self.expense_date.isoformat() if self.expense_date else "",
            "expense_category": self.expense_category,
            "amount": self.amount,
            "invoice_number": self.invoice_number,
            "attachment_count": self.attachment_count,
            "has_attachment": self.has_attachment,
            "description": self.description,
            "approver": self.approver,
            "approval_status": self.approval_status,
            "remark": self.remark,
        }


@dataclass
class ValidationError:
    record_index: int
    field: str
    error_type: str
    message: str
    severity: str = "error"
    suggestion: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "record_index": self.record_index,
            "field": self.field,
            "error_type": self.error_type,
            "message": self.message,
            "severity": self.severity,
            "suggestion": self.suggestion,
        }


@dataclass
class ValidationResult:
    valid_records: List[ReimbursementRecord] = field(default_factory=list)
    errors: List[ValidationError] = field(default_factory=list)
    warnings: List[ValidationError] = field(default_factory=list)
    summary: Dict[str, Any] = field(default_factory=dict)
    grouped_by_employee: Dict[str, List[ReimbursementRecord]] = field(default_factory=dict)
    correction_suggestions: List[str] = field(default_factory=list)

    @property
    def total_amount(self) -> float:
        return sum(r.amount for r in self.valid_records)

    @property
    def has_errors(self) -> bool:
        return len(self.errors) > 0

    def get_error_summary(self) -> Dict[str, int]:
        summary: Dict[str, int] = {}
        for err in self.errors:
            key = f"{err.error_type}:{err.field}"
            summary[key] = summary.get(key, 0) + 1
        return summary

    def to_dict(self) -> Dict[str, Any]:
        def _serialize_date_range(dr):
            if dr and isinstance(dr, (tuple, list)) and len(dr) == 2:
                return [d.isoformat() if hasattr(d, 'isoformat') else str(d) for d in dr]
            return dr

        cleaned_summary = {}
        for k, v in self.summary.items():
            if k == 'date_range':
                cleaned_summary[k] = _serialize_date_range(v)
            else:
                cleaned_summary[k] = v

        return {
            "valid_records": [r.to_dict() for r in self.valid_records],
            "errors": [e.to_dict() for e in self.errors],
            "warnings": [w.to_dict() for w in self.warnings],
            "summary": {
                **cleaned_summary,
                "total_amount": self.total_amount,
                "valid_count": len(self.valid_records),
                "error_count": len(self.errors),
                "warning_count": len(self.warnings),
            },
            "grouped_by_employee": {
                emp: [r.to_dict() for r in recs]
                for emp, recs in self.grouped_by_employee.items()
            },
            "correction_suggestions": self.correction_suggestions,
        }
