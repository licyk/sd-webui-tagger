"""Python 软件包依赖声明解析器

基于 PEP 508 规范实现依赖声明解析, 并提供 requirements 文件的解析与标准化功能.

参考:
    - https://peps.python.org/pep-0508/
    - https://peps.python.org/pep-0440/
"""

import re
from pathlib import Path
from typing import Any

from ..config import (
    LOGGER_COLOR,
    LOGGER_LEVEL,
    LOGGER_NAME,
)
from ..logger import get_logger
from .py_ver_cmp import PyWhlVersionComparison
from .py_whl_parse import (
    MarkerField,
    ParsedPyWhlRequirement,
    RequirementParser,
    get_parse_bindings,
)

logger = get_logger(
    name=LOGGER_NAME,
    level=LOGGER_LEVEL,
    color=LOGGER_COLOR,
)


def parse_requirement(
    text: str,
    bindings: dict[str, str],
) -> ParsedPyWhlRequirement:
    """解析 PEP 508 依赖声明

    Args:
        text (str):
            依赖声明文本
        bindings (dict[str, str]):
            PEP 508 环境变量绑定字典

    Returns:
        ParsedPyWhlRequirement: 解析结果元组
    """
    parser = RequirementParser(text, bindings)
    return parser.parse()


STRING_MARKER_FIELDS = frozenset(
    {
        "os_name",
        "sys_platform",
        "platform_machine",
        "platform_python_implementation",
        "platform_system",
        "implementation_name",
        # 规范把 platform_version 归为 Version | String, pip 则一律按 String 处理: 在 Windows
        # 上它的值形如 "10.0.26300", 按版本比较会把 platform_version >= "10" 判成 False.
        # 本地求值现在决定是否安装依赖, 因此与 pip 保持一致.
        "platform_version",
    }
)
"""PEP 508 中类型为 ``String`` 的 marker 字段"""


def _marker_field_name(
    marker: tuple,
) -> str | None:
    """找出比较表达式中被比较的 marker 字段名

    两侧都是字面量时返回 ``None``, 按字面量比较处理.

    Args:
        marker (tuple):
            ``(操作符, 左操作数, 右操作数)`` 形式的比较表达式

    Returns:
        str | None: 字段名, 没有字段引用时返回 ``None``
    """
    for operand in (marker[1], marker[2]):
        if isinstance(operand, MarkerField):
            return operand.name
    return None


def _compare_strings(
    left: str,
    op: str,
    right: str,
) -> bool:
    """按 PEP 508 的 ``String`` 字段规则比较 (区分大小写, 不做任何规范化)

    PEP 508 对 ``String`` 字段的建议:

    - ``==`` / ``!=`` / ``in`` / ``not in`` 按 Python 字符串语义
    - ``~=`` / ``===`` 视为等价于 ``==``
    - ``>=`` / ``<=`` 视为等价于 ``==``
    - ``>`` / ``<`` 恒为 ``False``

    ``~=`` 在 pip 中会以 ``UndefinedComparison`` 失败, 而规范允许按 ``==`` 处理; 本地求值现在
    决定是否安装依赖, 因此沿用规范的宽松解释, 不因一个罕见的写法中断启动.

    Args:
        left (str):
            左操作数
        op (str):
            比较操作符
        right (str):
            右操作数

    Returns:
        bool: 比较结果
    """
    if op == "==":
        return left == right
    if op == "!=":
        return left != right
    if op == "in":
        return left in right
    if op == "not in":
        return left not in right
    if op in ("~=", "===", ">=", "<="):
        return left == right
    return False


def _compare_versions_by_marker(
    left: str,
    op: str,
    right: str,
) -> bool | None:
    """按 PEP 440 语义比较 marker 中的版本号

    任一侧无法解析为版本号时返回 ``None``, 由调用方回退到字符串规则.
    通配符 (``== "3.11.*"``) 只在 ``==`` / ``!=`` 中有意义, 其余有序比较恒为 ``False``.

    Args:
        left (str):
            左操作数
        op (str):
            比较操作符
        right (str):
            右操作数

    Returns:
        bool | None: 比较结果, 无法按版本比较时为 ``None``
    """
    if op == "===":
        return left == right

    # 本地构建的 CPython 的 python_full_version 形如 "3.11.15+", 补全为合法版本号
    candidate = f"{left}local" if left.endswith("+") else left
    cmp = PyWhlVersionComparison(candidate)
    try:
        cmp.parse_version(candidate)
        cmp.parse_version(right)
    except ValueError:
        return None

    wildcard = right.endswith(".*")

    if op == "==":
        return cmp.version_match(right, candidate)
    if op == "!=":
        return not cmp.version_match(right, candidate)
    if wildcard:
        # 通配符不是有序比较的有效操作数
        return False
    if op == "~=":
        try:
            return cmp.compatible_version_matcher(right)(candidate)
        except ValueError:
            return None
    if op == ">=":
        return cmp.compare_versions(candidate, right, ignore_local=True) >= 0
    if op == "<=":
        return cmp.compare_versions(candidate, right, ignore_local=True) <= 0
    if op == ">":
        return cmp.exclusive_gt(candidate, right)
    if op == "<":
        return cmp.exclusive_lt(candidate, right)
    return None


def _compare_marker_values(
    marker: tuple,
) -> bool:
    """按 marker 字段类型比较比较表达式两侧的值

    Args:
        marker (tuple):
            ``(操作符, 左操作数, 右操作数)`` 形式的比较表达式

    Returns:
        bool: 比较结果
    """
    op = marker[0]
    left = str(marker[1])
    right = str(marker[2])
    field = _marker_field_name(marker)

    if field in STRING_MARKER_FIELDS:
        return _compare_strings(left, op, right)

    if field == "extra":
        # PEP 685: extra 名比较前规范化
        normalized_left = re.sub(r"[-_.]+", "-", left).lower()
        normalized_right = re.sub(r"[-_.]+", "-", right).lower()
        return _compare_strings(normalized_left, op, normalized_right)

    if op in ("in", "not in"):
        return _compare_strings(left, op, right)

    # Version 与 Version | String 字段: 两侧都能解析为版本号时按 PEP 440 比较, 否则回退到
    # 字符串规则. 规范明确要求 Version | String 字段不应无条件按 String 处理, 否则在按版本
    # 比较才有意义的平台上 (如 macOS 的 platform_release) 会给出错误结论.
    version_result = _compare_versions_by_marker(left, op, right)
    if version_result is not None:
        return version_result
    return _compare_strings(left, op, right)


def evaluate_marker(
    marker: Any,
) -> bool:
    """评估 PEP 508 marker 表达式, 判断当前环境是否符合要求

    PEP 508 规则:
    - ``String`` 字段 (``platform_system`` 等) 区分大小写, ``>`` / ``<`` 恒为 ``False``,
      ``>=`` / ``<=`` / ``~=`` / ``===`` 等价于 ``==``
    - ``Version`` 与 ``Version | String`` 字段 (``python_version`` 等) 使用 PEP 440 语义,
      无法解析为版本号时回退到字符串规则
    - ``in`` / ``not in`` 使用字符串包含语义
    - ``and`` / ``or`` 使用逻辑运算

    Args:
        marker (Any):
            marker 表达式 (嵌套元组结构)

    Returns:
        bool: 评估结果
    """
    if marker is None:
        return True

    if not isinstance(marker, tuple):
        return False

    op = marker[0]

    # 逻辑运算
    if op in ("and", "or"):
        left = evaluate_marker(marker[1])
        right = evaluate_marker(marker[2])
        return (left and right) if op == "and" else (left or right)

    return _compare_marker_values(marker)


def parse_requirement_to_list(
    text: str,
) -> list[str]:
    """解析依赖声明并返回依赖列表

    将单个 PEP 508 依赖声明解析为标准化的依赖列表.
    如果声明包含多个版本约束, 每个约束会生成一个独立的依赖项.

    使用示例:
        ```python
        parse_requirement_to_list("protobuf<5,>=4.25.3")
        # ["protobuf<5", "protobuf>=4.25.3"]
        ```

    Args:
        text (str):
            依赖声明字符串

    Returns:
        list[str]: 解析后的依赖声明列表
    """
    try:
        bindings = get_parse_bindings()
        name, _, version_specs, marker = parse_requirement(text, bindings)
    except Exception as e:
        logger.debug("解析失败: %s", e)
        return []

    if not evaluate_marker(marker):
        return []

    dependencies: list[str] = []

    if isinstance(version_specs, str):
        dependencies.append(name)
    else:
        if version_specs:
            for op, version in version_specs:
                dependencies.append(f"{name}{op}{version}")
        else:
            dependencies.append(name)

    return dependencies


def read_packages_from_requirements_file(
    file_path: str | Path,
) -> list[str]:
    """从 requirements.txt 文件中读取 Python 软件包版本声明列表

    Args:
        file_path (str | Path):
            requirements.txt 文件路径

    Returns:
        list[str]: 从文件中读取的 Python 软件包声明列表
    """
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return f.readlines()
    except Exception as e:
        logger.warning("打开 %s 时出现错误: %s\n请检查文件是否出现损坏", file_path, e)
        return []
