from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

from cartos.domain.classification import ClassificationRules


class Settings(BaseSettings):
    """Runtime configuration, read from environment variables prefixed with CARTOS_."""

    model_config = SettingsConfigDict(env_prefix="CARTOS_", env_file=".env", extra="ignore")

    # Bluecoins backup: a local file, or Google Drive (docs/features/drive-sync.md).
    backup_source: Literal["local", "drive"] = "local"
    backup_path: Path = Path("../sync/bluecoins.fydb")
    drive_folder_id: str = ""
    drive_file_name: str = "bluecoins.fydb"
    drive_credentials_path: Path = Path("../data/drive-service-account.json")
    drive_cache_dir: Path = Path("../data/drive")
    # Drive file the app database is copied to after each change (empty: no backup).
    drive_db_backup_file_id: str = ""
    app_db_path: Path = Path("../data/cartos.db")
    cors_origins: list[str] = ["http://localhost:5173"]

    # Accounts of kind Investments that are treasury positions (Letras/Bonos), not market funds.
    treasury_accounts: list[str] = ["Banco de España"]

    # Meaning of Bluecoins categories and labels (see docs/plan/01-bluecoins-data-model.md).
    category_unrealized_gain: str = "Unrealized Gain"
    category_unrealized_loss: str = "Unrealized Loss"
    category_fee: str = "Fees"
    category_saveback: str = "Saveback"
    category_investment_return: str = "Investment Return"
    category_mortgage_interest: str = "Mortgage"
    category_tax: str = "Taxes"
    category_insurance: str = "Insurance"
    label_own_contribution: str = "own-contribution"

    def classification_rules(self) -> ClassificationRules:
        return ClassificationRules(
            unrealized_gain=self.category_unrealized_gain,
            unrealized_loss=self.category_unrealized_loss,
            fee=self.category_fee,
            saveback=self.category_saveback,
            investment_return=self.category_investment_return,
            mortgage_interest=self.category_mortgage_interest,
            tax=self.category_tax,
            insurance=self.category_insurance,
            own_contribution_label=self.label_own_contribution,
        )


def get_settings() -> Settings:
    return Settings()
