from sqlmodel import select, Session
from sqlalchemy.ext.asyncio import AsyncSession
from models import Product
import schemas

async def get_product(db: AsyncSession, product_id: int):
    result = await db.execute(select(Product).where(Product.id == product_id))
    return result.scalar_one_or_none()

async def get_products_by_name(db: AsyncSession, name: str, skip: int = 0, limit: int = 100):
    result = await db.execute(select(Product).where(Product.name.ilike(f"%{name}%")).offset(skip).limit(limit))
    return result.scalars().all()

async def get_products(db: AsyncSession, skip: int = 0, limit: int = 100):
    result = await db.execute(select(Product).offset(skip).limit(limit))
    return result.scalars().all()

async def create_product(db: AsyncSession, product: schemas.ProductCreate):
    db_product = Product.from_orm(product)
    db.add(db_product)
    await db.commit()
    await db.refresh(db_product)
    return db_product

async def delete_product(db: AsyncSession, product_id: int):
    db_product = await get_product(db, product_id)
    if db_product:
        await db.delete(db_product)
        await db.commit()
    return db_product