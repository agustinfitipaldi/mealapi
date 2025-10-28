#!/usr/bin/env python3
"""
UCSB NetNutrition Scraper - Proof of Concept

Tests if we can scrape menu and nutrition data directly from the NetNutrition site
without relying on PDFs.
"""

import requests
from bs4 import BeautifulSoup
import json
import sys
import re


class NetNutritionScraper:
    """Scraper for UCSB NetNutrition website"""

    BASE_URL = "https://nutrition.info.dining.ucsb.edu/NetNutrition/1"

    def __init__(self):
        """Initialize scraper with a persistent session"""
        self.session = requests.Session()

        # Standard browser headers to avoid looking like a bot
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36',
            'Accept': '*/*',
            'Accept-Language': 'en-US,en;q=0.9',
            'X-Requested-With': 'XMLHttpRequest',
        })

    def establish_session(self):
        """
        Visit the main page to establish session cookies.
        Returns True if successful.
        """
        print("Establishing session...")
        try:
            response = self.session.get(self.BASE_URL)
            response.raise_for_status()
            print(f"✓ Session established (status {response.status_code})")
            print(f"  Cookies: {list(self.session.cookies.keys())}")
            return True
        except requests.RequestException as e:
            print(f"✗ Failed to establish session: {e}")
            return False

    def select_unit(self, unit_oid):
        """
        Navigate to a unit (dining hall).
        This is required before accessing child units or menus.

        Args:
            unit_oid: The unit ID (e.g., "3" for a dining hall)

        Returns:
            True if successful
        """
        print(f"Selecting unit (unitOid={unit_oid})...")

        url = f"{self.BASE_URL}/Unit/SelectUnitFromUnitsList"
        data = {'unitOid': unit_oid}
        headers = {
            'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
        }

        try:
            response = self.session.post(url, data=data, headers=headers)
            response.raise_for_status()
            print(f"✓ Unit selected")
            return True
        except requests.RequestException as e:
            print(f"✗ Failed to select unit: {e}")
            return False

    def select_child_unit(self, unit_oid):
        """
        Navigate to a child unit (e.g., "Daily Menu" within a dining hall).
        Must be called after select_unit().

        Args:
            unit_oid: The child unit ID (e.g., "4" for daily menu)

        Returns:
            Response JSON if successful (contains menu list HTML), None otherwise
        """
        print(f"Selecting child unit (unitOid={unit_oid})...")

        url = f"{self.BASE_URL}/Unit/SelectUnitFromChildUnitsList"
        data = {'unitOid': unit_oid}
        headers = {
            'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
        }

        try:
            response = self.session.post(url, data=data, headers=headers)
            response.raise_for_status()
            print(f"✓ Child unit selected")

            # Return the JSON response which contains menu list
            return response.json()
        except requests.RequestException as e:
            print(f"✗ Failed to select child unit: {e}")
            return None

    def get_available_menus(self, child_unit_response):
        """
        Parse the daily menu list response to discover available menus.

        Args:
            child_unit_response: JSON response from SelectUnitFromChildUnitsList

        Returns:
            List of dicts with:
                - date: ISO date string (YYYY-MM-DD)
                - meal_type: e.g., "Breakfast", "Lunch", "Dinner", "Brunch"
                - menu_oid: The menuOid for this menu
        """
        menus = []

        if not child_unit_response or not child_unit_response.get('success'):
            return menus

        # Extract menuPanel HTML
        panels = child_unit_response.get('panels', [])
        menu_panel = next((p for p in panels if p.get('id') == 'menuPanel'), None)
        if not menu_panel:
            return menus

        html_content = menu_panel.get('html', '')
        soup = BeautifulSoup(html_content, 'lxml')

        # Find all date sections
        # Structure: <header class='card-title h4'>Friday, October 17, 2025</header>
        # Followed by menu links with onclick="...menuListSelectMenu(237781);"

        date_sections = soup.find_all('header', class_='card-title')

        for header in date_sections:
            # Extract date from header text
            date_text = header.get_text(strip=True)
            # Parse date like "Friday, October 17, 2025" to ISO format
            try:
                from datetime import datetime
                parsed_date = datetime.strptime(date_text, '%A, %B %d, %Y')
                iso_date = parsed_date.strftime('%Y-%m-%d')
            except ValueError:
                # Couldn't parse date, skip
                continue

            # Find the next div that contains menu links
            parent = header.find_parent()
            if not parent:
                continue

            menu_links = parent.find_all('a', class_='cbo_nn_menuLink')

            for link in menu_links:
                # Extract meal type from link text
                meal_type = link.get_text(strip=True)

                # Extract menuOid from onclick attribute
                onclick = link.get('onclick', '')
                match = re.search(r'menuListSelectMenu\((\d+)\)', onclick)
                if match:
                    menu_oid = match.group(1)
                    menus.append({
                        'date': iso_date,
                        'meal_type': meal_type,
                        'menu_oid': menu_oid,
                    })

        return menus

    def get_menu(self, menu_oid):
        """
        Fetch menu HTML for a specific menu OID.
        Returns BeautifulSoup object of the menu HTML, or None if failed.

        Args:
            menu_oid: The menu ID (e.g., "237827")
        """
        print(f"\nFetching menu (menuOid={menu_oid})...")

        url = f"{self.BASE_URL}/Menu/SelectMenu"
        data = {'menuOid': menu_oid}
        headers = {
            'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
        }

        try:
            response = self.session.post(url, data=data, headers=headers)
            response.raise_for_status()

            # The response is JSON containing HTML fragments
            response_json = response.json()

            if not response_json.get('success'):
                error_html = response_json.get('errorHTML', 'Unknown error')
                print(f"✗ Server returned error: {error_html[:200]}")
                return None

            # Extract the HTML from the panels array
            panels = response_json.get('panels', [])
            if not panels:
                print(f"✗ No panels in response")
                return None

            # Get the itemPanel HTML
            item_panel = next((p for p in panels if p.get('id') == 'itemPanel'), None)
            if not item_panel:
                print(f"✗ No itemPanel found")
                return None

            html_content = item_panel.get('html', '')
            soup = BeautifulSoup(html_content, 'lxml')
            print(f"✓ Menu fetched ({len(html_content)} bytes of HTML)")
            return soup

        except requests.RequestException as e:
            print(f"✗ Failed to fetch menu: {e}")
            return None
        except json.JSONDecodeError as e:
            print(f"✗ Failed to parse JSON response: {e}")
            return None

    def parse_menu_items(self, menu_html):
        """
        Parse menu HTML to extract food items.
        Returns list of dicts with item info.

        Each item contains:
            - detail_oid: The item's detail ID for nutrition lookups
            - name: Item name
            - serving_size: Serving size text
            - category_id: Category ID
        """
        items = []

        # Find all rows with food items
        # Items alternate between 'cbo_nn_itemPrimaryRow' and 'cbo_nn_itemAlternateRow'
        item_rows = menu_html.find_all('tr', class_=['cbo_nn_itemPrimaryRow', 'cbo_nn_itemAlternateRow'])

        print(f"\nParsing menu items... (found {len(item_rows)} rows)")

        for row in item_rows:
            # Extract detail OID from the onclick attribute or data attribute
            detail_oid = row.get('data-detailoid')
            if not detail_oid:
                # Try to find it in the onclick of the link
                link = row.find('a', {'onclick': re.compile(r'getItemNutritionLabelOnClick')})
                if link and 'onclick' in link.attrs:
                    match = re.search(r'getItemNutritionLabelOnClick\(event,(\d+)\)', link['onclick'])
                    if match:
                        detail_oid = match.group(1)

            if not detail_oid:
                continue

            # Extract item name
            name_link = row.find('a', {'id': re.compile(r'showNutrition_')})
            name = name_link.get_text(strip=True) if name_link else "Unknown"

            # Extract serving size (usually in the third td)
            tds = row.find_all('td')
            serving_size = tds[2].get_text(strip=True) if len(tds) > 2 else ""

            # Extract category ID
            category_id = row.get('data-categoryid', '')

            items.append({
                'detail_oid': detail_oid,
                'name': name,
                'serving_size': serving_size,
                'category_id': category_id,
            })

        print(f"✓ Parsed {len(items)} menu items")
        return items

    def get_nutrition_label(self, detail_oid):
        """
        Fetch nutrition label HTML for a specific item.
        Returns BeautifulSoup object of the nutrition label, or None if failed.

        Args:
            detail_oid: The item's detail ID
        """
        print(f"\nFetching nutrition label (detailOid={detail_oid})...")

        url = f"{self.BASE_URL}/NutritionDetail/ShowItemNutritionLabel"
        data = {'detailOid': detail_oid}
        headers = {
            'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
        }

        try:
            response = self.session.post(url, data=data, headers=headers)
            response.raise_for_status()

            soup = BeautifulSoup(response.text, 'lxml')
            print(f"✓ Nutrition label fetched ({len(response.text)} bytes)")
            return soup

        except requests.RequestException as e:
            print(f"✗ Failed to fetch nutrition label: {e}")
            return None

    def parse_nutrition_label(self, label_html):
        """
        Parse nutrition label HTML to extract nutrition facts.
        Returns dict with nutrition data matching the database schema.
        """
        nutrition = {
            'calories': None,
            'fat_g': None,
            'saturated_fat_g': None,
            'trans_fat_g': None,
            'cholesterol_mg': None,
            'sodium_mg': None,
            'potassium_mg': None,
            'carbs_g': None,
            'dietary_fiber_g': None,
            'sugars_g': None,
            'protein_g': None,
            'calcium_mg': None,
            'iron_mg': None,
        }

        # Get all text from the label
        text = label_html.get_text()

        # Extract nutrition values using regex patterns
        # Pattern: "Label" followed by amount and unit

        # Calories (no unit, just number)
        match = re.search(r'Calories\s*(\d+(?:\.\d+)?)', text, re.I)
        if match:
            nutrition['calories'] = float(match.group(1))

        # Total Fat (in grams)
        match = re.search(r'Total Fat\s+(\d+(?:\.\d+)?)g', text, re.I)
        if match:
            nutrition['fat_g'] = float(match.group(1))

        # Saturated Fat (in grams)
        match = re.search(r'Saturated Fat\s+(\d+(?:\.\d+)?)g', text, re.I)
        if match:
            nutrition['saturated_fat_g'] = float(match.group(1))

        # Trans Fat (in grams)
        match = re.search(r'Trans Fat\s+(\d+(?:\.\d+)?)g', text, re.I)
        if match:
            nutrition['trans_fat_g'] = float(match.group(1))

        # Cholesterol (in mg)
        match = re.search(r'Cholesterol\s+(\d+(?:\.\d+)?)mg', text, re.I)
        if match:
            nutrition['cholesterol_mg'] = float(match.group(1))

        # Sodium (in mg)
        match = re.search(r'Sodium\s+(\d+(?:\.\d+)?)mg', text, re.I)
        if match:
            nutrition['sodium_mg'] = float(match.group(1))

        # Potassium (in mg, sometimes abbreviated as "Potas.")
        match = re.search(r'Potas(?:sium)?\s*\.?\s+(\d+(?:\.\d+)?)mg', text, re.I)
        if match:
            nutrition['potassium_mg'] = float(match.group(1))

        # Total Carbohydrate (in grams)
        match = re.search(r'Total Carbohydrate\s+(\d+(?:\.\d+)?)g', text, re.I)
        if match:
            nutrition['carbs_g'] = float(match.group(1))

        # Dietary Fiber (in grams)
        match = re.search(r'Dietary Fiber\s+(\d+(?:\.\d+)?)g', text, re.I)
        if match:
            nutrition['dietary_fiber_g'] = float(match.group(1))

        # Total Sugars (in grams)
        match = re.search(r'Total Sugars\s+(\d+(?:\.\d+)?)g', text, re.I)
        if match:
            nutrition['sugars_g'] = float(match.group(1))

        # Protein (in grams)
        match = re.search(r'Protein\s+(\d+(?:\.\d+)?)g', text, re.I)
        if match:
            nutrition['protein_g'] = float(match.group(1))

        # Calcium (in mg)
        match = re.search(r'Calcium\s+(\d+(?:\.\d+)?)mg', text, re.I)
        if match:
            nutrition['calcium_mg'] = float(match.group(1))

        # Iron (in mg)
        match = re.search(r'Iron\s+(\d+(?:\.\d+)?)mg', text, re.I)
        if match:
            nutrition['iron_mg'] = float(match.group(1))

        return nutrition


def main():
    """Run proof of concept test"""

    # Parse command line arguments
    # Usage: python scrape_nutrition.py [unit_oid] [child_unit_oid] [menu_oid]
    unit_oid = sys.argv[1] if len(sys.argv) > 1 else "3"
    child_unit_oid = sys.argv[2] if len(sys.argv) > 2 else "4"
    menu_oid = sys.argv[3] if len(sys.argv) > 3 else "237827"

    if len(sys.argv) <= 1:
        print(f"Using defaults: unitOid={unit_oid}, childUnitOid={child_unit_oid}, menuOid={menu_oid}")
        print(f"(Override with: python scrape_nutrition.py <unitOid> <childUnitOid> <menuOid>)")

    print("\n" + "="*60)
    print("UCSB NetNutrition Scraper - Proof of Concept")
    print("="*60)

    scraper = NetNutritionScraper()

    # Step 1: Establish session
    if not scraper.establish_session():
        print("\n✗ POC FAILED: Could not establish session")
        return 1

    # Step 2: Navigate to dining hall unit
    if not scraper.select_unit(unit_oid):
        print("\n✗ POC FAILED: Could not select dining hall unit")
        return 1

    # Step 3: Navigate to daily menu child unit
    if not scraper.select_child_unit(child_unit_oid):
        print("\n✗ POC FAILED: Could not select daily menu")
        return 1

    # Step 4: Get menu
    menu_html = scraper.get_menu(menu_oid)
    if not menu_html:
        print("\n✗ POC FAILED: Could not fetch menu")
        return 1

    # Step 5: Parse menu items
    items = scraper.parse_menu_items(menu_html)
    if not items:
        print("\n✗ POC FAILED: No items found in menu")
        return 1

    # Show first few items
    print(f"\nFirst 5 menu items:")
    for item in items[:5]:
        print(f"  - {item['name']} ({item['serving_size']}) [detailOid={item['detail_oid']}]")

    # Step 6: Test nutrition detail for first item
    test_item = items[0]
    print(f"\n--- Testing nutrition lookup for: {test_item['name']} ---")

    nutrition_html = scraper.get_nutrition_label(test_item['detail_oid'])
    if not nutrition_html:
        print("\n⚠ Could not fetch nutrition label, but menu worked!")
        print("\n✓ POC PARTIAL SUCCESS: Menu scraping works")
        return 0

    nutrition_data = scraper.parse_nutrition_label(nutrition_html)

    # Output results as JSON
    print("\n" + "="*60)
    print("POC RESULTS")
    print("="*60)

    results = {
        'success': True,
        'menu_oid': menu_oid,
        'total_items': len(items),
        'sample_items': items[:3],
        'test_nutrition': {
            'item': test_item,
            'nutrition': nutrition_data,
        }
    }

    print(json.dumps(results, indent=2))

    print("\n✓ POC SUCCESS: Both menu and nutrition endpoints are accessible!")
    return 0


if __name__ == '__main__':
    sys.exit(main())
