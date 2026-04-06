from abc import ABC, abstractmethod
from datetime import datetime

class TimeService(ABC):
    @abstractmethod
    def get_current_datetime(self) -> datetime:
        pass

    @abstractmethod
    def format_datetime(self, dt: datetime) -> str:
        pass