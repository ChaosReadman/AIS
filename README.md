# AI Item Scraper (AIS)

## 概要

キーワードを元にAmazonの商品情報を検索・抽出し、データベースに保存するためのAPIサーバーです。
FastAPI, SQLModel, Alembic を使用しています。

## 機能

- **商品情報の追加**: `POST /products` にキーワード (`{"keyword": "..."}`) を送ると、Webを検索・スクレイピングし、商品情報をDBに保存します。
- **商品情報の取得**:
  - `GET /products`: 登録されている全商品を取得します。
  - `GET /products?name=<name>`: 商品名で部分一致検索を行います。
  - `GET /products/<id>`: 指定したIDの商品を取得します。
- **商品情報の削除**: `DELETE /products/<id>` で指定したIDの商品を削除します。

## セットアップと実行

1.  **設定ファイルの作成**: `config.py.example` を `config.py` としてコピーし、ご自身のデータベース接続情報を入力します。
    
    ```python
    # config.py
    DB_HOST = "localhost"
    DB_PORT = "5432"
    DB_NAME = "AIS"
    DB_USER = "postgres"
    DB_PASSWORD = "your_password"
    AMAZON_ASSOCIATE_ID = "your_associate_id-22" # オプショナル
    ```

2.  **依存ライブラリのインストール**:
    ```bash
    pip install -r requirements.txt
    ```
    
3.  **データベースのマイグレーション**:
    Alembicを使用してデータベースのテーブルを作成・更新します。
    
    - **初めてテーブルを作成する場合、またはモデルに変更があった場合:**
      ```bash
      # マイグレーションファイルを自動生成
      alembic revision --autogenerate -m "Initial migration or descriptive message"
      
      # データベースにマイグレーションを適用
      alembic upgrade head
      ```

4.  **アプリケーションの実行**:
    Uvicornサーバーを起動します。
    ```bash
    uvicorn main:app --reload --host 0.0.0.0 --port 5000
    ```

5.  **APIドキュメント**:
    サーバー起動後、以下のURLにアクセスすると、Swagger UIでAPIの仕様を確認し、直接テストすることができます。
    - `http://127.0.0.1:5000/docs`

## データベーススキーマ

データベースのテーブル構造は `models.py` の `Product` モデルで定義されています。
テーブルの作成や変更は **Alembic** によって管理されます。

- **`models.py`**:
  - `id`: `Integer`, 主キー
  - `name`: `String`, インデックス付き
  - `url`: `String`
  - `price`: `Float`
  - `description`: `String`
  - `images`: `ARRAY(TEXT)`, 画像URLのリスト
  - `created_at`: `DateTime`, 作成日時
  - `updated_at`: `DateTime`, 更新日時 (自動更新)
