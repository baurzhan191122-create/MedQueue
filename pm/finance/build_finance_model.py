"""ЗС 3 + ЗС 8: қаржы моделін формулалары бар .xlsx ретінде құрастыру.

Барлық есептеулер Excel/LibreOffice формулаларымен жазылады (оқытушы әр ұяшықты тексере алады).
Жорамалдар бір парақта жиналған: оларды өзгерткенде барлық есеп автоматты қайта есептеледі.

  python pm/finance/build_finance_model.py            → docs/03-business-case/MedQueue_finance_model.xlsx
  soffice --headless --convert-to xlsx ...            → (міндетті емес) мәндерді қайта есептеу
"""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

OUT = Path(__file__).resolve().parents[2] / "docs" / "03-business-case" / "MedQueue_finance_model.xlsx"

HEAD = Font(bold=True, color="FFFFFF")
HEAD_FILL = PatternFill("solid", fgColor="00796B")
INPUT_FILL = PatternFill("solid", fgColor="FFF8E1")   # жорамал / кіріс ұяшықтары
TOTAL = Font(bold=True)
MONEY = '#,##0" ₸"'
PCT = "0.0%"

# (кілт, атауы, мәні, бірлік, дереккөз / жорамал мәртебесі)
ASSUMPTIONS = [
    ("usd", "Доллар бағамы", 480, "₸/$", "ЖОРАМАЛ: дөңгелектенген; есеп күні nationalbank.kz ресми бағамымен жаңартыңыз"),
    ("eur", "Еуро бағамы", 550, "₸/€", "ЖОРАМАЛ: дөңгелектенген; nationalbank.kz бойынша жаңарту"),
    ("visits_day", "Емханадағы жазылулар саны күніне", 500, "жазылу/күн", "ЖОРАМАЛ: ~30 000 тіркелген тұрғыны бар қалалық емхана; тапсырыс берушімен нақтылау"),
    ("workdays", "Жұмыс күндері жылына", 250, "күн", "ЖОРАМАЛ: 5 күндік апта минус мерекелер"),
    ("online_share", "Онлайн жазылу үлесі (2-жыл)", 0.40, "үлес", "ЖОРАМАЛ: 1-жылы осы мәннің 50 %-ы; пилоттан кейін нақтылау"),
    ("min_per_booking", "Тіркеушінің бір жазылуға жұмсайтын уақыты", 3, "мин", "ЖОРАМАЛ: телефон/терезе; discovery сұхбатында өлшеу керек"),
    ("registrar_cost", "Тіркеушінің айлық құны (жалақы + салықтар)", 280000, "₸/ай", "ЖОРАМАЛ: hh.kz / stat.gov.kz орташа жалақы деректерімен тексеру"),
    ("noshow_before", "Келмеу үлесі (no-show) қазір", 0.12, "үлес", "ЖОРАМАЛ: емхана статистикасынан алу керек"),
    ("noshow_after", "Келмеу үлесі онлайн бас тартумен", 0.10, "үлес", "ЖОРАМАЛ: −2 п.п.; пилотта өлшенеді"),
    ("slot_value", "Босаған бір слоттың құны", 2000, "₸", "ЖОРАМАЛ: қайта толтырылған қабылдаудың шартты құны"),
    ("dev_salary", "Junior Python әзірлеушінің айлық құны", 450000, "₸/ай", "ЖОРАМАЛ: hh.kz бос орындары бойынша тексеру"),
    ("pm_salary", "PM/BA айлық құны", 400000, "₸/ай", "ЖОРАМАЛ"),
    ("qa_salary", "QA айлық құны", 350000, "₸/ай", "ЖОРАМАЛ"),
    ("dev_months", "Әзірлеу ұзақтығы (MVP + интеграция)", 4, "ай", "ЖОРАМАЛ: ЗС 6 Монте-Карло P85 болжамымен келісілген"),
    ("integration", "МАЖ-пен (Damumed т.б.) интеграция", 1500000, "₸", "ЖОРАМАЛ: API қолжетімділігі расталмаған — RAID R-03"),
    ("training", "Персоналды оқыту (20 тіркеуші × 2 сағ + нұсқаулық)", 300000, "₸", "ЖОРАМАЛ"),
    ("vps_kz", "VPS Қазақстанда (1 vCPU, 2 GB, 15 GB NVMe)", 3950, "₸/ай", "fst.kz «VPS Econom 15C» жарияланған тарифі, 2026-12-03 тексерілді"),
    ("vps_count", "VPS саны (prod + резервтік көшірме)", 2, "дана", "ЖОРАМАЛ: RPO/RTO талабы бойынша (NFR-09)"),
    ("domain_ssl", "Домен + SSL (Let's Encrypt тегін)", 15000, "₸/жыл", "ЖОРАМАЛ: .kz домені"),
    ("support_fte", "Қолдау (әзірлеуші үлесі)", 0.2, "FTE", "ЖОРАМАЛ"),
    ("saas_fee", "Дайын SaaS-жүйенің жазылымы", 150000, "₸/ай", "ЖОРАМАЛ: нарықтағы ұсыныстарды сұрату керек (RFI)"),
    ("saas_setup", "SaaS енгізу + интеграция", 1500000, "₸", "ЖОРАМАЛ"),
    ("discount", "Дисконттау мөлшерлемесі", 0.15, "жылына", "ЖОРАМАЛ: ҚР базалық мөлшерлемесі деңгейінде; nationalbank.kz бойынша тексеру"),
    ("render_web", "Render web service, 1 CPU / 2 GB", 25, "$/ай", "render.com/pricing жарияланған тарифі, 2026-12-03 тексерілді"),
    ("render_pg", "Render Postgres, <1 CPU / 1 GB", 19, "$/ай", "render.com/pricing, 2026-12-03 тексерілді"),
    ("server_capex", "Меншікті сервер (2 дана, бастапқы сатып алу)", 2400000, "₸", "ЖОРАМАЛ: жеткізушіден коммерциялық ұсыныс сұрату"),
    ("colo", "Колокация (2U, ДЦ Қазақстанда)", 30000, "₸/ай", "ЖОРАМАЛ"),
    ("admin_fte", "Жүйелік әкімші үлесі (меншікті инфра)", 0.1, "FTE", "ЖОРАМАЛ"),
    ("admin_salary", "Жүйелік әкімшінің айлық құны", 500000, "₸/ай", "ЖОРАМАЛ"),
    ("reserve_risk", "Тәуекел резерві (бюджеттен)", 0.10, "үлес", "ЗС 7: топ-тәуекелдердің EMV ≈ 1,165 млн ₸ > резерв → демеушімен келісу керек (raid.md)"),
    ("reserve_mgmt", "Басқарушылық резерв", 0.05, "үлес", "Демеушінің шешімімен ғана пайдаланылады"),
]


def style_header(ws, row: int, ncols: int) -> None:
    for c in range(1, ncols + 1):
        cell = ws.cell(row=row, column=c)
        cell.font, cell.fill = HEAD, HEAD_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center")


def widths(ws, values: list[int]) -> None:
    for i, w in enumerate(values, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def build() -> Path:
    wb = Workbook()

    # ---------- 1. Жорамалдар ----------
    ws = wb.active
    ws.title = "Жорамалдар"
    ws.append(["Кілт", "Параметр", "Мәні", "Бірлік", "Дереккөз / мәртебе"])
    style_header(ws, 1, 5)
    ref: dict[str, str] = {}
    for i, (key, name, value, unit, src) in enumerate(ASSUMPTIONS, start=2):
        ws.append([key, name, value, unit, src])
        ws.cell(row=i, column=3).fill = INPUT_FILL
        if unit in ("үлес", "жылына"):
            ws.cell(row=i, column=3).number_format = PCT
        ref[key] = f"Жорамалдар!$C${i}"
    widths(ws, [16, 48, 14, 12, 90])
    ws.freeze_panes = "A2"

    A = ref  # қысқа атау

    # ---------- 2. Пайда (жылдық) ----------
    wb.create_sheet("Пайда")
    ws = wb["Пайда"]
    ws.append(["Пайда бабы", "1-жыл", "2-жыл", "3-жыл", "Формула түсіндірмесі"])
    style_header(ws, 1, 5)
    ws.append(["Онлайн үлесі", f"={A['online_share']}*0.5", f"={A['online_share']}", f"={A['online_share']}",
               "1-жыл — енгізу кезеңі, жартылай"])
    ws.append(["Онлайн жазылулар/жыл", "=" + A["visits_day"] + "*" + A["workdays"] + "*B2",
               "=" + A["visits_day"] + "*" + A["workdays"] + "*C2", "=" + A["visits_day"] + "*" + A["workdays"] + "*D2",
               "күніне жазылу × жұмыс күні × онлайн үлес"])
    cost_min = f"({A['registrar_cost']}/(21*8*60))"
    ws.append(["Тіркеуші уақытын үнемдеу, ₸", f"=B3*{A['min_per_booking']}*{cost_min}",
               f"=C3*{A['min_per_booking']}*{cost_min}", f"=D3*{A['min_per_booking']}*{cost_min}",
               "жазылу × мин × минут құны (айлық құн / 21 күн / 8 сағ / 60 мин)"])
    noshow = f"{A['visits_day']}*{A['workdays']}*({A['noshow_before']}-{A['noshow_after']})*{A['slot_value']}"
    ws.append(["Келмеуді азайту (босаған слоттар), ₸", f"={noshow}*0.5", f"={noshow}", f"={noshow}",
               "барлық жазылу × (no-show дейін − кейін) × слот құны; 1-жылы 50 %"])
    ws.append(["Барлық пайда, ₸", "=B4+B5", "=C4+C5", "=D4+D5", ""])
    for r in range(4, 7):
        for c in range(2, 5):
            ws.cell(row=r, column=c).number_format = MONEY
    for c in range(2, 5):
        ws.cell(row=2, column=c).number_format = PCT
        ws.cell(row=3, column=c).number_format = "#,##0"
        ws.cell(row=6, column=c).font = TOTAL
    widths(ws, [40, 16, 16, 16, 70])

    # ---------- 3. TCO 3 жыл, үш нұсқа ----------
    ws = wb.create_sheet("TCO_3жыл")
    ws.append(["Бап", "0-жыл (CAPEX)", "1-жыл", "2-жыл", "3-жыл", "Барлығы 3 жыл", "Түрі"])
    style_header(ws, 1, 7)
    ws.append(["A. Ештеңе істемеу (қазіргі жағдай)", 0, 0, 0, 0, "=SUM(B2:E2)", "базалық сызық"])
    ws.append(["B. Өз жүйеміз — ашық стек (MedQueue)", None, None, None, None, None, ""])
    dev = f"({A['dev_salary']}+{A['pm_salary']}*0.5+{A['qa_salary']}*0.5)*{A['dev_months']}"
    rows_b = [
        ("  Әзірлеу (dev 1 + PM 0.5 + QA 0.5)", f"={dev}", 0, 0, 0, "CAPEX"),
        ("  МАЖ интеграциясы", f"={A['integration']}", 0, 0, 0, "CAPEX"),
        ("  Персоналды оқыту", f"={A['training']}", 0, 0, 0, "CAPEX"),
        ("  Инфрақұрылым: VPS ҚР + домен", 0, *[f"={A['vps_kz']}*{A['vps_count']}*12+{A['domain_ssl']}"] * 3, "OPEX"),
        ("  Лицензиялар (Flask, SQLite/PostgreSQL, Uptime Kuma — ашық БҚ)", 0, 0, 0, 0, "OPEX"),
        ("  Қолдау және дамыту", 0, *[f"={A['support_fte']}*{A['dev_salary']}*12"] * 3, "OPEX"),
        ("  Деректерді көшіру / пайдаланудан шығару", 0, 0, 0, 200000, "OPEX (ЖОРАМАЛ)"),
    ]
    start_b = ws.max_row + 1
    for name, y0, y1, y2, y3, kind in rows_b:
        r = ws.max_row + 1
        ws.append([name, y0, y1, y2, y3, f"=SUM(B{r}:E{r})", kind])
    end_b = ws.max_row
    ws.append(["B. Барлығы", *[f"=SUM({c}{start_b}:{c}{end_b})" for c in "BCDEF"], ""])
    total_b = ws.max_row
    ws.append(["C. Дайын SaaS сатып алу", None, None, None, None, None, ""])
    start_c = ws.max_row + 1
    ws.append(["  Енгізу + интеграция", f"={A['saas_setup']}", 0, 0, 0, f"=SUM(B{start_c}:E{start_c})", "CAPEX"])
    ws.append(["  Жазылым", 0, *[f"={A['saas_fee']}*12"] * 3, f"=SUM(B{start_c + 1}:E{start_c + 1})", "OPEX"])
    ws.append(["  Персоналды оқыту", f"={A['training']}", 0, 0, 0, f"=SUM(B{start_c + 2}:E{start_c + 2})", "CAPEX"])
    ws.append(["C. Барлығы", *[f"=SUM({c}{start_c}:{c}{start_c + 2})" for c in "BCDEF"], ""])
    total_c = ws.max_row
    for row in ws.iter_rows(min_row=2, min_col=2, max_col=6):
        for cell in row:
            cell.number_format = MONEY
    for r in (total_b, total_c):
        for c in range(1, 7):
            ws.cell(row=r, column=c).font = TOTAL
    widths(ws, [58, 16, 14, 14, 14, 16, 16])

    # ---------- 4. ROI, өтелу, NPV, сезімталдық ----------
    ws = wb.create_sheet("ROI_сезімталдық")
    ws.append(["Көрсеткіш", "B. Өз жүйеміз", "C. SaaS", "Формула"])
    style_header(ws, 1, 4)
    ben = "SUM(Пайда!B6:D6)"
    ws.append(["3 жылдағы пайда", f"={ben}", f"={ben}", "Пайда!B6:D6 қосындысы"])
    ws.append(["3 жылдағы TCO", f"=TCO_3жыл!F{total_b}", f"=TCO_3жыл!F{total_c}", ""])
    ws.append(["ROI", "=(B2-B3)/B3", "=(C2-C3)/C3", "(пайда − шығын) / шығын"])

    def npv(total_row: int, mult_cost: str = "1", mult_ben: str = "1") -> str:
        parts = [f"-TCO_3жыл!B{total_row}*{mult_cost}"]
        for i, col in enumerate("CDE", start=1):
            bcol = "BCD"[i - 1]
            parts.append(f"(Пайда!{bcol}6*{mult_ben}-TCO_3жыл!{col}{total_row}*{mult_cost})/(1+{A['discount']})^{i}")
        return "=" + "+".join(parts)

    ws.append(["NPV (3 жыл)", npv(total_b), npv(total_c), "Σ (пайда_t − шығын_t)/(1+r)^t, t=0..3"])

    def payback(total_row: int) -> str:
        # жинақталған ақша ағыны алғаш оң болатын жыл (жылдың үлесімен)
        cf0 = f"(-TCO_3жыл!B{total_row})"
        cf1 = f"(Пайда!B6-TCO_3жыл!C{total_row})"
        cf2 = f"(Пайда!C6-TCO_3жыл!D{total_row})"
        cf3 = f"(Пайда!D6-TCO_3жыл!E{total_row})"
        c1, c2, c3 = f"({cf0}+{cf1})", f"({cf0}+{cf1}+{cf2})", f"({cf0}+{cf1}+{cf2}+{cf3})"
        return (f'=IF({c1}>=0,-{cf0}/{cf1},IF({c2}>=0,1+(-{c1})/{cf2},IF({c3}>=0,2+(-{c2})/{cf3},"3 жылдан астам")))')

    ws.append(["Өтелу мерзімі, жыл", payback(total_b), payback(total_c), "жинақталған ақша ағыны ≥ 0 болатын сәт"])
    ws.append([])
    ws.append(["Сезімталдық талдауы (B нұсқасы)", "ROI", "NPV", ""])
    style_header(ws, ws.max_row, 4)
    scen = [("Базалық сценарий", "1", "1"), ("Шығындар +30 %", "1.3", "1"),
            ("Әсердің тек 50 %-ы орындалды", "1", "0.5"), ("Екеуі қатар (+30 % шығын, 50 % әсер)", "1.3", "0.5")]
    for name, mc, mb in scen:
        roi = f"=({ben}*{mb}-TCO_3жыл!F{total_b}*{mc})/(TCO_3жыл!F{total_b}*{mc})"
        ws.append([name, roi, npv(total_b, mc, mb), f"шығын × {mc}, пайда × {mb}"])
    for r in range(2, ws.max_row + 1):
        for c in (2, 3):
            cell = ws.cell(row=r, column=c)
            label = ws.cell(row=r, column=1).value or ""
            if r == 4 or (r > 8 and c == 2):
                cell.number_format = PCT
            elif "Өтелу" in label:
                cell.number_format = "0.00"
            else:
                cell.number_format = MONEY
    widths(ws, [44, 18, 18, 52])

    # ---------- 5. Бюджет 12 ай (ЗС 8) ----------
    ws = wb.create_sheet("Бюджет_12ай")
    months = [f"{m}-ай" for m in range(1, 13)]
    ws.append(["Бап"] + months + ["Барлығы"])
    style_header(ws, 1, 14)
    dev_m = A["dev_months"]

    def month_formula(col_idx: int, expr_dev: str, expr_ops: str) -> str:
        return f"=IF({col_idx}<={dev_m},{expr_dev},{expr_ops})"

    lines = [
        ("Әзірлеуші", lambda m: month_formula(m, A["dev_salary"], f"{A['support_fte']}*{A['dev_salary']}")),
        ("PM/BA (0.5 FTE)", lambda m: month_formula(m, f"{A['pm_salary']}*0.5", "0")),
        ("QA (0.5 FTE)", lambda m: month_formula(m, f"{A['qa_salary']}*0.5", "0")),
        ("МАЖ интеграциясы", lambda m: f"=IF({m}={dev_m},{A['integration']},0)"),
        ("Оқыту", lambda m: f"=IF({m}={dev_m},{A['training']},0)"),
        ("Инфрақұрылым (VPS ҚР)", lambda m: f"={A['vps_kz']}*{A['vps_count']}"),
        ("Домен + SSL", lambda m: f"=IF({m}=1,{A['domain_ssl']},0)"),
        ("Лицензиялар", lambda m: "=0"),
    ]
    first = ws.max_row + 1
    for name, f in lines:
        r = ws.max_row + 1
        ws.append([name] + [f(m) for m in range(1, 13)] + [f"=SUM(B{r}:M{r})"])
    last = ws.max_row
    ws.append(["Жиыны (резервсіз)"] + [f"=SUM({get_column_letter(c)}{first}:{get_column_letter(c)}{last})"
                                        for c in range(2, 15)])
    sub = ws.max_row
    ws.append(["Тәуекел резерві"] + [f"={get_column_letter(c)}{sub}*{A['reserve_risk']}" for c in range(2, 15)])
    ws.append(["Басқарушылық резерв"] + [f"={get_column_letter(c)}{sub}*{A['reserve_mgmt']}" for c in range(2, 15)])
    ws.append(["БЮДЖЕТ БАРЛЫҒЫ"] + [f"=SUM({get_column_letter(c)}{sub}:{get_column_letter(c)}{sub + 2})"
                                     for c in range(2, 15)])
    grand = ws.max_row
    ws.append(["Тексеру: баптар қосындысы = жол қосындысы", f'=IF(ABS(N{sub}-SUM(B{sub}:M{sub}))<1,"OK","ҚАТЕ")'])
    for row in ws.iter_rows(min_row=2, max_row=grand, min_col=2, max_col=14):
        for cell in row:
            cell.number_format = '#,##0'
    for c in range(1, 15):
        ws.cell(row=grand, column=c).font = TOTAL
    widths(ws, [34] + [11] * 12 + [14])

    # ---------- 6. Юнит-экономика ----------
    ws = wb.create_sheet("Юнит_экономика")
    ws.append(["Көрсеткіш", "Мәні", "Формула"])
    style_header(ws, 1, 3)
    ws.append(["Айлық OPEX (пайдалану кезеңі, 5–12 ай орташа)", f"=AVERAGE(Бюджет_12ай!F{sub}:M{sub})",
               "резервсіз айлық шығын"])
    ws.append(["Онлайн жазылулар/ай (2-жыл деңгейі)", f"={A['visits_day']}*{A['online_share']}*21", "күніне × үлес × 21"])
    ws.append(["Бір жазылудың құны, ₸", "=B2/B3", "OPEX / жазылу"])
    ws.append(["Бір жазылудың пайдасы, ₸", f"={A['min_per_booking']}*{cost_min}", "тіркеуші уақытын үнемдеу ғана"])
    ws.append(["Тепе-теңдік: жазылулар/ай", "=B2/B5", "OPEX / бір жазылудың пайдасы"])
    ws.append(["Тепе-теңдік: жазылулар/күн", "=B6/21", ""])
    ws.append(["Айына бір белсенді пайдаланушыға шаққандағы құн, ₸", "=B2/(B3/1.3)",
               "ЖОРАМАЛ: бір пациент айына орта есеппен 1.3 рет жазылады"])
    ws.append(["Тепе-теңдік: белсенді пайдаланушылар/ай", "=B6/1.3", ""])
    for r in range(2, 10):
        ws.cell(row=r, column=2).number_format = '#,##0.0'
    widths(ws, [52, 16, 50])

    # ---------- 7. Хостинг 3 жыл (ЗС 8 п.4) ----------
    ws = wb.create_sheet("Хостинг_3жыл")
    ws.append(["Нұсқа", "Бастапқы", "Айлық", "3 жыл барлығы", "ДД локализациясы (94-V Заң)", "Ескерту"])
    style_header(ws, 1, 6)
    ws.append(["1. Жария бұлт: Render (web 1 CPU + Postgres)", 0, f"=({A['render_web']}+{A['render_pg']})*{A['usd']}",
               "=B2+C2*36", "СӘЙКЕС ЕМЕС — сервер ҚР-дан тыс", "Демо/стейджинг үшін ғана; prod-та ҚР-дағы бұлт аймағы қажет"])
    ws.append(["2. Меншікті инфрақұрылым (2 сервер, колокация)", f"={A['server_capex']}",
               f"={A['colo']}+{A['admin_fte']}*{A['admin_salary']}", "=B3+C3*36", "Сәйкес", "Жабдықтың тозуы, қосалқы бөлшектер ескерілмеген"])
    ws.append(["3. ҚР-дағы жалға алынған VPS + ашық стек", 0,
               f"={A['vps_kz']}*{A['vps_count']}+{A['admin_fte']}*{A['admin_salary']}*0.5", "=B4+C4*36", "Сәйкес",
               "ҰСЫНЫЛАДЫ: ең арзан әрі заңға сәйкес"])
    for r in range(2, 5):
        for c in (2, 3, 4):
            ws.cell(row=r, column=c).number_format = MONEY
    widths(ws, [50, 14, 14, 16, 32, 58])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)
    return OUT


if __name__ == "__main__":
    print(build())
