from pydantic import BaseModel


class ModelRemovalRequest(BaseModel):
    deployment_name: str
