from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str = "smartprice-engine"
    database: str = "unknown"

