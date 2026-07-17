class StorageError(Exception):
    """Базовая ошибка хранилища."""


class CorruptedJsonError(StorageError):
    def __init__(self, path: str, detail: str) -> None:
        self.path = path
        self.detail = detail
        super().__init__(f"Повреждённый JSON в {path}: {detail}")


class ConcurrentWriteError(StorageError):
    def __init__(self, path: str) -> None:
        self.path = path
        super().__init__(f"Конфликт записи: не удалось получить блокировку для {path}")
