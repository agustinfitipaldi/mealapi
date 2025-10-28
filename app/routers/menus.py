from fastapi import APIRouter, Query, HTTPException
from typing import Optional
from datetime import date
from app.models import Menu, MenuItem, MenuWithItems
from app.database import get_db

router = APIRouter(prefix="/api/v1/menus", tags=["menus"])

@router.get("", response_model=list[Menu])
def get_menus(
    date_param: Optional[date] = Query(None, alias="date"),
    dining_hall: Optional[str] = None,
    meal_type: Optional[str] = None
):
    """Get available menus with optional filters"""
    with get_db() as conn:
        cursor = conn.cursor()

        query = "SELECT * FROM available_menus WHERE 1=1"
        params = []

        if date_param:
            query += " AND date = %s"
            params.append(date_param)

        if dining_hall:
            query += " AND dining_hall = %s"
            params.append(dining_hall)

        if meal_type:
            query += " AND meal_type = %s"
            params.append(meal_type)

        query += " ORDER BY date DESC, meal_type"

        cursor.execute(query, params)
        menus = cursor.fetchall()

        return menus

@router.get("/{menu_id}/items", response_model=list[MenuItem])
def get_menu_items(menu_id: int):
    """Get all items for a specific menu"""
    with get_db() as conn:
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM menu_items WHERE menu_id = %s", (menu_id,))
        items = cursor.fetchall()

        if not items:
            # Check if menu exists
            cursor.execute("SELECT id FROM available_menus WHERE id = %s", (menu_id,))
            if not cursor.fetchone():
                raise HTTPException(status_code=404, detail="Menu not found")

        return items
