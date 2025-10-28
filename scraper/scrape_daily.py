#!/usr/bin/env python3
"""
Daily Dining Hall Scraper

Scrapes all UCSB dining halls and stores available menus in the database.
Run this daily via cron to build a complete menu history.

Usage:
    python scrape_daily.py              # Scrape today's menus
    python scrape_daily.py --all        # Scrape all available menus (next ~7 days)
    python scrape_daily.py --date 2025-10-17  # Scrape specific date
"""

import argparse
from datetime import datetime, timedelta
from scrape_nutrition import NetNutritionScraper
import menus_db


# Dining hall configuration: (name, main_unit_oid, daily_menu_child_oid)
DINING_HALLS = [
    ("Portola", 15, 16),
    ("De La Guerra", 3, 4),
    ("Carrillo", 9, 10),
    ("Ortega", 1, 2),
]

# Static categories (available all day): dining_hall -> [(category_name, child_unit_oid), ...]
# Note: Ortega doesn't have these categories
STATIC_CATEGORIES = {
    "Portola": [
        ("Salad Bar", 17),
        ("Breads and Cereals", 19),
        ("Beverages", 20),
    ],
    "De La Guerra": [
        ("Salad Bar", 5),
        ("Breads and Cereals", 7),
        ("Beverages", 8),
    ],
    "Carrillo": [
        ("Salad Bar", 11),
        ("Breads and Cereals", 13),
        ("Beverages", 14),
    ],
}


def scrape_dining_hall(scraper, hall_name, unit_oid, child_unit_oid, target_date=None):
    """
    Scrape a single dining hall's menus.

    Args:
        scraper: NetNutritionScraper instance
        hall_name: Dining hall name
        unit_oid: Main unit OID
        child_unit_oid: Daily menu child unit OID
        target_date: ISO date string to filter for (None = scrape all available)

    Returns:
        Number of menus successfully scraped
    """
    print(f"\n{'='*60}")
    print(f"Scraping: {hall_name}")
    print(f"{'='*60}")

    # Navigate to dining hall
    if not scraper.select_unit(unit_oid):
        print(f"✗ Failed to select {hall_name}")
        return 0

    # Navigate to daily menu
    response = scraper.select_child_unit(child_unit_oid)
    if not response:
        print(f"✗ Failed to select daily menu for {hall_name}")
        return 0

    # Discover available menus
    available_menus = scraper.get_available_menus(response)
    print(f"Found {len(available_menus)} available menus")

    # Filter by target date if specified
    if target_date:
        available_menus = [m for m in available_menus if m['date'] == target_date]
        print(f"Filtered to {len(available_menus)} menus for {target_date}")

    if not available_menus:
        print(f"No menus to scrape for {hall_name}")
        return 0

    # Scrape each menu
    scraped_count = 0
    for menu_info in available_menus:
        date = menu_info['date']
        meal_type = menu_info['meal_type']
        menu_oid = menu_info['menu_oid']

        print(f"\n  → {date} {meal_type} (menuOid={menu_oid})")

        # Check if already scraped
        existing = menus_db.get_menu(date, meal_type, hall_name)
        if existing:
            print(f"    ✓ Already scraped, skipping")
            continue

        # Get menu items
        menu_html = scraper.get_menu(menu_oid)
        if not menu_html:
            print(f"    ✗ Failed to fetch menu")
            continue

        items = scraper.parse_menu_items(menu_html)
        print(f"    Found {len(items)} items")

        if not items:
            print(f"    ⚠ No items in menu, skipping")
            continue

        # Get nutrition for each item
        items_with_nutrition = []
        for i, item in enumerate(items):
            print(f"    [{i+1}/{len(items)}] {item['name'][:40]}...", end=' ')

            # Get nutrition label
            nutrition_html = scraper.get_nutrition_label(item['detail_oid'])
            if not nutrition_html:
                print("✗ failed")
                continue

            # Parse nutrition
            nutrition = scraper.parse_nutrition_label(nutrition_html)

            # Combine item info with nutrition
            item_data = {
                'name': item['name'],
                'serving_size': item['serving_size'],
                'detail_oid': item['detail_oid'],
                **nutrition  # Merge nutrition dict
            }
            items_with_nutrition.append(item_data)
            print("✓")

        # Insert into database
        menu_data = {
            'date': date,
            'meal_type': meal_type,
            'dining_hall': hall_name,
            'menu_oid': menu_oid,
            'items': items_with_nutrition,
        }

        try:
            menus_db.insert_menu(menu_data)
            print(f"    ✓ Saved {len(items_with_nutrition)} items to database")
            scraped_count += 1
        except Exception as e:
            print(f"    ✗ Failed to save to database: {e}")

    return scraped_count


def scrape_static_categories(scraper, hall_name, unit_oid, target_date):
    """
    Scrape static categories (Salad Bar, Breads and Cereals, Beverages) for a dining hall.
    These categories are available all day and don't change by meal period.

    Args:
        scraper: NetNutritionScraper instance
        hall_name: Dining hall name
        unit_oid: Main unit OID for the dining hall
        target_date: ISO date string to store items under

    Returns:
        Number of categories successfully scraped
    """
    # Check if this hall has static categories
    if hall_name not in STATIC_CATEGORIES:
        return 0

    print(f"\n{'='*60}")
    print(f"Scraping static categories: {hall_name}")
    print(f"{'='*60}")

    # Navigate to dining hall
    if not scraper.select_unit(unit_oid):
        print(f"✗ Failed to select {hall_name}")
        return 0

    scraped_count = 0
    categories = STATIC_CATEGORIES[hall_name]

    for category_name, child_unit_oid in categories:
        print(f"\n  → {category_name} (childUnitOid={child_unit_oid})")

        # Check if already scraped
        existing = menus_db.get_menu(target_date, category_name, hall_name)
        if existing:
            print(f"    ✓ Already scraped, skipping")
            continue

        # Navigate to category
        response = scraper.select_child_unit(child_unit_oid)
        if not response:
            print(f"    ✗ Failed to select {category_name}")
            continue

        # Static categories don't have date-based menus - the response contains items directly
        # Extract itemPanel HTML from response (same way get_menu() does it)
        if not response.get('success'):
            print(f"    ✗ Response not successful")
            continue

        panels = response.get('panels', [])
        item_panel = next((p for p in panels if p.get('id') == 'itemPanel'), None)
        if not item_panel:
            print(f"    ✗ No itemPanel found in response")
            continue

        html_content = item_panel.get('html', '')
        if not html_content:
            print(f"    ✗ Empty itemPanel HTML")
            continue

        # Parse HTML into BeautifulSoup object
        from bs4 import BeautifulSoup
        menu_html = BeautifulSoup(html_content, 'lxml')

        # Parse items
        items = scraper.parse_menu_items(menu_html)
        print(f"    Found {len(items)} items")

        if not items:
            print(f"    ⚠ No items in menu, skipping")
            continue

        # Get nutrition for each item
        items_with_nutrition = []
        for i, item in enumerate(items):
            print(f"    [{i+1}/{len(items)}] {item['name'][:40]}...", end=' ')

            # Get nutrition label
            nutrition_html = scraper.get_nutrition_label(item['detail_oid'])
            if not nutrition_html:
                print("✗ failed")
                continue

            # Parse nutrition
            nutrition = scraper.parse_nutrition_label(nutrition_html)

            # Combine item info with nutrition
            item_data = {
                'name': item['name'],
                'serving_size': item['serving_size'],
                'detail_oid': item['detail_oid'],
                **nutrition  # Merge nutrition dict
            }
            items_with_nutrition.append(item_data)
            print("✓")

        # Insert into database using category name as meal_type
        menu_data = {
            'date': target_date,
            'meal_type': category_name,  # Store as category name
            'dining_hall': hall_name,
            'menu_oid': None,  # Static categories don't have menu OIDs
            'items': items_with_nutrition,
        }

        try:
            menus_db.insert_menu(menu_data)
            print(f"    ✓ Saved {len(items_with_nutrition)} items to database")
            scraped_count += 1
        except Exception as e:
            print(f"    ✗ Failed to save to database: {e}")

    return scraped_count


def main():
    parser = argparse.ArgumentParser(description='Scrape UCSB dining hall menus')
    parser.add_argument('--date', help='Scrape specific date (YYYY-MM-DD)')
    parser.add_argument('--all', action='store_true',
                        help='Scrape all available menus (~7 days)')
    parser.add_argument('--halls', nargs='+',
                        choices=['Portola', 'De La Guerra', 'Carrillo', 'Ortega'],
                        help='Specific dining halls to scrape (default: all)')
    parser.add_argument('--force-future', action='store_true',
                        help='Delete and re-scrape all future menus (useful if menus changed)')
    parser.add_argument('--force-date', metavar='DATE',
                        help='Delete and re-scrape specific date (YYYY-MM-DD)')
    args = parser.parse_args()

    # Handle force flags
    if args.force_future:
        today = datetime.now().strftime('%Y-%m-%d')
        print(f"Deleting all menus from {today} forward...")
        deleted = menus_db.delete_menus_from_date(today)
        print(f"✓ Deleted {deleted} menus")

    if args.force_date:
        print(f"Deleting all menus for {args.force_date}...")
        deleted = menus_db.delete_menus_for_date(args.force_date)
        print(f"✓ Deleted {deleted} menus")

    # Determine target date
    if args.date:
        target_date = args.date
        print(f"Scraping menus for: {target_date}")
    elif args.all:
        target_date = None
        print(f"Scraping all available menus")
    else:
        # Default: today
        target_date = datetime.now().strftime('%Y-%m-%d')
        print(f"Scraping menus for today: {target_date}")

    # Filter dining halls if specified
    dining_halls = DINING_HALLS
    if args.halls:
        dining_halls = [(name, unit, child) for name, unit, child in DINING_HALLS
                       if name in args.halls]

    print(f"\nDining halls: {', '.join(name for name, _, _ in dining_halls)}")

    # Initialize scraper
    scraper = NetNutritionScraper()

    # Establish session
    print(f"\nEstablishing session...")
    if not scraper.establish_session():
        print("✗ Failed to establish session")
        return 1

    # Scrape each dining hall
    total_scraped = 0
    total_static_scraped = 0
    for hall_name, unit_oid, child_unit_oid in dining_halls:
        # Scrape daily menus
        count = scrape_dining_hall(scraper, hall_name, unit_oid, child_unit_oid, target_date)
        total_scraped += count

        # Scrape static categories (only for target_date when specified, or today if --all)
        if target_date:
            static_count = scrape_static_categories(scraper, hall_name, unit_oid, target_date)
            total_static_scraped += static_count
        else:
            # When scraping all dates, only scrape static categories for today
            today = datetime.now().strftime('%Y-%m-%d')
            static_count = scrape_static_categories(scraper, hall_name, unit_oid, today)
            total_static_scraped += static_count

    # Summary
    print(f"\n{'='*60}")
    print(f"SCRAPING COMPLETE")
    print(f"{'='*60}")
    print(f"Total menus scraped: {total_scraped}")
    print(f"Total static categories scraped: {total_static_scraped}")

    # Show database stats
    stats = menus_db.get_menu_stats()
    print(f"\nDatabase Stats:")
    print(f"  Total menus: {stats['total_menus']}")
    print(f"  Total items: {stats['total_items']}")
    if stats['date_range'][0]:
        print(f"  Date range: {stats['date_range'][0]} to {stats['date_range'][1]}")
    print(f"  By dining hall:")
    for hall, count in stats['by_dining_hall'].items():
        print(f"    - {hall}: {count} menus")

    return 0


if __name__ == '__main__':
    import sys
    sys.exit(main())
