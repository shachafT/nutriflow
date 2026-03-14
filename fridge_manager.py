import json
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Optional


DATA_FILE = Path(__file__).parent / "fridge_data.json"


class FridgeManager:
    def __init__(self, data_file: Path = DATA_FILE):
        self.data_file = data_file
        self._ensure_file()

    def _ensure_file(self):
        if not self.data_file.exists():
            self.data_file.write_text(json.dumps([], ensure_ascii=False), encoding="utf-8")

    def _load(self) -> list[dict]:
        return json.loads(self.data_file.read_text(encoding="utf-8"))

    def _save(self, items: list[dict]):
        self.data_file.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")

    def add_item(self, name: str, quantity: float, expiry_date: date, item_id: Optional[str] = None) -> dict:
        """הוסף פריט חדש למקרר."""
        items = self._load()
        item = {
            "id": item_id or str(uuid.uuid4())[:8],
            "name": name,
            "quantity": quantity,
            "expiry_date": expiry_date.isoformat(),
        }
        items.append(item)
        self._save(items)
        return item

    def remove_item(self, item_id: str) -> bool:
        """הסר פריט לפי מזהה. מחזיר True אם הפריט נמחק."""
        items = self._load()
        new_items = [i for i in items if i["id"] != item_id]
        if len(new_items) == len(items):
            return False
        self._save(new_items)
        return True

    def list_items(self) -> list[dict]:
        """החזר את כל הפריטים במקרר."""
        return self._load()

    def get_item(self, item_id: str) -> Optional[dict]:
        """מצא פריט לפי מזהה."""
        return next((i for i in self._load() if i["id"] == item_id), None)

    def update_quantity(self, item_id: str, quantity: float) -> bool:
        """עדכן כמות פריט. מחזיר True אם עודכן."""
        items = self._load()
        for item in items:
            if item["id"] == item_id:
                item["quantity"] = quantity
                self._save(items)
                return True
        return False

    def expired_items(self) -> list[dict]:
        """החזר רשימת פריטים שפג תוקפם."""
        today = date.today()
        return [
            i for i in self._load()
            if datetime.fromisoformat(i["expiry_date"]).date() < today
        ]

    def expiring_soon(self, days: int = 3) -> list[dict]:
        """החזר פריטים שתוקפם פג בקרוב."""
        today = date.today()
        from datetime import timedelta
        cutoff = today + timedelta(days=days)
        return [
            i for i in self._load()
            if today <= datetime.fromisoformat(i["expiry_date"]).date() <= cutoff
        ]
