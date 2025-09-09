# app.py
from flask import Flask, request, jsonify
from scraper import search_and_scrape
from db import insert_product, query_db, init_db, execute_db
import psycopg2

app = Flask(__name__)

@app.route('/products', methods=['POST'])
def add_product():
    """
    POSTリクエストからキーワードを受け取り、Webスクレイピングを実行し、
    結果をデータベースに保存する。
    """
    data = request.get_json()
    if not data or 'keyword' not in data:
        return jsonify({"error": "Missing 'keyword' in request body"}), 400

    keyword = data['keyword']

    try:
        # Webスクレイピングを実行
        product_list = search_and_scrape(keyword)
        if not product_list:
            return jsonify({"error": "Could not find product information"}), 404

        # データベースに保存
        added_products = []
        for product_info in product_list:
            product_id = insert_product(product_info)
            if product_id:
                added_products.append({"id": product_id, "name": product_info['name'], "images": product_info.get('images', [])})
        
        if added_products:
            return jsonify({"message": f"{len(added_products)} products added successfully", "products": added_products}), 201
        else:
            return jsonify({"error": "Failed to add any product to the database"}), 500

    except Exception as e:
        app.logger.error(f"An error occurred: {e}")
        return jsonify({"error": "An internal server error occurred"}), 500
@app.route('/products', methods=['GET'])
def get_products():
    """
    商品情報を取得する。クエリパラメータによってフィルタリング可能。
    - /products: 全件取得
    - /products?name=...: 名前で部分一致検索
    """
    name_query = request.args.get('name')

    if name_query:
        # name指定での取得 (部分一致)
        sql = "SELECT * FROM products WHERE name ILIKE %s;"
        params = (f'%{name_query}%',)
    else:
        # 全件取得
        sql = "SELECT * FROM products ORDER BY id;"
        params = None
    
    products = query_db(sql, params)
    return jsonify(products)

@app.route('/products/<int:product_id>', methods=['GET'])
def get_product_by_id(product_id):
    """ID指定で商品情報を取得する"""
    sql = "SELECT * FROM products WHERE id = %s;"
    product = query_db(sql, (product_id,))
    if product:
        return jsonify(product[0])
    else:
        return jsonify({"error": "Product not found"}), 404

@app.route('/products/<int:product_id>', methods=['DELETE'])
def delete_product(product_id):
    """ID指定で商品情報を削除する"""
    # 最初に存在確認
    if not query_db("SELECT id FROM products WHERE id = %s;", (product_id,)):
        return jsonify({"error": "Product not found"}), 404

    try:
        # 削除実行
        rows_affected = execute_db("DELETE FROM products WHERE id = %s;", (product_id,))
        if rows_affected > 0:
            return jsonify({"message": "Product deleted successfully"}), 200
        else:
            # 基本的にここには到達しないはず（事前の存在確認のため）
            return jsonify({"error": "Product not found during deletion"}), 404
    except Exception as e:
        app.logger.error(f"Error deleting product: {e}")
        return jsonify({"error": "Failed to delete product"}), 500

if __name__ == '__main__':
    # アプリケーション起動時にデータベースを初期化
    init_db()
    app.run(debug=True, host='0.0.0.0', port=5000)