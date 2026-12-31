#!/usr/bin/env python3
"""只讀比較本地 JSON 計劃與快照；不訪問 OpenViking、不寫檔案、不判斷文獻身份。Python 3.9+。"""
import json
import sys
from pathlib import Path
from typing import Any


def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """拒絕靜默覆蓋重複 JSON 鍵。"""
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'重複鍵：{key}')
        result[key] = value
    return result


def valid_value(value: Any) -> bool:
    """接受精確文本，或嚴格的顯式缺失標記。"""
    return isinstance(value, str) or (
        isinstance(value, dict) and list(value) == ['$absent'] and value['$absent'] is True
    )


def inspect_plan(plan: dict, snapshot: dict) -> dict[str, str]:
    """按計劃順序比較路徑、依賴和內容；不把未觀察當作不存在。"""
    decisions: dict[str, str] = {}
    if not isinstance(plan.get('ops'), list):
        raise ValueError('ops 必須是按依賴排序的陣列')
    for op in plan['ops']:
        if not isinstance(op, dict):
            raise ValueError('每項操作必須是物件')
        path = op.get('path')
        if (not isinstance(path, str) or any(c in path for c in ':\\%\x00')
                or any(s in ('', '.', '..') for s in path.split('/')) or path in decisions):
            raise ValueError(f'非法或重複的庫內相對路徑：{path!r}')
        deps = op.get('depends_on', [])
        if not isinstance(deps, list) or not all(isinstance(d, str) and d in decisions for d in deps):
            raise ValueError(f'{path} 的依賴未列在它之前')
        if path not in snapshot:
            raise ValueError(f'{path} 未觀察；不能推斷為不存在')
        before, after, current = op['before'], op['after'], snapshot[path]
        if not valid_value(before) or not valid_value(current) or not isinstance(after, str):
            raise ValueError(f'{path} 的值不符合格式；不支援刪除操作')
        decisions[path] = ('already_applied' if current == after else
                           'pending' if current == before else 'conflict')
    return decisions


def self_test() -> None:
    """三個合成場景驗證比較規則；領域身份和操作均由夾具預先宣告。"""
    absent = {'$absent': True}
    fixtures = [
        ('同書第二版', 'books/water/ed2.md', absent, '第二版；例證已核', absent, 'pending'),
        ('標準修訂版', 'standards/example/2025.md', '未登記替代關係', '據釋出方：替代2020版',
         '據釋出方：替代2020版', 'already_applied'),
        ('同名行業報告', 'reports/example.md', '機構甲；年度2024', '機構甲；年度2025',
         '機構乙；年度2025', 'conflict'),
    ]
    for label, path, before, after, seen, expected in fixtures:
        op = {'path': path, 'before': before, 'after': after}
        observed = inspect_plan({'ops': [op]}, {path: seen})
        if observed != {path: expected}:
            raise RuntimeError(f'{label} 自檢失敗：{observed}')
        print(f'PASS {label}: {expected}')
    try:
        inspect_plan({'ops': [{'path': 'missing.md', 'before': absent, 'after': '樣本'}]}, {})
    except ValueError:
        print('PASS 未觀察的路徑不當作缺失')
    else:
        raise RuntimeError('缺少快照路徑卻未被拒絕')


def main(args: list[str]) -> int:
    """退出碼：0 比對無衝突或自檢通過；1 有衝突；2 輸入錯誤；3 自檢失敗。"""
    try:
        if args == ['--self-test']:
            self_test()
            return 0
        if len(args) != 2:
            raise ValueError('用法：check_plan.py --self-test 或 check_plan.py PLAN.json READBACK.json')
        plan, snapshot = [json.loads(Path(p).read_text(encoding='utf-8'), object_pairs_hook=unique)
                          for p in args]
        if not isinstance(plan, dict) or not isinstance(snapshot, dict):
            raise ValueError('輸入必須是兩個 JSON 物件')
        decisions = inspect_plan(plan, snapshot)
        print(json.dumps(decisions, ensure_ascii=False, sort_keys=True))
        return int('conflict' in decisions.values())
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(str(error), file=sys.stderr)
        return 2
    except RuntimeError as error:
        print(str(error), file=sys.stderr)
        return 3


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
