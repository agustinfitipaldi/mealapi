from pydantic import BaseModel, Field
from typing import Optional
from datetime import date, datetime

class MenuItem(BaseModel):
    id: int
    item_name: str
    serving_size: Optional[str] = None
    calories: Optional[float] = None
    protein_g: Optional[float] = None
    carbs_g: Optional[float] = None
    fat_g: Optional[float] = None
    saturated_fat_g: Optional[float] = None
    trans_fat_g: Optional[float] = None
    cholesterol_mg: Optional[float] = None
    sodium_mg: Optional[float] = None
    potassium_mg: Optional[float] = None
    dietary_fiber_g: Optional[float] = None
    sugars_g: Optional[float] = None
    calcium_mg: Optional[float] = None
    iron_mg: Optional[float] = None

class Menu(BaseModel):
    id: int
    date: date
    meal_type: str
    dining_hall: str
    scraped_at: datetime

class MenuWithItems(Menu):
    items: list[MenuItem]
