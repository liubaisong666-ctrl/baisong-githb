from abc import ABC, abstractmethod


class LeadSourceProvider(ABC):
    name: str

    @abstractmethod
    def extract(self, *args, **kwargs) -> list[dict]:
        raise NotImplementedError

