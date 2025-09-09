from pydantic import BaseModel
from typing import List, Optional

class KeywordInput(BaseModel):
    keyword: str

class ProductBase(BaseModel):
    name: str
    url: str
    price: float
    description: str
    images: Optional[List[str]] = None

class ProductCreate(ProductBase):
    pass

class ProductRead(ProductBase):
    id: int

    class Config:
        orm_mode = True