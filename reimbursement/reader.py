import os
from typing import Any, Dict, List, Optional, Tuple
import io
from datetime import date, datetime


class DataReader:
    @staticmethod
    def read_file(file_path: str, sheet_name: Optional[str] = None) -> List[Dict[str, Any]]:
        ext = os.path.splitext(file_path)[1].lower()
        if ext in ['.xlsx', '.xls']:
            return DataReader._read_excel(file_path, sheet_name)
        elif ext == '.csv':
            return DataReader._read_csv(file_path)
        else:
            raise ValueError(f"不支持的文件格式: {ext}")

    @staticmethod
    def _read_excel(file_path: str, sheet_name: Optional[str] = None) -> List[Dict[str, Any]]:
        try:
            import pandas as pd
        except ImportError:
            raise ImportError("读取Excel文件需要安装pandas和openpyxl库")

        if sheet_name:
            df = pd.read_excel(file_path, sheet_name=sheet_name)
        else:
            df = pd.read_excel(file_path)

        return DataReader._dataframe_to_records(df)

    @staticmethod
    def _read_csv(file_path: str) -> List[Dict[str, Any]]:
        try:
            import pandas as pd
        except ImportError:
            raise ImportError("读取CSV文件需要安装pandas库")

        encodings = ['utf-8', 'gbk', 'gb2312', 'utf-16']
        last_error = None
        for enc in encodings:
            try:
                df = pd.read_csv(file_path, encoding=enc)
                return DataReader._dataframe_to_records(df)
            except UnicodeDecodeError as e:
                last_error = e
                continue
        raise last_error or ValueError("无法识别CSV文件编码")

    @staticmethod
    def _dataframe_to_records(df) -> List[Dict[str, Any]]:
        import pandas as pd

        df = df.where(pd.notnull(df), None)
        records = df.to_dict('records')

        cleaned_records = []
        for record in records:
            cleaned = {}
            for key, value in record.items():
                if isinstance(key, str):
                    key = key.strip()
                if pd.isna(value):
                    cleaned[key] = None
                elif isinstance(value, pd.Timestamp):
                    cleaned[key] = value.to_pydatetime()
                else:
                    cleaned[key] = value
            if any(v is not None and v != '' for v in cleaned.values()):
                cleaned_records.append(cleaned)

        return cleaned_records

    @staticmethod
    def read_dict_list(data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        cleaned = []
        for record in data:
            if not isinstance(record, dict):
                continue
            new_record = {}
            for k, v in record.items():
                new_record[k] = v
            cleaned.append(new_record)
        return cleaned

    @staticmethod
    def to_dataframe(records: List[Dict[str, Any]]):
        try:
            import pandas as pd
        except ImportError:
            raise ImportError("导出需要安装pandas库")
        return pd.DataFrame(records)

    @staticmethod
    def export_excel(records: List[Dict[str, Any]], file_path: str, sheet_name: str = "Sheet1") -> None:
        try:
            import pandas as pd
        except ImportError:
            raise ImportError("导出Excel需要安装pandas和openpyxl库")

        df = DataReader.to_dataframe(records)
        df.to_excel(file_path, sheet_name=sheet_name, index=False)

    @staticmethod
    def export_csv(records: List[Dict[str, Any]], file_path: str, encoding: str = 'utf-8-sig') -> None:
        try:
            import pandas as pd
        except ImportError:
            raise ImportError("导出CSV需要安装pandas库")

        df = DataReader.to_dataframe(records)
        df.to_csv(file_path, encoding=encoding, index=False)
