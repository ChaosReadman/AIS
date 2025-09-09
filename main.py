from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List

from scraper import search_and_scrape
from database import get_session, init_db
import crud, models, schemas

app = FastAPI(
    title="AI Item Scraper API",
    description="キーワードを元にWeb上の商品情報を検索・抽出し、データベースに保存するためのAPIサーバーです。",
    version="1.0.0",
)

@app.on_event("startup")
async def on_startup():
    await init_db()

@app.post("/products", response_model=List[schemas.ProductRead], status_code=201, summary="キーワードで商品を検索しDBに追加")
async def create_products_from_keyword(
    keyword_input: schemas.KeywordInput, 
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_session)
):
    """
    キーワードで商品を検索し、スクレイピングしてデータベースに追加します。
    スクレイピングはバックグラウンドで実行されます。
    """
    product_list = await search_and_scrape(keyword_input.keyword)
    if not product_list:
        raise HTTPException(status_code=404, detail="Could not find product information")

    added_products = []
    for product_data in product_list:
        product_schema = schemas.ProductCreate(**product_data)
        db_product = await crud.create_product(db=db, product=product_schema)
        added_products.append(db_product)
    
    return added_products

@app.get("/products", response_model=List[schemas.ProductRead], summary="商品一覧を取得")
async def read_products(name: str = None, skip: int = 0, limit: int = 100, db: AsyncSession = Depends(get_session)):
    """
    登録されている商品を取得します。
    - **name**: 商品名で部分一致検索
    """
    if name:
        products = await crud.get_products_by_name(db, name=name, skip=skip, limit=limit)
    else:
        products = await crud.get_products(db, skip=skip, limit=limit)
    return products

@app.get("/products/{product_id}", response_model=schemas.ProductRead, summary="特定の商品を取得")
async def read_product(product_id: int, db: AsyncSession = Depends(get_session)):
    db_product = await crud.get_product(db, product_id=product_id)
    if db_product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return db_product

@app.delete("/products/{product_id}", status_code=204, summary="商品を削除")
async def delete_product(product_id: int, db: AsyncSession = Depends(get_session)):
    db_product = await crud.get_product(db, product_id=product_id)
    if db_product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    await crud.delete_product(db, product_id=product_id)
    return {"ok": True}

# サーバーの起動
# uvicorn main:app --reload