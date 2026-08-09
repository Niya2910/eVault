"""Legal asset domain exceptions."""


class AssetNotFoundError(Exception):
    """Raised when a stored asset does not exist in the metadata repository."""

    def __init__(self, asset_id: str) -> None:
        super().__init__(f"asset not found: {asset_id}")
        self.asset_id = asset_id


class UnsupportedFileTypeError(Exception):
    """Raised when an uploaded file's extension or MIME type is not allowed."""

    def __init__(self, filename: str, mime_type: str) -> None:
        super().__init__(f"unsupported file type: {filename} ({mime_type})")
        self.filename = filename
        self.mime_type = mime_type


class FileTooLargeError(Exception):
    """Raised when an uploaded file exceeds the maximum allowed size."""

    def __init__(self, size: int, max_size: int) -> None:
        super().__init__(f"file too large: {size} bytes exceeds {max_size} bytes")
        self.size = size
        self.max_size = max_size


class EncryptionError(Exception):
    """Raised when AES encryption or decryption fails."""


class StorageError(Exception):
    """Raised when the object storage adapter fails."""


class ForbiddenError(Exception):
    """Raised when a caller tries to access a document they may not read."""

    def __init__(self, message: str = "access denied") -> None:
        super().__init__(message)
        self.message = message
