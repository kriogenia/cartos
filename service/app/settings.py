from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DB_URL: str = "sqlite:///database.db"

    def __hash__(self):
        return hash(self.DB_URL)
