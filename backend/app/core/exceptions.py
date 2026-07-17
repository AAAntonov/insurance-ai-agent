"""Исключения конфигурационного слоя."""


class ConfigError(Exception):
    """Базовая ошибка конфигурации."""


class ConfigFileNotFoundError(ConfigError):
    def __init__(self, path: str) -> None:
        self.path = path
        super().__init__(f"Конфигурационный файл не найден: {path}")


class InvalidYamlError(ConfigError):
    def __init__(self, path: str, detail: str) -> None:
        self.path = path
        self.detail = detail
        super().__init__(f"Некорректный YAML в файле {path}: {detail}")


class UnknownModelError(ConfigError):
    def __init__(self, model_id: str, context: str = "") -> None:
        self.model_id = model_id
        suffix = f" ({context})" if context else ""
        super().__init__(f"Неизвестная модель: {model_id}{suffix}")


class UnknownInsuranceTypeError(ConfigError):
    def __init__(self, type_id: str, context: str = "") -> None:
        self.type_id = type_id
        suffix = f" ({context})" if context else ""
        super().__init__(f"Неизвестный вид страхования: {type_id}{suffix}")


class DuplicateIdError(ConfigError):
    def __init__(self, entity: str, duplicate_id: str) -> None:
        self.entity = entity
        self.duplicate_id = duplicate_id
        super().__init__(f"Дублирующийся идентификатор '{duplicate_id}' в {entity}")
