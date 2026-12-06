class BackupError(Exception):
    """Base class for problems obtaining or reading a backup."""


class BackupNotFoundError(BackupError):
    """The backup file does not exist."""


class InvalidBackupError(BackupError):
    """The file is not a readable Bluecoins database."""


class BackupUnavailableError(BackupError):
    """The backup source cannot be reached or is misconfigured (e.g. Google Drive)."""
