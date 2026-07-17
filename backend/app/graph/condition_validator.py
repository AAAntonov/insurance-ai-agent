import re

CONDITION_PATTERN = re.compile(
    r'^state\.[a-zA-Z_][a-zA-Z0-9_]*\s(==|!=|>=|<=|>|<)\s('
    r'"([^"\\]|\\.)*"|[a-zA-Z_][a-zA-Z0-9_]*|\d+(?:\.\d+)?|true|false)\s*$'
)

COMPOUND_PATTERN = re.compile(
    r'^state\.[a-zA-Z_][a-zA-Z0-9_]*\s(==|!=|>=|<=|>|<)\s('
    r'"([^"\\]|\\.)*"|[a-zA-Z_][a-zA-Z0-9_]*|\d+(?:\.\d+)?|true|false)'
    r'(\s(&&|\|\|)\sstate\.[a-zA-Z_][a-zA-Z0-9_]*\s(==|!=|>=|<=|>|<)\s('
    r'"([^"\\]|\\.)*"|[a-zA-Z_][a-zA-Z0-9_]*|\d+(?:\.\d+)?|true|false))*\s*$'
)


def validate_condition_syntax(condition: str) -> tuple[bool, str]:
    """Синтаксическая проверка условия без выполнения кода."""
    if not condition or not condition.strip():
        return True, ""

    normalized = condition.strip()

    forbidden = ["eval(", "exec(", "__", "import ", "lambda ", "compile("]
    lower = normalized.lower()
    for token in forbidden:
        if token in lower:
            return False, f"Запрещённая конструкция в условии: {token.strip()}"

    if CONDITION_PATTERN.match(normalized) or COMPOUND_PATTERN.match(normalized):
        return True, ""

    return False, (
        "Условие должно иметь формат state.field == \"value\" или state.field == true. "
        "Примеры: state.route == \"employee_answer\", state.quality_decision == \"retry\""
    )
