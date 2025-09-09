# scraper.py
from bs4 import BeautifulSoup
import config  # config.pyをインポート
from urllib.parse import quote_plus
import time
import re
import asyncio

# Selenium関連のライブラリをインポート
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
# WebDriverWait関連のライブラリをインポート
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

def setup_driver():
    """Selenium WebDriverをセットアップする"""
    options = Options()
    options.add_argument('--headless')  # ブラウザのUIを表示しないヘッドレスモード
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36")
    # 日本語のページをリクエストするためのヘッダーを追加
    options.add_argument('accept-language=ja-JP,ja;q=0.9,en-US;q=0.8,en;q=0.7')
    
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)
    return driver

async def search_and_scrape(keyword):
    """
    指定されたキーワードでAmazon.co.jpを検索し、最初に見つかった商品の情報をスクレイピングする。
    """
    print(f"Searching Amazon for: {keyword}")

    # キーワードをURLエンコード
    encoded_keyword = quote_plus(keyword)
    # URLに言語パラメータを追加して日本語表示を強制する
    search_url = f"https://www.amazon.co.jp/s?k={encoded_keyword}&language=ja_JP"

    driver = setup_driver()
    loop = asyncio.get_event_loop()
    try:
        # Seleniumでページを取得
        await loop.run_in_executor(None, driver.get, search_url)
        
        # 検索結果が表示されるまで最大10秒待機
        wait = WebDriverWait(driver, 10)
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, 'div[data-component-type="s-search-result"]')))

        # --- デバッグ用: 取得したHTMLをファイルに保存 ---
        with open("latest_page.html", "w", encoding="utf-8") as f:
            f.write(driver.page_source)
        print("Saved current page to latest_page.html for debugging.")

        soup = BeautifulSoup(driver.page_source, 'html.parser')

        # 検索結果のリストを取得（上位10件まで）
        results = soup.select('div[data-component-type="s-search-result"]')[:10]

        if not results:
            print("No product found on the page.")
            return None

        scraped_products = []
        for result in results:
            # --- 商品名とURLの取得 ---
            name_element = result.select_one('h2 .a-text-normal')
            url_element = result.select_one('h2 > a.s-underline-text')

            if name_element and url_element:
                name = name_element.text.strip()
                # アフィリエイトタグを付与
                base_url = "https://www.amazon.co.jp" + url_element['href'].split('?')[0]
                # configにASSOCIATE_IDが設定されている場合のみタグを付与
                if hasattr(config, 'AMAZON_ASSOCIATE_ID') and config.AMAZON_ASSOCIATE_ID:
                    url = f"{base_url}?tag={config.AMAZON_ASSOCIATE_ID}"
                else:
                    url = base_url
            elif result.select_one('h2[aria-label]'): # スポンサープロダクト（広告）枠の場合
                name = result.select_one('h2')['aria-label'].replace('Sponsored Ad - ', '').strip()
                url_element = result.select_one('a.s-no-outline')
                # アフィリエイトタグを付与
                base_url = "https://www.amazon.co.jp" + url_element['href'] if url_element else "URL不明"
                url = base_url.split('?')[0] if base_url != "URL不明" else "URL不明"
                if url != "URL不明" and hasattr(config, 'AMAZON_ASSOCIATE_ID') and config.AMAZON_ASSOCIATE_ID:
                    url = f"{url}?tag={config.AMAZON_ASSOCIATE_ID}"
            else:
                name = "名前不明"
                url = "URL不明"

            # --- 価格の取得 ---        
            price_element = result.select_one('span.a-offscreen')
            price = 0.0        
            if price_element:
                price_str = price_element.text.strip().replace(',', '')
                # 数字以外の文字を削除
                price_str = re.sub(r'\D', '', price_str)
                if price_str and price_str.isdigit():
                    price = float(price_str)

            # --- 商品説明の取得 ---
            description = "商品説明なし"
            images = []
            if url != "URL不明":
                try:
                    # 新しいタブで商品ページを開く
                    await loop.run_in_executor(None, lambda: driver.execute_script("window.open(arguments[0], '_blank');", url))
                    driver.switch_to.window(driver.window_handles[1]) # 新しいタブに切り替え
                    
                    wait = WebDriverWait(driver, 10)
                    # 商品説明の要素が表示されるまで待機
                    wait.until(EC.any_of(
                        EC.presence_of_element_located((By.CSS_SELECTOR, '#productDescription')),
                        EC.presence_of_element_located((By.CSS_SELECTOR, '#imageBlock_feature_div'))
                    ))
                    # ページソースを再取得してBeautifulSoupで解析
                    product_soup = BeautifulSoup(driver.page_source, 'html.parser')
                    
                    # 商品説明
                    description_element = product_soup.select_one('#productDescription')
                    description = description_element.text.strip() if description_element else "商品説明なし"
                    
                    # --- 画像URLの取得と選別ロジック ---
                    image_candidates = []
                    # 複数のセレクタパターンで画像要素をすべて取得
                    image_elements = product_soup.select(
                        '#altImages img, #imageBlock_feature_div img, #main-image-container img'
                    )

                    def score_image(url):
                        """画像URLをスコアリングして、最も商品画像らしいものを判断する"""
                        score = 0
                        # 1. 高解像度の指定があるか？
                        size_match = re.search(r'\._SL(\d+)_', url)
                        if size_match:
                            score += int(size_match.group(1)) # 解像度が高いほど高スコア
                        
                        # 2. URLにキーワードが含まれているか？
                        if 'main' in url or 'large' in url:
                            score += 500 # 'main'や'large'は重要
                        if 'prod' in url:
                            score += 200

                        # 3. 不要なキーワード（アイコンなど）が含まれているか？
                        if 'icon' in url or 'sprite' in url or 'transp' in url or 'spinner' in url:
                            score -= 1000 # アイコンなどは大幅に減点

                        return score

                    for img in image_elements:
                        if img.has_attr('src'):
                            src = img['src']
                            # データURIスキームや短いURLは除外
                            if src.startswith('data:image') or len(src) < 50:
                                continue
                            image_candidates.append({'url': src, 'score': score_image(src)})
                    
                    # スコアの高い順にソートし、上位3件のURLを取得
                    sorted_images = sorted(image_candidates, key=lambda x: x['score'], reverse=True)
                    images = [re.sub(r'\._(AC|SX|SY|SL)\w+_\.', '.', item['url']) for item in sorted_images[:3]]
                except Exception as e:
                    print(f"    - Description not found for {name}: {e}")
                    description = "商品説明の取得に失敗" # タイムアウトなどの場合
                finally:
                    # タブを閉じて元のタブに戻る
                    driver.close()
                    driver.switch_to.window(driver.window_handles[0])

            # 取得した情報を辞書にまとめる
            product_info = {
                "name": name,
                "url": url,
                "price": price,
                "description": description,
                "images": images
            }
            scraped_products.append(product_info)
            print(f"Scraped: {name}")

        print(f"\nScraping successful: {len(scraped_products)} products found.")
        return scraped_products

    except Exception as e:
        print(f"An error occurred during scraping: {e}")
        # エラー発生時にスクリーンショットを保存してデバッグしやすくする
        driver.save_screenshot('error_screenshot.png')
        print("Saved screenshot to error_screenshot.png")
        return None
    finally:
        driver.quit()