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


class DocumentBlobMissingError(Exception):
    """Raised when an asset's stored encrypted blob is absent from storage.

    The metadata record exists but the underlying object is gone (for example
    an orphaned row left behind by an interrupted upload or a bucket reset), so
    its content can never be opened.
    """

    def __init__(self, storage_key: str) -> None:
        super().__init__(f"stored document content is unavailable: {storage_key}")
        self.storage_key = storage_key


class ForbiddenError(Exception):
    """Raised when a caller tries to access a document they may not read."""

    def __init__(self, message: str = "access denied") -> None:
        super().__init__(message)
        self.message = message


class InvalidAccessKeyError(Exception):
    """Raised when an access key does not match a stored recipe for the asset."""

    def __init__(self, asset_id: str) -> None:
        super().__init__(f"invalid access key for asset: {asset_id}")
        self.asset_id = asset_id


class AccessKeyLockedOutError(Exception):
    """Raised when too many failed unlock attempts temporarily block a caller."""

    def __init__(self, asset_id: str, retry_after_seconds: float) -> None:
        super().__init__(
            f"too many failed unlock attempts for asset {asset_id}; "
            f"try again in {int(retry_after_seconds)}s"
        )
        self.asset_id = asset_id
        self.retry_after_seconds = retry_after_seconds
