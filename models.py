from typing import List, Optional
from sqlmodel import Field, SQLModel, Column
from sqlalchemy.dialects.postgresql import ARRAY, TEXT
import datetime

class Product(SQLModel, table=True):
    __tablename__ = "products"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    url: str
    price: float
    description: str
    
    # PostgreSQLの配列型(TEXT[])に対応
    images: Optional[List[str]] = Field(default=None, sa_column=Column(ARRAY(TEXT)))

    created_at: datetime.datetime = Field(
        default_factory=datetime.datetime.now, nullable=False
    )
    updated_at: datetime.datetime = Field(
        default_factory=datetime.datetime.now, nullable=False, sa_column_kwargs={"onupdate": datetime.datetime.now}
    )