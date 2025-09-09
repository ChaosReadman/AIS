# db.py
import psycopg2
from psycopg2.extras import RealDictCursor
import config

def get_db_connection():
    """データベースへの接続を確立し、コネクションオブジェクトを返す"""
    try:
        conn = psycopg2.connect(
            host=config.DB_HOST,
            port=config.DB_PORT,
            dbname=config.DB_NAME,
            user=config.DB_USER,
            password=config.DB_PASSWORD
        )
        return conn
    except psycopg2.OperationalError as e:
        print(f"Error: Could not connect to the database. {e}")
        return None

def init_db():
    """データベースを初期化する。productsテーブルがなければ作成し、必要なカラムがなければ追加する。"""
    conn = get_db_connection()
    if not conn:
        print("Database initialization failed: Could not connect.")
        return

    try:
        with conn.cursor() as cur:
            # 1. productsテーブルが存在するかチェック
            cur.execute("SELECT to_regclass('public.products');")
            table_exists = cur.fetchone()[0]

            if not table_exists:
                # テーブルが存在しない場合、新しく作成する
                print("Creating 'products' table...")
                cur.execute("""
                    CREATE TABLE products (
                        id SERIAL PRIMARY KEY,
                        name VARCHAR(255) NOT NULL,
                        url TEXT,
                        price NUMERIC(10, 2),
                        description TEXT,
                        images TEXT[],
                        created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                    );
                """)
                print("'products' table created successfully.")
            else:
                # テーブルが存在する場合、カラムの存在をチェック
                print("'products' table already exists. Checking for missing columns...")
                
                cur.execute("""
                    SELECT column_name
                    FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = 'products';
                """)
                existing_columns = [row[0] for row in cur.fetchall()]

                # 2. 必須カラムの定義
                required_columns = [
                    {'name': 'images', 'type': 'TEXT[]'},
                    {'name': 'updated_at', 'type': 'TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP'}
                ]

                # 3. 存在しないカラムを追加
                for column in required_columns:
                    if column['name'] not in existing_columns:
                        print(f"Adding '{column['name']}' column to 'products' table...")
                        cur.execute(f"ALTER TABLE products ADD COLUMN {column['name']} {column['type']};")
                        print(f"'{column['name']}' column added successfully.")
                    else:
                        print(f"'{column['name']}' column already exists.")

            # 4. updated_atを自動更新するトリガーと関数を作成
            print("Creating or replacing 'update_updated_at_column' function and trigger...")
            cur.execute("""
                CREATE OR REPLACE FUNCTION update_updated_at_column()
                RETURNS TRIGGER AS $$
                BEGIN
                   NEW.updated_at = NOW(); 
                   RETURN NEW;
                END;
                $$ language 'plpgsql';
            """)
            # 既存のトリガーを安全に削除してから再作成
            cur.execute("""
                DROP TRIGGER IF EXISTS update_products_updated_at ON products;
                CREATE TRIGGER update_products_updated_at
                BEFORE UPDATE ON products
                FOR EACH ROW
                EXECUTE FUNCTION update_updated_at_column();
            """)
            print("Function and trigger for 'updated_at' are up to date.")
            conn.commit()
    except (Exception, psycopg2.DatabaseError) as error:
        print(f"Database initialization error: {error}")
        conn.rollback()
    finally:
        if conn is not None:
            conn.close()

def execute_db(query, params=None):
    """INSERT, UPDATE, DELETEなどのデータ変更クエリを実行する"""
    conn = get_db_connection()
    if not conn:
        return 0

    rows_affected = 0
    try:
        with conn.cursor() as cur:
            cur.execute(query, params)
            rows_affected = cur.rowcount
            conn.commit()
    except (Exception, psycopg2.DatabaseError) as error:
        print(f"Database execute error: {error}")
        conn.rollback()
    finally:
        if conn is not None:
            conn.close()
    return rows_affected

def insert_product(product_data):
    """商品情報をデータベースに挿入する"""
    sql = """
        INSERT INTO products (name, url, price, description, images)
        VALUES (%(name)s, %(url)s, %(price)s, %(description)s, %(images)s)
        RETURNING id;
    """
    conn = get_db_connection()
    if not conn:
        return None
        
    product_id = None
    try:
        with conn.cursor() as cur:
            cur.execute(sql, product_data)
            product_id = cur.fetchone()[0]
            conn.commit()
    except (Exception, psycopg2.DatabaseError) as error:
        print(error)
        conn.rollback()
    finally:
        if conn is not None:
            conn.close()
    return product_id

def query_db(query, params=None):
    """データベースに対してクエリを実行し、結果を辞書のリストとして返す"""
    conn = get_db_connection()
    if not conn:
        return []

    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(query, params)
            results = cur.fetchall()
        return results
    except (Exception, psycopg2.DatabaseError) as error:
        print(f"Database query error: {error}")
        return []
    finally:
        if conn is not None:
            conn.close()