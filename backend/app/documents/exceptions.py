class DocumentError(Exception):
    error_type: str = "document_error"

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class DocumentNotFoundError(DocumentError):
    error_type = "document_not_found"


class InvalidFileError(DocumentError):
    error_type = "invalid_file"


class PathTraversalError(DocumentError):
    error_type = "path_traversal"


class FileTooLargeError(DocumentError):
    error_type = "file_too_large"
