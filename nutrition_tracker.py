import json
from datetime import date, datetime
from pathlib import Path

DATA_FILE = Path(__file__).parent / "nutrition_data.json"

DEFAULT_GOALS = {
    "calories":  2000,
    "protein_g": 150,
    "carbs_g":   200,
    "fat_g":     65,
}


class NutritionTracker:
    def __init__(self, data_file: Path = DATA_FILE):
        self.data_file = data_file
        self._ensure_file()

    # ── I/O ──────────────────────────────────────────────────────────────────

    def _ensure_file(self):
        if not self.data_file.exists():
            self._save({"goals": DEFAULT_GOALS.copy(), "daily_log": {}})

    def _load(self) -> dict:
        return json.loads(self.data_file.read_text(encoding="utf-8"))

    def _save(self, data: dict):
        self.data_file.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    # ── Goals ─────────────────────────────────────────────────────────────────

    def get_goals(self) -> dict:
        return {**DEFAULT_GOALS, **self._load().get("goals", {})}

    def set_goals(self, calories: int, protein_g: int, carbs_g: int, fat_g: int):
        data = self._load()
        data["goals"] = {
            "calories":  int(calories),
            "protein_g": int(protein_g),
            "carbs_g":   int(carbs_g),
            "fat_g":     int(fat_g),
        }
        self._save(data)

    # ── Daily log ─────────────────────────────────────────────────────────────

    def _today_key(self) -> str:
        return date.today().isoformat()

    def get_today_total(self) -> dict:
        day = self._load().get("daily_log", {}).get(self._today_key(), {})
        return {
            "calories":  day.get("calories",  0),
            "protein_g": day.get("protein_g", 0),
            "carbs_g":   day.get("carbs_g",   0),
            "fat_g":     day.get("fat_g",     0),
            "meals":     day.get("meals",     []),
        }

    def log_meal(
        self,
        name: str,
        calories: int,
        protein_g: int,
        carbs_g: int,
        fat_g: int,
    ):
        today = self._today_key()
        data  = self._load()
        data.setdefault("daily_log", {}).setdefault(
            today,
            {"calories": 0, "protein_g": 0, "carbs_g": 0, "fat_g": 0, "meals": []},
        )
        day = data["daily_log"][today]
        day["calories"]  += int(calories)
        day["protein_g"] += int(protein_g)
        day["carbs_g"]   += int(carbs_g)
        day["fat_g"]     += int(fat_g)
        day["meals"].append({
            "name":      name,
            "time":      datetime.now().strftime("%H:%M"),
            "calories":  int(calories),
            "protein_g": int(protein_g),
            "carbs_g":   int(carbs_g),
            "fat_g":     int(fat_g),
        })
        self._save(data)

    def reset_today(self):
        today = self._today_key()
        data  = self._load()
        if today in data.get("daily_log", {}):
            data["daily_log"][today] = {
                "calories": 0, "protein_g": 0, "carbs_g": 0, "fat_g": 0, "meals": []
            }
            self._save(data)
