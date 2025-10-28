-- Available Menus Database Schema (PostgreSQL)
-- Stores what was offered at UCSB dining halls (scraped from NetNutrition)

-- Available menus table: tracks each dining hall menu
CREATE TABLE IF NOT EXISTS available_menus (
    id SERIAL PRIMARY KEY,
    date DATE NOT NULL,
    meal_type TEXT NOT NULL,  -- Breakfast, Lunch, Dinner, Brunch
    dining_hall TEXT NOT NULL,  -- Portola, De La Guerra, Carrillo, Ortega
    menu_oid TEXT,  -- NetNutrition menuOid for reference/debugging
    scraped_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(date, meal_type, dining_hall)
);

-- Menu items table: individual food items available on each menu
CREATE TABLE IF NOT EXISTS menu_items (
    id SERIAL PRIMARY KEY,
    menu_id INTEGER NOT NULL,
    item_name TEXT NOT NULL,
    serving_size TEXT,  -- "6 oz Ladle", "Cup", "Potato", etc.
    detail_oid TEXT,  -- NetNutrition detailOid for reference

    -- Nutrition facts (per serving)
    calories DOUBLE PRECISION,
    fat_g DOUBLE PRECISION,
    saturated_fat_g DOUBLE PRECISION,
    trans_fat_g DOUBLE PRECISION,
    cholesterol_mg DOUBLE PRECISION,
    sodium_mg DOUBLE PRECISION,
    potassium_mg DOUBLE PRECISION,
    carbs_g DOUBLE PRECISION,
    dietary_fiber_g DOUBLE PRECISION,
    sugars_g DOUBLE PRECISION,
    protein_g DOUBLE PRECISION,
    calcium_mg DOUBLE PRECISION,
    iron_mg DOUBLE PRECISION,

    FOREIGN KEY (menu_id) REFERENCES available_menus(id) ON DELETE CASCADE
);

-- Indexes for common queries
CREATE INDEX IF NOT EXISTS idx_available_menus_date ON available_menus(date);
CREATE INDEX IF NOT EXISTS idx_available_menus_hall ON available_menus(dining_hall);
CREATE INDEX IF NOT EXISTS idx_menu_items_menu_id ON menu_items(menu_id);
CREATE INDEX IF NOT EXISTS idx_menu_items_name ON menu_items(item_name);
