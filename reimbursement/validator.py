from datetime import date
from typing import Any, Dict, List, Optional, Tuple
from collections import defaultdict
from .models import ReimbursementRecord, ValidationError, ValidationResult
from .rules import ReimbursementRules
from .normalizer import FieldNormalizer


class ReimbursementValidator:
    def __init__(self, rules: ReimbursementRules, normalizer: FieldNormalizer):
        self.rules = rules
        self.normalizer = normalizer
        self.department_totals: Dict[str, float] = defaultdict(float)

    def validate(
        self, records: List[ReimbursementRecord]
    ) -> ValidationResult:
        result = ValidationResult()
        invoice_numbers: Dict[str, List[int]] = defaultdict(list)

        for idx, record in enumerate(records):
            record_errors = self._validate_single_record(idx, record)
            record_warnings: List[ValidationError] = []

            if record.invoice_number:
                invoice_numbers[record.invoice_number].append(idx)

            self._check_amount_warnings(idx, record, record_warnings)
            self._check_special_approval(idx, record, record_warnings)

            if record_errors:
                result.errors.extend(record_errors)
            else:
                if record.department:
                    self.department_totals[record.department] += record.amount
                result.valid_records.append(record)

            result.warnings.extend(record_warnings)

        self._check_duplicate_invoices(invoice_numbers, result)
        self._check_department_budgets(result)
        self._generate_summary(result)
        self._group_by_employee(result)
        self._generate_correction_suggestions(result)

        return result

    def _validate_single_record(
        self, index: int, record: ReimbursementRecord
    ) -> List[ValidationError]:
        errors: List[ValidationError] = []

        self._check_required_fields(index, record, errors)
        self._check_amount(index, record, errors)
        self._check_date(index, record, errors)
        self._check_category(index, record, errors)
        self._check_invoice(index, record, errors)
        self._check_attachment(index, record, errors)
        self._check_special_validation(index, record, errors)

        return errors

    def _check_required_fields(
        self, index: int, record: ReimbursementRecord, errors: List[ValidationError]
    ) -> None:
        record_dict = record.to_dict()
        for field in self.rules.required_fields:
            value = record_dict.get(field)
            is_empty = False
            if value is None or value == '' or (isinstance(value, float) and value == 0.0):
                is_empty = True
            if field == 'expense_date' and not record.expense_date:
                is_empty = True

            if is_empty:
                errors.append(
                    ValidationError(
                        record_index=index,
                        field=field,
                        error_type="missing_required",
                        message=f"必填字段'{field}'为空",
                        severity="error",
                        suggestion=f"请补充'{field}'字段的内容",
                    )
                )

    def _check_amount(
        self, index: int, record: ReimbursementRecord, errors: List[ValidationError]
    ) -> None:
        if record.amount <= 0:
            errors.append(
                ValidationError(
                    record_index=index,
                    field="amount",
                    error_type="invalid_amount",
                    message=f"金额必须大于0，当前值为{record.amount}",
                    severity="error",
                    suggestion="请检查并填写正确的报销金额",
                )
            )
            return

        if record.amount > self.rules.single_reimbursement_limit:
            errors.append(
                ValidationError(
                    record_index=index,
                    field="amount",
                    error_type="amount_exceed_limit",
                    message=f"单笔金额{record.amount}超过上限{self.rules.single_reimbursement_limit}",
                    severity="error",
                    suggestion=f"单笔报销金额不得超过{self.rules.single_reimbursement_limit}元，请拆分或提交特殊审批",
                )
            )

        category_limit = self.rules.category_limits.get(record.expense_category)
        if category_limit and record.amount > category_limit:
            errors.append(
                ValidationError(
                    record_index=index,
                    field="amount",
                    error_type="category_limit_exceeded",
                    message=f"{record.expense_category}金额{record.amount}超过类别上限{category_limit}",
                    severity="error",
                    suggestion=f"{record.expense_category}单笔上限为{category_limit}元，请核对",
                )
            )

    def _check_amount_warnings(
        self, index: int, record: ReimbursementRecord, warnings: List[ValidationError]
    ) -> None:
        category_limit = self.rules.category_limits.get(record.expense_category)
        if category_limit and 0 < record.amount <= self.rules.single_reimbursement_limit:
            ratio = record.amount / category_limit
            if 0.8 <= ratio < 1.0:
                warnings.append(
                    ValidationError(
                        record_index=index,
                        field="amount",
                        error_type="amount_near_limit",
                        message=f"{record.expense_category}金额{record.amount}已达类别上限的{ratio:.0%}",
                        severity="warning",
                        suggestion=f"金额已接近{record.expense_category}上限{category_limit}元",
                    )
                )

    def _check_date(
        self, index: int, record: ReimbursementRecord, errors: List[ValidationError]
    ) -> None:
        if not record.expense_date:
            return

        today = date.today()
        if record.expense_date > today:
            errors.append(
                ValidationError(
                    record_index=index,
                    field="expense_date",
                    error_type="future_date",
                    message=f"日期{record.expense_date}不能晚于今天",
                    severity="error",
                    suggestion="请检查并修正日期，不能使用未来日期",
                )
            )

        if self.rules.date_range:
            start, end = self.rules.date_range
            if record.expense_date < start or record.expense_date > end:
                errors.append(
                    ValidationError(
                        record_index=index,
                        field="expense_date",
                        error_type="date_out_of_range",
                        message=f"日期{record.expense_date}超出允许范围{start}至{end}",
                        severity="error",
                        suggestion=f"报销日期需在{start}至{end}之间",
                    )
                )

    def _check_category(
        self, index: int, record: ReimbursementRecord, errors: List[ValidationError]
    ) -> None:
        if not record.expense_category:
            return

        if record.expense_category not in self.rules.valid_categories:
            errors.append(
                ValidationError(
                    record_index=index,
                    field="expense_category",
                    error_type="invalid_category",
                    message=f"无效的费用类别：{record.expense_category}",
                    severity="error",
                    suggestion=f"请从以下类别中选择：{', '.join(self.rules.valid_categories)}",
                )
            )

    def _check_invoice(
        self, index: int, record: ReimbursementRecord, errors: List[ValidationError]
    ) -> None:
        if not record.invoice_number:
            return

        if not self.rules.validate_invoice_format(record.invoice_number):
            errors.append(
                ValidationError(
                    record_index=index,
                    field="invoice_number",
                    error_type="invalid_invoice_format",
                    message=f"发票号格式不正确：{record.invoice_number}",
                    severity="error",
                    suggestion="发票号应为8-20位数字或大写字母",
                )
            )

    def _check_duplicate_invoices(
        self, invoice_numbers: Dict[str, List[int]], result: ValidationResult
    ) -> None:
        for invoice, indices in invoice_numbers.items():
            if len(indices) > 1:
                for idx in indices:
                    result.errors.append(
                        ValidationError(
                            record_index=idx,
                            field="invoice_number",
                            error_type="duplicate_invoice",
                            message=f"发票号{invoice}重复，出现在第{[i+1 for i in indices]}行",
                            severity="error",
                            suggestion="请检查是否重复录入，同一发票号只能使用一次",
                        )
                    )
                    for i, rec in enumerate(result.valid_records):
                        if rec.invoice_number == invoice:
                            result.valid_records.pop(i)
                            break

    def _check_attachment(
        self, index: int, record: ReimbursementRecord, errors: List[ValidationError]
    ) -> None:
        if record.expense_category in self.rules.attachment_required_categories:
            if not record.has_attachment or record.attachment_count <= 0:
                errors.append(
                    ValidationError(
                        record_index=index,
                        field="has_attachment",
                        error_type="missing_attachment",
                        message=f"{record.expense_category}需要上传附件",
                        severity="error",
                        suggestion=f"{record.expense_category}必须提供发票等凭证附件",
                    )
                )

    def _check_special_approval(
        self, index: int, record: ReimbursementRecord, warnings: List[ValidationError]
    ) -> None:
        if self.rules.is_special_approval_needed(record.amount, record.expense_category):
            warnings.append(
                ValidationError(
                    record_index=index,
                    field="approval_status",
                    error_type="special_approval_needed",
                    message=f"该笔报销需要特殊审批（金额{record.amount}，类别{record.expense_category}）",
                    severity="warning",
                    suggestion="请提交财务经理或总监进行特殊审批",
                )
            )

    def _check_department_budgets(self, result: ValidationResult) -> None:
        for dept, total in self.department_totals.items():
            budget = self.rules.department_budgets.get(dept)
            if budget:
                if total > budget:
                    result.errors.append(
                        ValidationError(
                            record_index=-1,
                            field="department",
                            error_type="budget_exceeded",
                            message=f"部门{dept}总报销{total}超出预算{budget}",
                            severity="error",
                            suggestion=f"{dept}本月预算已用完，超支{total - budget:.2f}元",
                        )
                    )
                elif total >= budget * 0.9:
                    result.warnings.append(
                        ValidationError(
                            record_index=-1,
                            field="department",
                            error_type="budget_near_limit",
                            message=f"部门{dept}报销已达预算的{total/budget:.0%}",
                            severity="warning",
                            suggestion=f"{dept}预算即将用完，剩余{budget - total:.2f}元",
                        )
                    )

    def _check_special_validation(
        self, index: int, record: ReimbursementRecord, errors: List[ValidationError]
    ) -> None:
        if self.rules.special_validation:
            try:
                msg = self.rules.special_validation(record.to_dict())
                if msg:
                    errors.append(
                        ValidationError(
                            record_index=index,
                            field="special",
                            error_type="custom_validation_failed",
                            message=msg,
                            severity="error",
                            suggestion="请根据自定义规则检查数据",
                        )
                    )
            except Exception as e:
                errors.append(
                    ValidationError(
                        record_index=index,
                        field="special",
                        error_type="validation_error",
                        message=f"自定义校验异常：{str(e)}",
                        severity="warning",
                        suggestion="请检查自定义校验逻辑",
                    )
                )

    def _generate_summary(self, result: ValidationResult) -> None:
        if result.valid_records:
            full_summary = self.normalizer.generate_full_summary(result.valid_records)
            result.summary = full_summary

    def _group_by_employee(self, result: ValidationResult) -> None:
        grouped: Dict[str, List[ReimbursementRecord]] = defaultdict(list)
        for record in result.valid_records:
            key = record.employee_name or record.employee_id or "未知员工"
            grouped[key].append(record)
        result.grouped_by_employee = dict(grouped)

    def _generate_correction_suggestions(self, result: ValidationResult) -> None:
        suggestions: List[str] = []
        error_types = defaultdict(int)

        for err in result.errors:
            error_types[err.error_type] += 1

        for err_type, count in error_types.items():
            if err_type == "missing_required":
                suggestions.append(f"【必填字段缺失】共{count}处，请检查并补充所有必填字段")
            elif err_type == "invalid_amount":
                suggestions.append(f"【金额错误】共{count}处，请确保金额大于0且不超过上限")
            elif err_type == "duplicate_invoice":
                suggestions.append(f"【发票重复】共{count}处，请删除重复的发票记录")
            elif err_type == "missing_attachment":
                suggestions.append(f"【附件缺失】共{count}处，请上传必要的凭证附件")
            elif err_type == "date_out_of_range":
                suggestions.append(f"【日期超范围】共{count}处，请检查日期是否在允许范围内")
            elif err_type == "future_date":
                suggestions.append(f"【未来日期】共{count}处，请修正为正确的日期")
            elif err_type == "category_limit_exceeded":
                suggestions.append(f"【类别超支】共{count}处，请核对各类别报销上限")
            elif err_type == "budget_exceeded":
                suggestions.append(f"【预算超支】有部门预算已用完，请调整报销计划")
            else:
                suggestions.append(f"【{err_type}】共{count}处需要处理")

        warning_types = defaultdict(int)
        for w in result.warnings:
            warning_types[w.error_type] += 1

        for warn_type, count in warning_types.items():
            if warn_type == "special_approval_needed":
                suggestions.append(f"⚠️ 【需特批】共{count}笔报销需要特殊审批")
            elif warn_type == "amount_near_limit":
                suggestions.append(f"⚠️ 【接近上限】共{count}笔金额接近类别上限")
            elif warn_type == "budget_near_limit":
                suggestions.append(f"⚠️ 【预算预警】有部门预算即将用尽")

        if result.errors:
            suggestions.append(f"\n总计：{len(result.errors)}个错误，{len(result.warnings)}个警告")
            suggestions.append(f"通过校验：{len(result.valid_records)}条，总金额¥{result.total_amount:.2f}")

        result.correction_suggestions = suggestions
