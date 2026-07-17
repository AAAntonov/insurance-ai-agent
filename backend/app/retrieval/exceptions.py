"""Исключения Retrieval / индексации."""


class RetrievalError(Exception):
    error_type: str = "retrieval_error"

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class IndexNotFoundError(RetrievalError):
    error_type = "index_not_found"


class IndexCorruptedError(RetrievalError):
    error_type = "index_corrupted"


class DocumentNotFoundError(RetrievalError):
    error_type = "document_not_found"


class DocumentFileMissingError(RetrievalError):
    error_type = "document_file_missing"


class UnsupportedFileFormatError(RetrievalError):
    error_type = "unsupported_format"


class PdfNoTextError(RetrievalError):
    error_type = "pdf_no_text"


class EmbeddingsUnavailableError(RetrievalError):
    error_type = "embeddings_unavailable"


class RetrievalTimeoutError(RetrievalError):
    error_type = "timeout"


class UnknownInsuranceTypeError(RetrievalError):
    error_type = "unknown_insurance_type"


class RetrievalAgentDisabledError(RetrievalError):
    error_type = "agent_disabled"


class EmptyQuestionError(RetrievalError):
    error_type = "empty_question"


class InvalidMetadataError(RetrievalError):
    error_type = "invalid_metadata"


class IndexWriteError(RetrievalError):
    error_type = "index_write_error"


class InvalidRouteError(RetrievalError):
    error_type = "invalid_route"
