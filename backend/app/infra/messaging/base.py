from abc import ABC, abstractmethod
from collections.abc import Awaitable
from typing import Callable

from app.application.message_contracts import IngestionMessageV1


class MessagePublisher(ABC):

    @abstractmethod
    async def publish(self, topic: str, message: IngestionMessageV1) -> None:
        ...


class MessageConsumer(ABC):

    @abstractmethod
    async def subscribe(
        self, 
        topic: str, 
        handler: Callable[[IngestionMessageV1], Awaitable[None]]
    ) -> None:
        ...

    @abstractmethod
    async def start_consuming(self) -> None:
        ...

    @abstractmethod
    async def stop_consuming(self) -> None:
        ...
