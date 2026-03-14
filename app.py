import json
import os
import anthropic
import streamlit as st
from datetime import date, datetime, timedelta
from fridge_manager import FridgeManager
from nutrition_tracker import NutritionTracker

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="NutriFlow · לוח בקרה תזונתי",
    page_icon="🥗",
    layout="wide",
)

# ── Date helpers ──────────────────────────────────────────────────────────────
_HEB_MONTHS = ["ינואר","פברואר","מרץ","אפריל","מאי","יוני",
                "יולי","אוגוסט","ספטמבר","אוקטובר","נובמבר","דצמבר"]
_HEB_DAYS   = ["שני","שלישי","רביעי","חמישי","שישי","שבת","ראשון"]

_today     = date.today()
TODAY_STR  = f"יום {_HEB_DAYS[_today.weekday()]}, {_today.day} ב{_HEB_MONTHS[_today.month-1]} {_today.year}"
_hour      = datetime.now().hour
GREETING   = "בוקר טוב" if _hour < 12 else ("צהריים טובים" if _hour < 17 else "ערב טוב")

# ── NutriFlow design system ───────────────────────────────────────────────────
st.markdown("""
<link href="https://fonts.googleapis.com/css2?family=Heebo:wght@400;500;700&display=swap" rel="stylesheet">
<style>
/* ── Base RTL ── */
*, body, .stApp { font-family:'Heebo',sans-serif !important; direction:rtl; color:#2C3E50; }
.stApp { background:#F9FBF9; }
[data-testid="stSidebar"] { direction:rtl; background:#ffffff; border-left:1px solid #e8f5e9; }

/* ── Tabs ── */
.stTabs [data-baseweb="tab-list"] {
    direction:rtl; gap:6px; background:transparent; border-bottom:2px solid #e8f5e9;
}
.stTabs [data-baseweb="tab"] {
    font-family:'Heebo',sans-serif !important; font-weight:600; font-size:.95rem;
    padding:8px 22px; border-radius:8px 8px 0 0; color:#7f8c8d;
}
.stTabs [aria-selected="true"] {
    background:#ffffff !important; color:#2ECC71 !important;
    border-bottom:3px solid #2ECC71 !important;
}

/* ── Summary hero card ── */
.hero-card {
    background:linear-gradient(135deg, #2ECC71 0%, #27AE60 100%);
    border-radius:18px; padding:24px 28px 20px;
    box-shadow:0 8px 24px rgba(46,204,113,.28);
    direction:rtl; margin-bottom:20px;
}
.hero-card, .hero-card * { color:#fff !important; }
.hero-card h2 { margin:0 0 2px; font-size:1.1rem; font-weight:700; }
.hero-card .cal-big { font-size:2.6rem; font-weight:700; line-height:1.1; }
.hero-card .cal-lbl { font-size:.78rem; opacity:.82; }
.macro-mini-grid { display:grid; grid-template-columns:repeat(3,1fr); gap:10px; margin-top:16px; }
.macro-mini { background:rgba(255,255,255,.18); border-radius:10px; padding:10px 8px;
              text-align:center; border:1px solid rgba(255,255,255,.25); }
.macro-mini .mv { font-size:1.2rem; font-weight:700; }
.macro-mini .ml { font-size:.72rem; opacity:.84; margin-top:1px; }

/* ── Progress bars ── */
.prog-wrap {
    background:#fff; border-radius:12px; padding:14px 18px; margin-bottom:10px;
    box-shadow:0 2px 8px rgba(0,0,0,.05);
}
.prog-label-row {
    display:flex; justify-content:space-between; align-items:center;
    margin-bottom:7px; direction:rtl;
}
.prog-track  { background:#ECEFF1; border-radius:50px; height:13px; overflow:hidden; }
.prog-fill   { height:100%; border-radius:50px; transition:width .5s ease; }

/* ── Meal log rows ── */
.meal-row {
    background:#fff; border-radius:10px; padding:10px 14px; margin-bottom:6px;
    border-right:4px solid #2ECC71; display:flex; justify-content:space-between;
    align-items:center; box-shadow:0 1px 4px rgba(0,0,0,.05); direction:rtl;
}

/* ── Fridge item cards ── */
.item-card    { background:#fff; border-radius:12px; padding:12px 16px;
                margin-bottom:8px; border-right:5px solid #2ECC71;
                box-shadow:0 2px 8px rgba(0,0,0,.06); }
.expired-card { border-right-color:#E74C3C; background:#fff5f5; }
.expiring-card{ border-right-color:#E67E22; background:#fff8f0; }

/* ── Recipe card ── */
.recipe-card {
    background:#fff; border-radius:16px; padding:26px 30px;
    box-shadow:0 6px 24px rgba(0,0,0,.09); margin-top:20px;
    border-top:4px solid #2ECC71; direction:rtl;
}
.recipe-card h3 { font-size:1.35rem; font-weight:700; color:#2C3E50; margin:0 0 4px; }
.goal-badge {
    display:inline-block; background:#E67E22; color:#fff;
    border-radius:20px; padding:3px 14px; font-size:.82rem; font-weight:700;
    margin-bottom:14px;
}
.recipe-card h4 {
    color:#27AE60; font-size:.98rem; font-weight:700;
    margin:16px 0 5px; border-bottom:2px solid #eafaf1; padding-bottom:3px;
}
.recipe-card ul, .recipe-card ol { padding-right:18px; padding-left:0; margin:0; }
.recipe-card li { margin-bottom:3px; line-height:1.6; }
.macro-row { display:flex; gap:10px; margin-top:18px; flex-wrap:wrap; }
.mac { flex:1; min-width:75px; background:#F9FBF9; border-radius:10px;
       padding:10px 6px; text-align:center; border:1.5px solid #eee; }
.mac .mv { font-size:1.2rem; font-weight:700; }
.mac .ml { font-size:.72rem; color:#7f8c8d; margin-top:1px; }
.mac.c  { border-color:#E67E22; } .mac.c .mv { color:#E67E22; }
.mac.pr { border-color:#3498DB; } .mac.pr .mv { color:#3498DB; }
.mac.cr { border-color:#F39C12; } .mac.cr .mv { color:#F39C12; }
.mac.ft { border-color:#2ECC71; } .mac.ft .mv { color:#2ECC71; }

/* ── Buttons ── */
div[data-testid="stButton"] button[kind="primary"] {
    background:linear-gradient(135deg,#E67E22,#D35400) !important;
    border:none !important; border-radius:10px !important;
    font-weight:700 !important; color:#fff !important;
}
</style>
""", unsafe_allow_html=True)

# ── Init ──────────────────────────────────────────────────────────────────────
fridge  = FridgeManager()
tracker = NutritionTracker()

# ── Pure helpers ──────────────────────────────────────────────────────────────

def status_for(expiry_iso: str) -> str:
    d = datetime.fromisoformat(expiry_iso).date()
    if d < _today:              return "expired"
    if d <= _today + timedelta(days=3): return "soon"
    return "ok"

STATUS_LABELS = {"expired": "❌ פג תוקף", "soon": "⚠️ פג בקרוב", "ok": "✅ תקין"}
STATUS_CSS    = {"expired": "expired-card", "soon": "expiring-card", "ok": "item-card"}

def _prog(label: str, emoji: str, consumed: int, goal: int, unit: str, color: str) -> str:
    pct  = min(consumed / max(goal, 1) * 100, 100)
    over = consumed > goal
    fill = "#E74C3C" if over else color
    rem  = max(goal - consumed, 0)
    if over:
        note = f"<span style='color:#E74C3C;font-weight:700;'>חרגת ב-{consumed-goal} {unit} 🔥</span>"
    else:
        note = f"נותרו <strong>{rem} {unit}</strong>"
    return f"""
    <div class="prog-wrap">
      <div class="prog-label-row">
        <span style="font-weight:700;font-size:.93rem;">{emoji} {label}</span>
        <span style="font-size:.83rem;color:#636e72;">{int(consumed)} / {int(goal)} {unit} &nbsp;·&nbsp; {note}</span>
      </div>
      <div class="prog-track">
        <div class="prog-fill" style="background:{fill};width:{pct:.1f}%;"></div>
      </div>
    </div>"""

def deduct_ingredients(ingredient_strings: list) -> list:
    """Fuzzy-match ingredient strings to fridge items and deduct 1 unit each."""
    items, deducted = fridge.list_items(), []
    for ing in ingredient_strings:
        ing_low = ing.lower()
        best, best_score = None, 0
        for item in items:
            name_low = item["name"].lower()
            if name_low in ing_low:
                score = len(name_low)
            else:
                words = [w for w in name_low.split() if len(w) > 2]
                score = sum(1 for w in words if w in ing_low)
            if score > best_score:
                best_score, best = score, item
        if best:
            new_qty = best["quantity"] - 1
            if new_qty <= 0:
                fridge.remove_item(best["id"])
            else:
                fridge.update_quantity(best["id"], new_qty)
            deducted.append(best["name"])
            items = [i for i in items if i["id"] != best["id"]]
    return deducted

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(f"## 🥗 NutriFlow")
    st.caption(TODAY_STR)
    st.divider()

    # Add item
    with st.expander("➕ הוסף פריט למקרר", expanded=True):
        with st.form("add_form", clear_on_submit=True):
            s_name = st.text_input("שם המוצר", placeholder="חלב, גבינה, עגבניות...")
            s_qty  = st.number_input("כמות", min_value=0.1, value=1.0, step=0.5)
            s_exp  = st.date_input("תפוגה", value=_today + timedelta(days=7))
            if st.form_submit_button("הוסף ✓"):
                if not s_name.strip():
                    st.error("נא להזין שם.")
                else:
                    r = fridge.add_item(s_name.strip(), s_qty, s_exp)
                    st.success(f"'{r['name']}' נוסף!")
                    st.rerun()

    st.divider()

    # Daily goals
    with st.expander("🎯 יעדים יומיים"):
        goals = tracker.get_goals()
        with st.form("goals_form"):
            g_cal = st.number_input("קלוריות", value=int(goals["calories"]),  min_value=500,  max_value=5000, step=50)
            g_pro = st.number_input("חלבון (g)", value=int(goals["protein_g"]), min_value=20,   max_value=400,  step=5)
            g_car = st.number_input("פחמימות (g)", value=int(goals["carbs_g"]),  min_value=20,   max_value=600,  step=10)
            g_fat = st.number_input("שומן (g)", value=int(goals["fat_g"]),     min_value=10,   max_value=300,  step=5)
            if st.form_submit_button("💾 שמור יעדים"):
                tracker.set_goals(g_cal, g_pro, g_car, g_fat)
                st.success("יעדים עודכנו!")
                st.rerun()

    st.divider()

    if st.button("🔄 אפס יומן היום", use_container_width=True):
        tracker.reset_today()
        st.toast("יומן היום אופס!")
        st.rerun()

# ── Page header ───────────────────────────────────────────────────────────────
st.markdown(f"""
<div style="direction:rtl; margin-bottom:12px;">
  <h1 style="font-size:1.75rem; font-weight:700; margin:0;">🥗 NutriFlow</h1>
  <p style="color:#7f8c8d; margin:2px 0 0; font-size:.88rem;">{GREETING} &nbsp;·&nbsp; {TODAY_STR}</p>
</div>
""", unsafe_allow_html=True)

# ── Daily summary hero (always visible at top) ────────────────────────────────
goals       = tracker.get_goals()
today_total = tracker.get_today_total()
meals_today = today_total["meals"]

cal_consumed = today_total["calories"]
cal_goal     = goals["calories"]
cal_remain   = max(cal_goal - cal_consumed, 0)
meal_count   = len(meals_today)

st.markdown(f"""
<div class="hero-card">
  <div style="display:flex; justify-content:space-between; align-items:flex-start; direction:rtl;">
    <div>
      <h2>📊 סיכום תזונתי יומי</h2>
      <div style="font-size:.85rem; opacity:.85;">{meal_count} ארוחות רשומות היום</div>
    </div>
    <div style="text-align:center;">
      <div class="cal-big">{int(cal_remain)}</div>
      <div class="cal-lbl">{"קלוריות נותרו" if cal_consumed <= cal_goal else "קלוריות חריגה 🔥"}</div>
    </div>
  </div>
  <div class="macro-mini-grid">
    <div class="macro-mini">
      <div class="mv">{int(cal_consumed)}</div>
      <div class="ml">קלוריות שנצרכו</div>
    </div>
    <div class="macro-mini">
      <div class="mv">{int(today_total['protein_g'])}g</div>
      <div class="ml">חלבון</div>
    </div>
    <div class="macro-mini">
      <div class="mv">{int(today_total['carbs_g'])}g / {int(today_total['fat_g'])}g</div>
      <div class="ml">פחמימות / שומן</div>
    </div>
  </div>
</div>
""", unsafe_allow_html=True)

# ── Tabs ──────────────────────────────────────────────────────────────────────
tab_dash, tab_fridge, tab_recipe = st.tabs([
    "📊 התקדמות יומית",
    "🧊 המקרר שלי",
    "🤖 מחולל מתכונים",
])

# ════════════════════════════════════════════════════════════════════════════
# TAB 1 — Daily Progress
# ════════════════════════════════════════════════════════════════════════════
with tab_dash:
    st.markdown("#### 🎯 יעדי היום שלך")

    # Progress bars (custom HTML for NutriFlow color palette)
    st.markdown(
        _prog("קלוריות", "🔥", today_total["calories"],  goals["calories"],  'קק"ל', "#E67E22") +
        _prog("חלבון",   "💪", today_total["protein_g"], goals["protein_g"], "g",     "#3498DB") +
        _prog("פחמימות", "🌾", today_total["carbs_g"],   goals["carbs_g"],   "g",     "#F39C12") +
        _prog("שומן",    "🥑", today_total["fat_g"],     goals["fat_g"],     "g",     "#2ECC71"),
        unsafe_allow_html=True,
    )

    # Native st.progress for each macro (as explicitly requested)
    with st.expander("📈 פרוגרס נייטיב (Streamlit st.progress)"):
        for lbl, val, goal_val in [
            ("🔥 קלוריות", today_total["calories"],  goals["calories"]),
            ("💪 חלבון",   today_total["protein_g"], goals["protein_g"]),
            ("🌾 פחמימות", today_total["carbs_g"],   goals["carbs_g"]),
            ("🥑 שומן",    today_total["fat_g"],     goals["fat_g"]),
        ]:
            prog_val = min(val / max(goal_val, 1), 1.0)
            st.caption(f"{lbl}  —  {int(val)} / {int(goal_val)}")
            st.progress(prog_val)

    st.markdown("---")
    st.markdown("#### 🍽️ ארוחות היום")

    if not meals_today:
        st.info("טרם רשמת ארוחות. בשל מתכון בלשונית '🤖 מחולל מתכונים' ולחץ **בישלתי!**")
    else:
        for meal in reversed(meals_today):
            st.markdown(f"""
            <div class="meal-row">
              <div>
                <strong>{meal['name']}</strong>
                <span style="color:#7f8c8d; font-size:.82rem; margin-right:8px;">{meal['time']}</span>
              </div>
              <div style="display:flex; gap:14px; font-size:.84rem; color:#636e72; flex-wrap:wrap;">
                <span>🔥 {meal['calories']} קק"ל</span>
                <span>💪 {meal['protein_g']}g</span>
                <span>🌾 {meal['carbs_g']}g</span>
                <span>🥑 {meal['fat_g']}g</span>
              </div>
            </div>
            """, unsafe_allow_html=True)

# ════════════════════════════════════════════════════════════════════════════
# TAB 2 — Fridge
# ════════════════════════════════════════════════════════════════════════════
with tab_fridge:
    items         = fridge.list_items()
    expired_count = len(fridge.expired_items())
    soon_count    = len(fridge.expiring_soon(3))

    c1, c2, c3 = st.columns(3)
    c1.metric('סה"כ פריטים',      len(items))
    c2.metric("⚠️ פגי תוקף בקרוב", soon_count)
    c3.metric("❌ פגי תוקף",       expired_count)
    st.divider()

    flt = st.radio("סנן לפי סטטוס", ["הכל","תקין","פג בקרוב","פג תוקף"], horizontal=True)
    flt_map    = {"הכל": None, "תקין": "ok", "פג בקרוב": "soon", "פג תוקף": "expired"}
    sel_status = flt_map[flt]
    filtered   = [i for i in items if sel_status is None or status_for(i["expiry_date"]) == sel_status]

    if not filtered:
        st.info("אין פריטים להצגה.")
    else:
        for item in filtered:
            s       = status_for(item["expiry_date"])
            exp_str = datetime.fromisoformat(item["expiry_date"]).strftime("%d/%m/%Y")
            with st.container():
                st.markdown(f"""
                <div class="{STATUS_CSS[s]}">
                  <strong>{item['name']}</strong> &nbsp;|&nbsp;
                  כמות: {item['quantity']} &nbsp;|&nbsp;
                  תפוגה: {exp_str} &nbsp;|&nbsp;
                  {STATUS_LABELS[s]} &nbsp;|&nbsp;
                  <small style="color:#aaa">מזהה: {item['id']}</small>
                </div>
                """, unsafe_allow_html=True)

                b_col, q_col, _ = st.columns([1, 2, 5])
                with b_col:
                    if st.button("🗑️ הסר", key=f"del_{item['id']}"):
                        fridge.remove_item(item["id"])
                        st.toast(f"'{item['name']}' הוסר.")
                        st.rerun()
                with q_col:
                    new_qty = st.number_input(
                        "כמות", min_value=0.0, value=float(item["quantity"]),
                        step=0.5, key=f"qty_{item['id']}", label_visibility="collapsed",
                    )
                    if new_qty != item["quantity"]:
                        fridge.update_quantity(item["id"], new_qty)
                        st.rerun()

# ════════════════════════════════════════════════════════════════════════════
# TAB 3 — AI Recipe Generator
# ════════════════════════════════════════════════════════════════════════════
with tab_recipe:
    st.markdown("""
    <div style="background:linear-gradient(135deg,#2ECC71,#27AE60); border-radius:14px;
                padding:18px 24px; color:#fff; margin-bottom:18px; direction:rtl;">
      <h3 style="margin:0 0 3px; color:#fff;">🤖 מחולל מתכונים חכם</h3>
      <p style="margin:0; opacity:.88; font-size:.88rem;">
        בחר מטרה תזונתית וקבל מתכון מותאם מהמצרכים שבמקרר שלך
      </p>
    </div>
    """, unsafe_allow_html=True)

    GOALS_MAP = {
        "חיטוב 🔥":        "cutting / body recomposition – high protein, low calories",
        "עלייה במסה 💪":    "muscle building / bulking – high protein, high carbs, caloric surplus",
        "בריאות כללית 🌿":  "general health – balanced macros, whole foods",
        "ירידה במשקל ⚖️":   "weight loss – low calorie, high fiber, filling foods",
        "אנרגיה ⚡":        "energy & performance – complex carbs, moderate protein, healthy fats",
    }

    g_col, b_col = st.columns([3, 1])
    with g_col:
        sel_goal = st.selectbox("מטרה בריאותית", list(GOALS_MAP.keys()))
    with b_col:
        st.markdown("<div style='margin-top:28px'>", unsafe_allow_html=True)
        gen_click = st.button("✨ צור מתכון", type="primary", use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    # ── Generate ──────────────────────────────────────────────────────────────
    if gen_click:
        cur_items = fridge.list_items()
        if not cur_items:
            st.warning("המקרר ריק! הוסף מצרכים תחילה.")
        else:
            fridge_contents = ", ".join(f"{i['name']} (כמות: {i['quantity']})" for i in cur_items)
            goal_desc       = GOALS_MAP[sel_goal]

            sys_prompt = """You are a professional nutritionist and chef specializing in healthy, personalized cooking.
Respond ONLY in Hebrew.
Return ONLY a valid JSON object — no markdown, no extra text — with this exact schema:
{
  "recipe_name": "שם המתכון",
  "goal_match": "משפט קצר כיצד המתכון מתאים למטרה",
  "ingredients": ["מצרך 1", "מצרך 2"],
  "instructions": ["שלב 1", "שלב 2"],
  "tip": "טיפ תזונתי קצר",
  "calories": 450,
  "protein_g": 35,
  "carbs_g": 40,
  "fat_g": 12
}
Use only the provided ingredients. Macros are realistic per-serving estimates."""

            usr_prompt = (
                f"מצרכים זמינים: {fridge_contents}\n"
                f"מטרה: {sel_goal} ({goal_desc})\n"
                "צור מתכון בריא, מעניין וטעים."
            )

            with st.spinner("🤖 מכין מתכון מיוחד עבורך..."):
                try:
                    api_key = (
                        st.secrets.get("ANTHROPIC_API_KEY")
                        or os.environ.get("ANTHROPIC_API_KEY", "")
                    )
                    if not api_key:
                        st.error("לא נמצא מפתח API. הוסף אותו ב־.streamlit/secrets.toml")
                        st.stop()

                    client    = anthropic.Anthropic(api_key=api_key)
                    full_text = ""
                    with client.messages.stream(
                        model="claude-opus-4-6",
                        max_tokens=1024,
                        system=sys_prompt,
                        messages=[{"role": "user", "content": usr_prompt}],
                    ) as stream:
                        for chunk in stream.text_stream:
                            full_text += chunk

                    recipe = json.loads(full_text.strip())
                    st.session_state["last_recipe"]    = recipe
                    st.session_state["last_goal"]      = sel_goal
                    st.session_state["recipe_logged"]  = False
                    st.session_state["deducted_items"] = []

                except json.JSONDecodeError:
                    st.error("שגיאה בניתוח תשובת הבינה המלאכותית. נסה שוב.")
                except anthropic.AuthenticationError:
                    st.error("מפתח ה-API אינו תקין. בדוק את ANTHROPIC_API_KEY.")
                except anthropic.APIError as exc:
                    st.error(f"שגיאת API: {exc}")

    # ── Display last recipe ────────────────────────────────────────────────────
    if st.session_state.get("last_recipe"):
        recipe   = st.session_state["last_recipe"]
        goal_lbl = st.session_state.get("last_goal", "")
        logged   = st.session_state.get("recipe_logged", False)

        ing_html  = "".join(f"<li>{i}</li>" for i in recipe.get("ingredients", []))
        inst_html = "".join(f"<li>{s}</li>" for s in recipe.get("instructions", []))

        st.markdown(f"""
        <div class="recipe-card">
          <h3>🍽️ {recipe.get('recipe_name', 'מתכון')}</h3>
          <span class="goal-badge">🎯 {goal_lbl} &nbsp;·&nbsp; {recipe.get('goal_match','')}</span>

          <h4>🥦 מצרכים</h4>
          <ul>{ing_html}</ul>

          <h4>👨‍🍳 אופן הכנה</h4>
          <ol>{inst_html}</ol>

          <h4>💡 טיפ תזונתי</h4>
          <p style="background:#eafaf1;border-radius:8px;padding:10px 14px;margin:0;">
            {recipe.get('tip','')}
          </p>

          <div class="macro-row">
            <div class="mac c">
              <div class="mv">{recipe.get('calories','—')}</div>
              <div class="ml">קלוריות</div>
            </div>
            <div class="mac pr">
              <div class="mv">{recipe.get('protein_g','—')}g</div>
              <div class="ml">חלבון</div>
            </div>
            <div class="mac cr">
              <div class="mv">{recipe.get('carbs_g','—')}g</div>
              <div class="ml">פחמימות</div>
            </div>
            <div class="mac ft">
              <div class="mv">{recipe.get('fat_g','—')}g</div>
              <div class="ml">שומן</div>
            </div>
          </div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("")  # spacer

        if logged:
            deducted = st.session_state.get("deducted_items", [])
            msg = "✅ **המתכון נרשם ביומן התזונתי!**"
            if deducted:
                msg += f"  \n🧊 מצרכים שעודכנו במקרר: {', '.join(deducted)}"
            st.success(msg)

            if st.button("🔄 צור מתכון חדש"):
                st.session_state.pop("last_recipe", None)
                st.session_state["recipe_logged"] = False
                st.rerun()
        else:
            cook = st.button(
                "🍳 בישלתי!  רשום ביומן ועדכן מקרר",
                key="cook_btn",
                use_container_width=False,
            )
            if cook:
                # 1. Log macros to daily tracker
                tracker.log_meal(
                    name      = recipe.get("recipe_name", "מתכון"),
                    calories  = recipe.get("calories",  0),
                    protein_g = recipe.get("protein_g", 0),
                    carbs_g   = recipe.get("carbs_g",   0),
                    fat_g     = recipe.get("fat_g",     0),
                )
                # 2. Deduct used ingredients from fridge
                deducted = deduct_ingredients(recipe.get("ingredients", []))

                st.session_state["recipe_logged"]  = True
                st.session_state["deducted_items"] = deducted
                st.rerun()

# ── Footer ────────────────────────────────────────────────────────────────────
st.divider()
st.caption("NutriFlow · כל הנתונים נשמרים מקומית · fridge_data.json + nutrition_data.json")
