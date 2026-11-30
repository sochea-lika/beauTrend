# """JSON API backed by PostgreSQL or the project CSV/XLSX dataset."""
# from __future__ import annotations

# import csv
# import datetime as dt
# import json
# import os
# import posixpath
# import re
# import zipfile
# from threading import Lock
# from collections import defaultdict
# from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
# from pathlib import Path
# from urllib.parse import parse_qs, urlparse
# from xml.etree import ElementTree as ET

# ROOT = Path(__file__).resolve().parent.parent


# def load_local_env():
#     """Load local Neon variables without overriding the hosting environment."""
#     for env_path in (ROOT / ".env", ROOT / ".env.local"):
#         if not env_path.is_file():
#             continue
#         for line in env_path.read_text(encoding="utf-8-sig").splitlines():
#             line = line.strip()
#             if not line or line.startswith("#"):
#                 continue
#             if line.startswith("export "):
#                 line = line[7:].lstrip()
#             key, separator, value = line.partition("=")
#             key = key.strip()
#             value = value.strip()
#             if separator and key and key not in os.environ:
#                 if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
#                     value = value[1:-1]
#                 os.environ[key] = value


# load_local_env()
# DATA_DIR = Path(os.environ.get("DATASET_DIR", ROOT / "dataset"))
# PORT = int(os.environ.get("PORT", "8000"))
# FILES = {
#     "South Korea": "korean_cleaned_updated.csv",
#     "Malaysia": "malaysia_clean_updated.xlsx",
#     "Singapore": "singapore_clean_updated.xlsx",
#     "Thailand": "thailand_clean_updated.xlsx",
# }
# MAIN_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
# REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
# PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
# DATA = None
# DATA_LOCK = Lock()


# def norm(value):
#     return re.sub(r"[^a-z0-9]", "", str(value or "").strip().lower())


# def col_index(reference):
#     letters = re.match(r"[A-Z]+", reference.upper())
#     if not letters:
#         return 0
#     number = 0
#     for char in letters.group(0):
#         number = number * 26 + ord(char) - 64
#     return number - 1


# def read_xlsx(path):
#     """Read the first worksheet using Python's standard ZIP/XML libraries."""
#     with zipfile.ZipFile(path) as book:
#         workbook = ET.fromstring(book.read("xl/workbook.xml"))
#         relationships = ET.fromstring(book.read("xl/_rels/workbook.xml.rels"))
#         rel_map = {item.attrib["Id"]: item.attrib["Target"] for item in relationships.findall(f"{{{PKG_REL_NS}}}Relationship")}
#         sheet = workbook.find(f"{{{MAIN_NS}}}sheets/{{{MAIN_NS}}}sheet")
#         if sheet is None:
#             return
#         target = rel_map[sheet.attrib[f"{{{REL_NS}}}id"]]
#         sheet_path = posixpath.normpath(target.lstrip("/") if target.startswith("/") else posixpath.join("xl", target))
#         shared = []
#         if "xl/sharedStrings.xml" in book.namelist():
#             strings = ET.fromstring(book.read("xl/sharedStrings.xml"))
#             shared = ["".join(node.text or "" for node in item.iter(f"{{{MAIN_NS}}}t")) for item in strings.findall(f"{{{MAIN_NS}}}si")]
#         root = ET.fromstring(book.read(sheet_path))
#         rows = root.find(f"{{{MAIN_NS}}}sheetData")
#         if rows is None:
#             return
#         headers = None
#         for row in rows.findall(f"{{{MAIN_NS}}}row"):
#             values = {}
#             for cell in row.findall(f"{{{MAIN_NS}}}c"):
#                 index = col_index(cell.attrib.get("r", "A1"))
#                 kind = cell.attrib.get("t")
#                 if kind == "inlineStr":
#                     value = "".join(node.text or "" for node in cell.iter(f"{{{MAIN_NS}}}t"))
#                 else:
#                     item = cell.find(f"{{{MAIN_NS}}}v")
#                     value = item.text if item is not None else ""
#                     if kind == "s" and value:
#                         value = shared[int(value)]
#                 values[index] = value
#             if headers is None:
#                 max_index = max(values, default=-1)
#                 headers = [str(values.get(index, "")).strip() for index in range(max_index + 1)]
#                 continue
#             record = {header: values.get(index, "") for index, header in enumerate(headers) if header}
#             if record:
#                 yield record


# def parse_date(value, country):
#     if isinstance(value, (int, float)):
#         try:
#             return (dt.datetime(1899, 12, 30) + dt.timedelta(days=float(value))).date()
#         except (OverflowError, ValueError):
#             return None
#     text = str(value or "").strip()
#     if not text:
#         return None
#     if re.fullmatch(r"\d{4,6}(?:\.\d+)?", text):
#         try:
#             serial = float(text)
#             if 20000 <= serial <= 80000:
#                 return (dt.datetime(1899, 12, 30) + dt.timedelta(days=serial)).date()
#         except (OverflowError, ValueError):
#             return None
#     formats = ["%Y-%m-%d", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S", "%d-%m-%Y", "%d/%m/%Y", "%m/%d/%Y"]
#     if country == "South Korea":
#         formats.insert(0, "%y-%m-%d")
#     for fmt in formats:
#         try:
#             return dt.datetime.strptime(text[:19], fmt).date()
#         except ValueError:
#             continue
#     try:
#         return dt.date.fromisoformat(text[:10])
#     except ValueError:
#         return None


# def number(value):
#     if value is None or str(value).strip() == "":
#         return None
#     try:
#         return float(re.sub(r"[^0-9.\-]", "", str(value)))
#     except ValueError:
#         return None


# def lookup(row, *candidates):
#     columns = {norm(name): value for name, value in row.items()}
#     for candidate in candidates:
#         if norm(candidate) in columns:
#             return columns[norm(candidate)]
#     return None


# def load_source_data():
#     """Parse and normalize the source CSV/XLSX files for database import or local fallback."""
#     result = []
#     for country, filename in FILES.items():
#         path = DATA_DIR / filename
#         if not path.exists():
#             raise FileNotFoundError(f"Dataset file not found: {path}")
#         records = read_xlsx(path) if path.suffix.lower() == ".xlsx" else csv.DictReader(path.open(encoding="utf-8-sig", newline=""))
#         for source in records:
#             product = str(lookup(source, "Product_Name", "Product Name", "Product") or "").strip()
#             date = parse_date(lookup(source, "Date", "Effective Date"), country)
#             if not product or date is None:
#                 continue
#             result.append({
#                 "country": country, "date": date, "product": product,
#                 "brand": lookup(source, "Brand") or None,
#                 "category": str(lookup(source, "Subcategory", "Category") or "Uncategorized").strip() or "Uncategorized",
#                 "price": number(lookup(source, "Price_USD", "Price", "Price USD")),
#                 "units_sold": number(lookup(source, "Units_Sold", "unit_sold", "Units Sold")),
#                 "quantity": number(lookup(source, "quantity", "Quantity")),
#             })
#     return result


# def load_data():
#     """Load normalized rows from PostgreSQL when configured, otherwise source files."""
#     global DATA
#     with DATA_LOCK:
#         if DATA is not None:
#             return DATA
#         database_url = os.environ.get("DATABASE_URL")
#         if not database_url:
#             DATA = load_source_data()
#             return DATA

#         try:
#             import psycopg
#         except ImportError as error:
#             raise RuntimeError("DATABASE_URL is set but psycopg is missing. Install backend/requirements.txt.") from error

#         with psycopg.connect(database_url) as connection:
#             with connection.cursor() as cursor:
#                 cursor.execute(
#                     "SELECT country, date, product, brand, category, price, units_sold, quantity "
#                     "FROM beauty_sales ORDER BY id"
#                 )
#                 DATA = [
#                     {
#                         "country": row[0], "date": row[1], "product": row[2], "brand": row[3],
#                         "category": row[4], "price": float(row[5]) if row[5] is not None else None,
#                         "units_sold": float(row[6]) if row[6] is not None else None,
#                         "quantity": float(row[7]) if row[7] is not None else None,
#                     }
#                     for row in cursor.fetchall()
#                 ]
#         if not DATA:
#             raise RuntimeError("PostgreSQL table beauty_sales is empty. Run python import_dataset.py first.")
#         return DATA


# def db_rows(sql, params=()):
#     """Aggregate in Postgres and return only rows needed by the API."""
#     import psycopg
#     with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
#         with connection.cursor() as cursor:
#             cursor.execute(sql, params)
#             return cursor.fetchall()


# def db_filter(query, trend_search=False):
#     clauses, params = [], []
#     country = query.get("country", [None])[0]
#     category = query.get("category", [None])[0]
#     search = query.get("search", [None])[0]
#     if country:
#         if country not in FILES:
#             raise ApiError(404, f"Unknown country: {country}")
#         clauses.append("country = %s"); params.append(country)
#     if category:
#         clauses.append("LOWER(category) = LOWER(%s)"); params.append(category)
#     if search:
#         pattern = f"%{search}%"
#         if trend_search:
#             clauses.append("(product ILIKE %s OR category ILIKE %s OR country ILIKE %s)")
#             params.extend((pattern, pattern, pattern))
#         else:
#             clauses.append("product ILIKE %s"); params.append(pattern)
#     return (" WHERE " + " AND ".join(clauses) if clauses else ""), params


# def db_countries():
#     rows = db_rows("SELECT country, COUNT(*), MIN(date), MAX(date) FROM beauty_sales GROUP BY country")
#     values = {r[0]: r for r in rows}
#     return [{"name": name, "records": int(values[name][1]) if name in values else 0,
#              "date_from": date_text(values[name][2]) if name in values else None,
#              "date_to": date_text(values[name][3]) if name in values else None}
#             for name in FILES]


# def db_categories(query):
#     where, params = db_filter(query)
#     rows = db_rows(f"SELECT category, COUNT(*), COUNT(DISTINCT product) FROM beauty_sales{where} "
#                    "GROUP BY category ORDER BY COUNT(*) DESC, category", params)
#     return [{"category": r[0], "records": int(r[1]), "products": int(r[2])} for r in rows]




# def db_products(query):
#     where, params = db_filter(query)
#     limit = min(1000, max(1, int(query.get("limit", ["100"])[0])))
#     offset = max(0, int(query.get("offset", ["0"])[0]))
#     order = "records DESC, product" if query.get("sort", ["units_sold"])[0] == "records" else "units_sold DESC NULLS LAST, product"
#     total = db_rows("SELECT COUNT(*) FROM (SELECT country,product,brand,category FROM beauty_sales"
#                     f"{where} GROUP BY country,product,brand,category) grouped_products", params)[0][0]
#     rows = db_rows("SELECT country,product,brand,category,COUNT(*) AS records,SUM(units_sold) AS units_sold,COUNT(units_sold),"
#                    "SUM(quantity) AS quantity,COUNT(quantity),AVG(price) AS average_price,COUNT(price),MAX(date) AS latest_date "
#                    f"FROM beauty_sales{where} GROUP BY country,product,brand,category "
#                    f"ORDER BY {order} LIMIT %s OFFSET %s", [*params,limit,offset])
#     return {"total":int(total),"limit":limit,"offset":offset,"items":[
#       {"country":r[0],"product":r[1],"brand":r[2],"category":r[3],"records":int(r[4]),
#        "units_sold":round_num(float(r[5])) if r[6] else None,
#        "quantity":round_num(float(r[7])) if r[8] else None,
#        "average_price":round_num(float(r[9])) if r[10] else None,"latest_date":date_text(r[11])}
#       for r in rows]}


# def db_series(query):
#     country=query.get("country",[None])[0]
#     product=query.get("product",[None])[0]
#     category=query.get("category",[None])[0]
#     interval=query.get("interval",["month"])[0]
#     if not country or not product: raise ApiError(400,"country and product query parameters are required")
#     if country not in FILES: raise ApiError(404,f"Unknown country: {country}")
#     if interval not in ("day","week","month","year"): raise ApiError(400,"interval must be day, week, month, or year")
#     clauses=["country=%s","LOWER(product)=LOWER(%s)"]; params=[country,product]
#     if category: clauses.append("LOWER(category)=LOWER(%s)"); params.append(category)
#     where=" WHERE "+" AND ".join(clauses)
#     latest=db_rows(f"SELECT MAX(date) FROM beauty_sales{where}",params)[0][0]
#     if latest is None: raise ApiError(404,"No matching product data for this country")
#     if interval=="week":
#         last=latest-dt.timedelta(days=latest.weekday()); first=last-dt.timedelta(weeks=8)
#         rows=db_rows("SELECT date_trunc('week',date)::date,COUNT(*),COALESCE(SUM(units_sold),0) "
#                      f"FROM beauty_sales{where} AND date >= %s AND date < %s "
#                      "GROUP BY date_trunc('week',date)::date",[ *params,first,last+dt.timedelta(days=7)])
#         totals={r[0]:(int(r[1]),float(r[2])) for r in rows}
#         points=[]
#         for i in range(9):
#             day=first+dt.timedelta(weeks=i); records,units=totals.get(day,(0,0))
#             points.append({"period":f"W{i+1}","records":records,"units_sold":round_num(units)})
#         return {"country":country,"product":product,"interval":interval,"points":points}
#     trunc=interval
#     rows=db_rows(f"SELECT date_trunc('{trunc}',date)::date,COUNT(*),SUM(units_sold),COUNT(units_sold),"
#                  "SUM(quantity),COUNT(quantity),AVG(price),COUNT(price) "
#                  f"FROM beauty_sales{where} GROUP BY date_trunc('{trunc}',date)::date "
#                  f"ORDER BY date_trunc('{trunc}',date)::date",params)
#     points=[{"period":date_text(r[0]),"records":int(r[1]),
#              "units_sold":round_num(float(r[2])) if r[3] else None,
#              "quantity":round_num(float(r[4])) if r[5] else None,
#              "average_price":round_num(float(r[6])) if r[7] else None} for r in rows]
#     return {"country":country,"product":product,"interval":interval,"points":points}


# def db_market_comparison(query):
#     product=query.get("product",[None])[0]
#     category=query.get("category",[None])[0]
#     country_filter=query.get("country",[None])[0]
#     if not product and not category:
#         raise ApiError(400,"category is required")
#     if country_filter and country_filter not in FILES:
#         raise ApiError(404,f"Unknown country: {country_filter}")
#     try:
#         months=max(1,min(36,int(query.get("months",["6"])[0])))
#     except ValueError:
#         raise ApiError(400,"months must be a number from 1 to 36")

#     clauses=[]; params=[]
#     if product:
#         clauses.append("LOWER(product)=LOWER(%s)"); params.append(product)
#     if category:
#         category_groups = {
#             "skincare": ["Skincare", "Serum", "Moisturizer", "Cleanser", "Facial Cleanser", "Face Wash", "Face Mask", "Sunscreen", "Face Oil", "Toner", "Essence", "Exfoliator", "Eye Care", "Eye Cream"],
#             "makeup": ["Face Makeup", "Lip", "Eye Makeup", "Face Powder", "Eyeshadow", "Blush", "Foundation", "Eyeliner", "Mascara", "Lipstick", "Concealer", "Lip Tint", "Lip Gloss", "Lip Care", "Lip Balm", "Cushion", "Bronzer & Contour", "Highlighter", "Eyebrow", "Eyebrow Pencil", "Makeup Remover", "Makeup Tools", "Setting Spray", "Primer", "Nail", "Nail Care", "Nail Polish"],
#             "hair care": ["Hair Care", "Hair Color", "Hair Treatment", "Hair Styling", "Hair Mask", "Hair Oil", "Hair Serum", "Shampoo", "Conditioner"],
#             "fragrance": ["Perfume", "Fragrance", "Body Mist"],
#             "body care": ["Bath & Body", "Body Wash", "Body Lotion", "Soap", "Hand Cream", "Deodorant", "Oral Care", "Toothpaste", "Feminine Care", "Baby Care", "Foot Care", "Wipes", "Shaving"],
#         }
#         group = category_groups.get(category.strip().lower()) if not product else None
#         if group:
#             clauses.append("category = ANY(%s)"); params.append(group)
#         else:
#             clauses.append("LOWER(category)=LOWER(%s)"); params.append(category)
#     if country_filter:
#         clauses.append("country=%s"); params.append(country_filter)
#     rows=db_rows(
#         "SELECT country,date_trunc('month',date)::date,COALESCE(SUM(units_sold),0),COUNT(*),"
#         "SUM(price),COUNT(price) FROM beauty_sales WHERE "+" AND ".join(clauses)+
#         " GROUP BY country,date_trunc('month',date)::date",
#         params,
#     )
#     by_country=defaultdict(list)
#     for row in rows: by_country[row[0]].append(row)
#     markets=[]
#     for country in ([country_filter] if country_filter else FILES.keys()):
#         grouped=by_country.get(country,[])
#         if not grouped:
#             markets.append({"name":country,"code":country_code(country),"units_sold":0,"records":0,
#                             "average_price":None,"growth":0,"score":0})
#             continue
#         latest=max(row[1] for row in grouped)
#         cutoff_year,cutoff_month=month_shift(latest.year,latest.month,-(months-1))
#         included=[row for row in grouped if (row[1].year,row[1].month)>=(cutoff_year,cutoff_month)]
#         monthly={(row[1].year,row[1].month):float(row[2]) for row in included}
#         last=max(monthly)
#         growth=growth_percent(monthly[last],monthly.get(previous_month(*last),0))
#         price_count=sum(int(row[5]) for row in included)
#         price_total=sum(float(row[4] or 0) for row in included)
#         markets.append({
#             "name":country,"code":country_code(country),
#             "units_sold":round_num(sum(float(row[2]) for row in included)),
#             "records":sum(int(row[3]) for row in included),
#             "average_price":round_num(price_total/price_count) if price_count else None,
#             "growth":growth,"score":0,
#         })
#     maximum=max((row["units_sold"] or 0 for row in markets),default=0)
#     for market in markets:
#         market["score"]=round((market["units_sold"] or 0)/maximum*100) if maximum else 0
#         market["status"]="Fast rising" if market["growth"]>=20 else "Growing" if market["growth"]>0 else "Stable or cooling"
#     return {"product":product,"category":category,"months":months,"markets":markets}


# def db_trends(query):
#     where, params = db_filter(query, trend_search=True)
#     recent_clause = "date >= (date_trunc('month', (SELECT MAX(date) FROM beauty_sales)) - INTERVAL '2 months')"
#     where += (" AND " if where else " WHERE ") + recent_clause
#     limit = min(1000, max(1, int(query.get("limit", ["500"])[0])))
#     sql = (
#         "SELECT product, category, country, date_trunc('month', date)::date, "
#         "COALESCE(SUM(units_sold), 0), COUNT(*), MAX(date) "
#         f"FROM beauty_sales{where} "
#         "GROUP BY product, category, country, date_trunc('month', date)::date"
#     )
#     import psycopg
#     with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
#         with connection.cursor() as cursor:
#             cursor.execute("SET LOCAL work_mem = '64MB'")
#             cursor.execute(sql, params)
#             rows = cursor.fetchall()

#     grouped = {}
#     for product, category, country, month, units, count, latest_day in rows:
#         key = (product, category, country)
#         item = grouped.setdefault(key, {"months": {}, "records": 0, "latest": latest_day})
#         item["months"][(month.year, month.month)] = (float(units), int(count))
#         item["records"] += int(count)
#         item["latest"] = max(item["latest"], latest_day)

#     candidates = []
#     for (product, category, country), item in grouped.items():
#         monthly = item["months"]
#         latest_key = max(monthly)
#         latest_units = monthly[latest_key][0]
#         previous_units = monthly.get(previous_month(*latest_key), (0, 0))[0]
#         growth = growth_percent(latest_units, previous_units)
#         history = [monthly.get(month_shift(*latest_key, offset), (0, 0))[0] for offset in range(-8, 1)]
#         candidates.append({
#             "product": product, "category": category, "country": country,
#             "latest": latest_units, "growth": growth, "history": history,
#             "records": item["records"], "date": item["latest"],
#         })

#     markets = defaultdict(list)
#     for item in candidates:
#         markets[(item["product"], item["category"])].append(item)
#     for peers in markets.values():
#         max_units = max((peer["latest"] for peer in peers), default=0)
#         leader = max(peers, key=lambda peer: (peer["latest"], peer["country"]))["country"]
#         for peer in peers:
#             peer["market_max"] = max_units
#             peer["leader"] = leader
#             peer["market_scores"] = [
#                 {"country": other["country"], "score": round(other["latest"] / max_units * 100) if max_units else 0}
#                 for other in peers
#             ]
#             peer["country_growth"] = [
#                 {"country": other["country"], "score": round(other["latest"] / max_units * 100) if max_units else 0,
#                  "growth": other["growth"]}
#                 for other in peers
#             ]
#             peer["signal"] = "rising" if peer["growth"] > 0 else "cooling"

#     total = len(candidates)
#     candidates.sort(key=lambda item: (-item["latest"], item["product"], item["country"]))
#     half = (limit + 1) // 2
#     selected = [item for item in candidates if item["signal"] == "rising"][:half]
#     selected += [item for item in candidates if item["signal"] == "cooling"][:half]
#     used = {(item["product"], item["category"], item["country"]) for item in selected}
#     if len(selected) < limit:
#         selected.extend(item for item in candidates
#                         if (item["product"], item["category"], item["country"]) not in used
#                         and len(selected) < limit)
#     selected.sort(key=lambda item: (item["signal"] != "rising", -item["latest"], item["product"], item["country"]))

#     # The initial ranking only scans the latest three months. Fetch long history
#     # only for the selected products so the dashboard graph remains complete.
#     product_names = list({item["product"] for item in selected})
#     histories = {}
#     if product_names:
#         history_where, history_params = db_filter(query, trend_search=True)
#         history_where += (" AND " if history_where else " WHERE ") + "product = ANY(%s)"
#         history_rows = db_rows(
#             "SELECT product, category, country, date_trunc('month', date)::date, "
#             "COALESCE(SUM(units_sold), 0), COUNT(*), MAX(date) "
#             f"FROM beauty_sales{history_where} "
#             "GROUP BY product, category, country, date_trunc('month', date)::date",
#             [*history_params, product_names],
#         )
#         for product, category, country, month, units, count, latest_day in history_rows:
#             key = (product, category, country)
#             history = histories.setdefault(key, {"months": {}, "records": 0, "latest": latest_day})
#             history["months"][(month.year, month.month)] = (float(units), int(count))
#             history["records"] += int(count)
#             history["latest"] = max(history["latest"], latest_day)
#         for item in selected:
#             history = histories.get((item["product"], item["category"], item["country"]))
#             if history:
#                 latest_key = max(history["months"])
#                 item["history"] = [history["months"].get(month_shift(*latest_key, offset), (0, 0))[0]
#                                    for offset in range(-8, 1)]
#                 item["records"] = history["records"]
#                 item["date"] = history["latest"]

#     trends = [{
#         "id": f"{item['country'].lower().replace(' ', '-')}-{norm(item['category'])}-{norm(item['product'])}",
#         "name": item["product"], "category": item["category"], "market": item["leader"],
#         "signal": item["signal"], "change": f"{item['growth']:+d}%", "growth": item["growth"],
#         "score": round(item["latest"] / item["market_max"] * 100) if item["market_max"] else 0,
#         "unitsSold": item["latest"], "history": item["history"],
#         "latestDate": date_text(item["date"]), "country": item["country"],
#         "marketScores": item["market_scores"], "countryGrowth": item["country_growth"],
#         "summary": f"{item['latest']:,.0f} units were recorded in {item['country']}'s latest dataset month.",
#         "whyItMatters": f"This {item['category'].lower()} product has {item['records']:,} dated sales records in {item['country']}.",
#         "cambodiaOpportunity": "Cambodia is not included in these source files. Validate regional patterns with local sales data before making a stocking decision.",
#     } for item in selected]
#     return {"count": total, "returned": len(trends), "trends": trends}


# def filtered(query):
#     rows = load_data()
#     country = query.get("country", [None])[0]
#     category = query.get("category", [None])[0]
#     search = query.get("search", [None])[0]
#     if country and country not in FILES:
#         raise ApiError(404, f"Unknown country: {country}")
#     if country:
#         rows = [row for row in rows if row["country"] == country]
#     if category:
#         rows = [row for row in rows if row["category"].casefold() == category.casefold()]
#     if search:
#         rows = [row for row in rows if search.casefold() in row["product"].casefold()]
#     return rows


# def round_num(value):
#     return round(value, 2) if value is not None else None


# def date_text(value):
#     return value.isoformat() if value else None


# def aggregate(rows, key_func):
#     groups = {}
#     for row in rows:
#         key = key_func(row)
#         group = groups.get(key)
#         if group is None:
#             group = {"sample": row, "records": 0, "units_sold": 0, "sales_count": 0, "quantity": 0, "quantity_count": 0, "price": 0, "price_count": 0, "latest": None}
#             groups[key] = group
#         group["records"] += 1
#         if row["units_sold"] is not None:
#             group["units_sold"] += row["units_sold"]
#             group["sales_count"] += 1
#         if row["quantity"] is not None:
#             group["quantity"] += row["quantity"]
#             group["quantity_count"] += 1
#         if row["price"] is not None:
#             group["price"] += row["price"]
#             group["price_count"] += 1
#         if group["latest"] is None or row["date"] > group["latest"]:
#             group["latest"] = row["date"]
#     return groups


# def api_result(path, query):
#     if path == "/api/trends":
#         return db_trends(query) if os.environ.get("DATABASE_URL") else trend_data(query)
#     if path == "/api/health":
#         return {"status": "ok", "service": "BeautyTrend Dataset API"}
#     if path == "/api/countries":
#         if os.environ.get("DATABASE_URL"): return db_countries()
#         rows = load_data()
#         result = []
#         for country in FILES:
#             dates = [row["date"] for row in rows if row["country"] == country]
#             result.append({"name": country, "records": len(dates), "date_from": date_text(min(dates)) if dates else None, "date_to": date_text(max(dates)) if dates else None})
#         return result
#     if path == "/api/summary":
#         rows = filtered(query)
#         groups = aggregate(rows, lambda row: row["country"])
#         dates = [row["date"] for row in rows]
#         countries = []
#         for group in groups.values():
#             country_rows = [row for row in rows if row["country"] == group["sample"]["country"]]
#             countries.append({"country": group["sample"]["country"], "records": group["records"], "products": len({row["product"] for row in country_rows}), "brands": len({row["brand"] for row in country_rows if row["brand"]}), "units_sold": round_num(group["units_sold"]) if group["sales_count"] else None, "average_price": round_num(group["price"] / group["price_count"]) if group["price_count"] else None})
#         return {"records": len(rows), "products": len({row["product"] for row in rows}), "date_from": date_text(min(dates)) if dates else None, "date_to": date_text(max(dates)) if dates else None, "countries": countries}
#     if path == "/api/products":
#         if os.environ.get("DATABASE_URL"): return db_products(query)
#         rows = filtered(query)
#         groups = aggregate(rows, lambda row: (row["country"], row["product"], row["brand"], row["category"]))
#         items = []
#         for group in groups.values():
#             sample = group["sample"]
#             items.append({"country": sample["country"], "product": sample["product"], "brand": sample["brand"], "category": sample["category"], "records": group["records"], "units_sold": round_num(group["units_sold"]) if group["sales_count"] else None, "quantity": round_num(group["quantity"]) if group["quantity_count"] else None, "average_price": round_num(group["price"] / group["price_count"]) if group["price_count"] else None, "latest_date": date_text(group["latest"])})
#         if query.get("sort", ["units_sold"])[0] == "records":
#             items.sort(key=lambda item: (-item["records"], item["product"]))
#         else:
#             items.sort(key=lambda item: (-(item["units_sold"] if item["units_sold"] is not None else float("-inf")), item["product"]))
#         limit = min(1000, max(1, int(query.get("limit", ["100"])[0])))
#         offset = max(0, int(query.get("offset", ["0"])[0]))
#         return {"total": len(items), "limit": limit, "offset": offset, "items": items[offset:offset + limit]}
#     if path == "/api/market-comparison":
#         return db_market_comparison(query) if os.environ.get("DATABASE_URL") else market_comparison(query)
#     if path == "/api/categories":
#         if os.environ.get("DATABASE_URL"): return db_categories(query)
#         rows = filtered(query)
#         groups = aggregate(rows, lambda row: row["category"])
#         return [{"category": group["sample"]["category"], "records": group["records"], "products": len({row["product"] for row in rows if row["category"] == group["sample"]["category"]})} for group in sorted(groups.values(), key=lambda item: -item["records"])]
#     if path == "/api/series":
#         if os.environ.get("DATABASE_URL"): return db_series(query)
#         country = query.get("country", [None])[0]
#         product = query.get("product", [None])[0]
#         interval = query.get("interval", ["month"])[0]
#         if not country or not product:
#             raise ApiError(400, "country and product query parameters are required")
#         if interval not in ("day", "week", "month", "year"):
#             raise ApiError(400, "interval must be day, month, or year")
#         filters = {"country": [country], "search": [product]}
#         category = query.get("category", [None])[0]
#         if category:
#             filters["category"] = [category]
#         rows = [row for row in filtered(filters) if row["product"].casefold() == product.casefold()]
#         if not rows:
#             raise ApiError(404, "No matching product data for this country")
#         if interval == "week":
#             latest_date = max(row["date"] for row in rows)
#             latest_monday = latest_date - dt.timedelta(days=latest_date.weekday())
#             first_monday = latest_monday - dt.timedelta(weeks=8)
#             totals = defaultdict(lambda: {"records": 0, "units": 0})
#             for row in rows:
#                 monday = row["date"] - dt.timedelta(days=row["date"].weekday())
#                 if first_monday <= monday <= latest_monday:
#                     week_index = (monday - first_monday).days // 7
#                     totals[week_index]["records"] += 1
#                     totals[week_index]["units"] += row["units_sold"] or 0
#             points = [{"period": f"W{index + 1}", "records": totals[index]["records"], "units_sold": round_num(totals[index]["units"])} for index in range(9)]
#             return {"country": country, "product": product, "interval": interval, "points": points}
#         def period(row):
#             date = row["date"]
#             if interval == "year": return f"{date.year:04d}-01-01"
#             if interval == "month": return f"{date.year:04d}-{date.month:02d}-01"
#             return date.isoformat()
#         groups = aggregate(rows, period)
#         points = []
#         for label, group in sorted(groups.items()):
#             points.append({"period": label, "records": group["records"], "units_sold": round_num(group["units_sold"]) if group["sales_count"] else None, "quantity": round_num(group["quantity"]) if group["quantity_count"] else None, "average_price": round_num(group["price"] / group["price_count"]) if group["price_count"] else None})
#         return {"country": country, "product": product, "interval": interval, "points": points}
#     raise ApiError(404, "Not found")


# def previous_month(year, month):
#     return (year - 1, 12) if month == 1 else (year, month - 1)


# def month_shift(year, month, amount):
#     index = year * 12 + month - 1 + amount
#     return index // 12, index % 12 + 1


# def growth_percent(current, previous):
#     if previous > 0:
#         return round((current - previous) / previous * 100)
#     return 100 if current > 0 else 0


# def trend_data(query):
#     filters = dict(query)
#     search = filters.pop("search", [None])[0]
#     rows = filtered(filters)
#     if search:
#         needle = search.casefold()
#         rows = [row for row in rows if needle in row["product"].casefold() or needle in row["category"].casefold() or needle in row["country"].casefold()]
#     by_product = defaultdict(lambda: defaultdict(list))
#     for row in rows:
#         by_product[(row["product"], row["category"])][row["country"]].append(row)

#     result = []
#     for (product, category), country_rows in by_product.items():
#         country_metrics = {}
#         for country, items in country_rows.items():
#             monthly = defaultdict(lambda: {"units": 0, "records": 0})
#             for item in items:
#                 key = (item["date"].year, item["date"].month)
#                 monthly[key]["records"] += 1
#                 monthly[key]["units"] += item["units_sold"] or 0
#             latest_key = max(monthly)
#             previous_key = previous_month(*latest_key)
#             latest_units = monthly[latest_key]["units"]
#             previous_units = monthly.get(previous_key, {}).get("units", 0)
#             rate = growth_percent(latest_units, previous_units)
#             year, month = latest_key
#             history = []
#             for offset in range(-8, 1):
#                 key = month_shift(year, month, offset)
#                 history.append(monthly.get(key, {}).get("units", 0))
#             country_metrics[country] = {"latest": latest_units, "growth": rate, "history": history, "records": len(items), "date": max(item["date"] for item in items)}
#         max_sales = max((item["latest"] for item in country_metrics.values()), default=0)
#         market_scores = [{"country": country, "score": round(item["latest"] / max_sales * 100) if max_sales else 0} for country, item in country_metrics.items()]
#         country_growth = [{"country": country, "score": round(item["latest"] / max_sales * 100) if max_sales else 0, "growth": item["growth"]} for country, item in country_metrics.items()]
#         leading_country = max(country_metrics, key=lambda name: country_metrics[name]["latest"])
#         for country, metric in country_metrics.items():
#             result.append({
#                 "id": f"{country.lower().replace(' ', '-')}-{norm(category)}-{norm(product)}",
#                 "name": product, "category": category, "market": leading_country,
#                 "signal": "rising" if metric["growth"] > 0 else "cooling",
#                 "change": f"{metric['growth']:+d}%", "growth": metric["growth"],
#                 "score": round(metric["latest"] / max_sales * 100) if max_sales else 0,
#                 "unitsSold": metric["latest"], "history": metric["history"],
#                 "latestDate": date_text(metric["date"]), "country": country,
#                 "marketScores": market_scores, "countryGrowth": country_growth,
#                 "summary": f"{metric['latest']:,} units were recorded in {country}'s latest dataset month.",
#                 "whyItMatters": f"This {category.lower()} product has {metric['records']:,} dated sales records in {country}.",
#                 "cambodiaOpportunity": "Cambodia is not included in these source files. Validate regional patterns with local sales data before making a stocking decision.",
#             })
#     total = len(result)
#     result.sort(key=lambda item: (-item["unitsSold"], item["name"], item["country"]))
#     limit = min(1000, max(1, int(query.get("limit", ["500"])[0])))
#     half = (limit + 1) // 2
#     rising = [item for item in result if item["signal"] == "rising"]
#     cooling = [item for item in result if item["signal"] == "cooling"]
#     selected = rising[:half] + cooling[:half]
#     if len(selected) < limit:
#         selected_ids = {item["id"] for item in selected}
#         selected.extend(item for item in result if item["id"] not in selected_ids and len(selected) < limit)
#     selected.sort(key=lambda item: (item["signal"] != "rising", -item["unitsSold"], item["name"], item["country"]))
#     return {"count": total, "returned": len(selected), "trends": selected}


# def market_comparison(query):
#     product = query.get("product", [None])[0]
#     category = query.get("category", [None])[0]
#     country_filter = query.get("country", [None])[0]
#     if not product:
#         raise ApiError(400, "product is required")
#     if country_filter and country_filter not in FILES:
#         raise ApiError(404, f"Unknown country: {country_filter}")
#     try:
#         months = max(1, min(36, int(query.get("months", ["6"])[0])))
#     except ValueError:
#         raise ApiError(400, "months must be a number from 1 to 36")
#     all_rows = filtered({"category": [category] if category else [None], "search": [product]})
#     all_rows = [row for row in all_rows if row["product"].casefold() == product.casefold() and (not country_filter or row["country"] == country_filter)]
#     markets = []
#     for country in ([country_filter] if country_filter else FILES.keys()):
#         country_rows = [row for row in all_rows if row["country"] == country]
#         if not country_rows:
#             markets.append({"name": country, "code": country_code(country), "units_sold": 0, "records": 0, "average_price": None, "growth": 0, "score": 0})
#             continue
#         latest = max(row["date"] for row in country_rows)
#         cutoff = month_shift(latest.year, latest.month, -(months - 1))
#         included = [row for row in country_rows if (row["date"].year, row["date"].month) >= cutoff]
#         monthly = defaultdict(lambda: {"units": 0, "records": 0})
#         for row in included:
#             key = (row["date"].year, row["date"].month)
#             monthly[key]["records"] += 1
#             monthly[key]["units"] += row["units_sold"] or 0
#         last_key = max(monthly) if monthly else (latest.year, latest.month)
#         prev_key = previous_month(*last_key)
#         growth = growth_percent(monthly.get(last_key, {}).get("units", 0), monthly.get(prev_key, {}).get("units", 0))
#         prices = [row["price"] for row in included if row["price"] is not None]
#         markets.append({"name": country, "code": country_code(country), "units_sold": sum(row["units_sold"] or 0 for row in included), "records": len(included), "average_price": round_num(sum(prices) / len(prices)) if prices else None, "growth": growth, "score": 0})
#     max_units = max((market["units_sold"] for market in markets), default=0)
#     for market in markets:
#         market["score"] = round(market["units_sold"] / max_units * 100) if max_units else 0
#         market["status"] = "Fast rising" if market["growth"] >= 20 else "Growing" if market["growth"] > 0 else "Stable or cooling"
#     return {"product": product, "category": category, "months": months, "markets": markets}


# def country_code(name):
#     return {"South Korea": "KR", "Malaysia": "MY", "Singapore": "SG", "Thailand": "TH"}.get(name, "")
# class ApiError(Exception):
#     def __init__(self, status, message):
#         self.status = status
#         super().__init__(message)


# class Handler(BaseHTTPRequestHandler):
#     def _headers(self, status, origin=None):
#         self.send_response(status)
#         self.send_header("Content-Type", "application/json; charset=utf-8")
#         self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
#         self.send_header("Access-Control-Allow-Headers", "Content-Type")
#         if origin and origin in [item.strip() for item in os.environ.get("CORS_ORIGINS", "http://localhost:5173,http://localhost:8443").split(",")]:
#             self.send_header("Access-Control-Allow-Origin", origin)
#             self.send_header("Vary", "Origin")
#         self.end_headers()

#     def do_OPTIONS(self):
#         self._headers(204, self.headers.get("Origin"))

#     def do_GET(self):
#         parsed = urlparse(self.path)
#         try:
#             result = api_result(parsed.path, parse_qs(parsed.query))
#             body = json.dumps(result, ensure_ascii=False, allow_nan=False).encode("utf-8")
#             self._headers(200, self.headers.get("Origin"))
#         except ApiError as error:
#             body = json.dumps({"error": str(error)}, ensure_ascii=False).encode("utf-8")
#             self._headers(error.status, self.headers.get("Origin"))
#         except Exception as error:
#             print(f"API error: {error}", flush=True)
#             body = json.dumps({"error": str(error)}, ensure_ascii=False).encode("utf-8")
#             self._headers(500, self.headers.get("Origin"))
#         self.wfile.write(body)

#     def log_message(self, format_string, *args):
#         print("%s - %s" % (self.address_string(), format_string % args), flush=True)


# if __name__ == "__main__":
#     server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
#     print(f"BeautyTrend API ready at http://localhost:{PORT}", flush=True)
#     print(f"Dataset folder: {DATA_DIR}", flush=True)
#     server.serve_forever()

"""JSON API backed by PostgreSQL or the project CSV/XLSX dataset."""
from __future__ import annotations

import csv
import base64
import datetime as dt
import hashlib
import hmac
import json
import os
import posixpath
import re
import secrets
import zipfile
from threading import Lock, local
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent


def load_local_env():
    """Load local Neon variables without overriding the hosting environment."""
    for env_path in (ROOT / ".env", ROOT / ".env.local"):
        if not env_path.is_file():
            continue
        for line in env_path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[7:].lstrip()
            key, separator, value = line.partition("=")
            key = key.strip()
            value = value.strip()
            if separator and key and key not in os.environ:
                if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                    value = value[1:-1]
                os.environ[key] = value


load_local_env()
DATA_DIR = Path(os.environ.get("DATASET_DIR", ROOT / "dataset"))
PORT = int(os.environ.get("PORT", "8000"))
FILES = {
    "South Korea": "korean_cleaned_updated.csv",
    "Malaysia": "malaysia_clean_updated.xlsx",
    "Singapore": "singapore_clean_updated.xlsx",
    "Thailand": "thailand_clean_updated.xlsx",
}
MAIN_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
DATA = None
DATA_LOCK = Lock()


def norm(value):
    return re.sub(r"[^a-z0-9]", "", str(value or "").strip().lower())


def col_index(reference):
    letters = re.match(r"[A-Z]+", reference.upper())
    if not letters:
        return 0
    number = 0
    for char in letters.group(0):
        number = number * 26 + ord(char) - 64
    return number - 1


def read_xlsx(path):
    """Read the first worksheet using Python's standard ZIP/XML libraries."""
    with zipfile.ZipFile(path) as book:
        workbook = ET.fromstring(book.read("xl/workbook.xml"))
        relationships = ET.fromstring(book.read("xl/_rels/workbook.xml.rels"))
        rel_map = {item.attrib["Id"]: item.attrib["Target"] for item in relationships.findall(f"{{{PKG_REL_NS}}}Relationship")}
        sheet = workbook.find(f"{{{MAIN_NS}}}sheets/{{{MAIN_NS}}}sheet")
        if sheet is None:
            return
        target = rel_map[sheet.attrib[f"{{{REL_NS}}}id"]]
        sheet_path = posixpath.normpath(target.lstrip("/") if target.startswith("/") else posixpath.join("xl", target))
        shared = []
        if "xl/sharedStrings.xml" in book.namelist():
            strings = ET.fromstring(book.read("xl/sharedStrings.xml"))
            shared = ["".join(node.text or "" for node in item.iter(f"{{{MAIN_NS}}}t")) for item in strings.findall(f"{{{MAIN_NS}}}si")]
        root = ET.fromstring(book.read(sheet_path))
        rows = root.find(f"{{{MAIN_NS}}}sheetData")
        if rows is None:
            return
        headers = None
        for row in rows.findall(f"{{{MAIN_NS}}}row"):
            values = {}
            for cell in row.findall(f"{{{MAIN_NS}}}c"):
                index = col_index(cell.attrib.get("r", "A1"))
                kind = cell.attrib.get("t")
                if kind == "inlineStr":
                    value = "".join(node.text or "" for node in cell.iter(f"{{{MAIN_NS}}}t"))
                else:
                    item = cell.find(f"{{{MAIN_NS}}}v")
                    value = item.text if item is not None else ""
                    if kind == "s" and value:
                        value = shared[int(value)]
                values[index] = value
            if headers is None:
                max_index = max(values, default=-1)
                headers = [str(values.get(index, "")).strip() for index in range(max_index + 1)]
                continue
            record = {header: values.get(index, "") for index, header in enumerate(headers) if header}
            if record:
                yield record


def parse_date(value, country):
    if isinstance(value, (int, float)):
        try:
            return (dt.datetime(1899, 12, 30) + dt.timedelta(days=float(value))).date()
        except (OverflowError, ValueError):
            return None
    text = str(value or "").strip()
    if not text:
        return None
    if re.fullmatch(r"\d{4,6}(?:\.\d+)?", text):
        try:
            serial = float(text)
            if 20000 <= serial <= 80000:
                return (dt.datetime(1899, 12, 30) + dt.timedelta(days=serial)).date()
        except (OverflowError, ValueError):
            return None
    formats = ["%Y-%m-%d", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S", "%d-%m-%Y", "%d/%m/%Y", "%m/%d/%Y"]
    if country == "South Korea":
        formats.insert(0, "%y-%m-%d")
    for fmt in formats:
        try:
            return dt.datetime.strptime(text[:19], fmt).date()
        except ValueError:
            continue
    try:
        return dt.date.fromisoformat(text[:10])
    except ValueError:
        return None


def number(value):
    if value is None or str(value).strip() == "":
        return None
    try:
        return float(re.sub(r"[^0-9.\-]", "", str(value)))
    except ValueError:
        return None


def lookup(row, *candidates):
    columns = {norm(name): value for name, value in row.items()}
    for candidate in candidates:
        if norm(candidate) in columns:
            return columns[norm(candidate)]
    return None


def load_source_data():
    """Parse and normalize the source CSV/XLSX files for database import or local fallback."""
    result = []
    for country, filename in FILES.items():
        path = DATA_DIR / filename
        if not path.exists():
            raise FileNotFoundError(f"Dataset file not found: {path}")
        records = read_xlsx(path) if path.suffix.lower() == ".xlsx" else csv.DictReader(path.open(encoding="utf-8-sig", newline=""))
        for source in records:
            product = str(lookup(source, "Product_Name", "Product Name", "Product") or "").strip()
            date = parse_date(lookup(source, "Date", "Effective Date"), country)
            if not product or date is None:
                continue
            result.append({
                "country": country, "date": date, "product": product,
                "brand": lookup(source, "Brand") or None,
                "category": str(lookup(source, "Subcategory", "Category") or "Uncategorized").strip() or "Uncategorized",
                "price": number(lookup(source, "Price_USD", "Price", "Price USD")),
                "units_sold": number(lookup(source, "Units_Sold", "unit_sold", "Units Sold")),
                "quantity": number(lookup(source, "quantity", "Quantity")),
            })
    return result


def load_data():
    """Load normalized rows from PostgreSQL when configured, otherwise source files."""
    global DATA
    with DATA_LOCK:
        if DATA is not None:
            return DATA
        database_url = os.environ.get("DATABASE_URL")
        if not database_url:
            DATA = load_source_data()
            return DATA

        try:
            import psycopg
        except ImportError as error:
            raise RuntimeError("DATABASE_URL is set but psycopg is missing. Install backend/requirements.txt.") from error

        with psycopg.connect(database_url) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT country, date, product, brand, category, price, units_sold, quantity "
                    "FROM beauty_sales ORDER BY id"
                )
                DATA = [
                    {
                        "country": row[0], "date": row[1], "product": row[2], "brand": row[3],
                        "category": row[4], "price": float(row[5]) if row[5] is not None else None,
                        "units_sold": float(row[6]) if row[6] is not None else None,
                        "quantity": float(row[7]) if row[7] is not None else None,
                    }
                    for row in cursor.fetchall()
                ]
        if not DATA:
            raise RuntimeError("PostgreSQL table beauty_sales is empty. Run python import_dataset.py first.")
        return DATA


def db_rows(sql, params=()):
    """Aggregate in Postgres and return only rows needed by the API."""
    import psycopg
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchall()


def db_filter(query, trend_search=False):
    clauses, params = [], []
    country = query.get("country", [None])[0]
    category = query.get("category", [None])[0]
    search = query.get("search", [None])[0]
    if country:
        if country not in FILES:
            raise ApiError(404, f"Unknown country: {country}")
        clauses.append("country = %s"); params.append(country)
    if category:
        clauses.append("LOWER(category) = LOWER(%s)"); params.append(category)
    if search:
        pattern = f"%{search}%"
        if trend_search:
            clauses.append("(product ILIKE %s OR category ILIKE %s OR country ILIKE %s)")
            params.extend((pattern, pattern, pattern))
        else:
            clauses.append("product ILIKE %s"); params.append(pattern)
    return (" WHERE " + " AND ".join(clauses) if clauses else ""), params


def db_countries():
    rows = db_rows("SELECT country, COUNT(*), MIN(date), MAX(date) FROM beauty_sales GROUP BY country")
    values = {r[0]: r for r in rows}
    return [{"name": name, "records": int(values[name][1]) if name in values else 0,
             "date_from": date_text(values[name][2]) if name in values else None,
             "date_to": date_text(values[name][3]) if name in values else None}
            for name in FILES]


def db_categories(query):
    where, params = db_filter(query)
    rows = db_rows(f"SELECT category, COUNT(*), COUNT(DISTINCT product) FROM beauty_sales{where} "
                   "GROUP BY category ORDER BY COUNT(*) DESC, category", params)
    return [{"category": r[0], "records": int(r[1]), "products": int(r[2])} for r in rows]




def db_products(query):
    where, params = db_filter(query)
    limit = min(1000, max(1, int(query.get("limit", ["100"])[0])))
    offset = max(0, int(query.get("offset", ["0"])[0]))
    order = "records DESC, product" if query.get("sort", ["units_sold"])[0] == "records" else "units_sold DESC NULLS LAST, product"
    total = db_rows("SELECT COUNT(*) FROM (SELECT country,product,brand,category FROM beauty_sales"
                    f"{where} GROUP BY country,product,brand,category) grouped_products", params)[0][0]
    rows = db_rows("SELECT country,product,brand,category,COUNT(*) AS records,SUM(units_sold) AS units_sold,COUNT(units_sold),"
                   "SUM(quantity) AS quantity,COUNT(quantity),AVG(price) AS average_price,COUNT(price),MAX(date) AS latest_date "
                   f"FROM beauty_sales{where} GROUP BY country,product,brand,category "
                   f"ORDER BY {order} LIMIT %s OFFSET %s", [*params,limit,offset])
    return {"total":int(total),"limit":limit,"offset":offset,"items":[
      {"country":r[0],"product":r[1],"brand":r[2],"category":r[3],"records":int(r[4]),
       "units_sold":round_num(float(r[5])) if r[6] else None,
       "quantity":round_num(float(r[7])) if r[8] else None,
       "average_price":round_num(float(r[9])) if r[10] else None,"latest_date":date_text(r[11])}
      for r in rows]}


def db_series(query):
    country=query.get("country",[None])[0]
    product=query.get("product",[None])[0]
    category=query.get("category",[None])[0]
    interval=query.get("interval",["month"])[0]
    if not country or not product: raise ApiError(400,"country and product query parameters are required")
    if country not in FILES: raise ApiError(404,f"Unknown country: {country}")
    if interval not in ("day","week","month","year"): raise ApiError(400,"interval must be day, week, month, or year")
    clauses=["country=%s","LOWER(product)=LOWER(%s)"]; params=[country,product]
    if category: clauses.append("LOWER(category)=LOWER(%s)"); params.append(category)
    where=" WHERE "+" AND ".join(clauses)
    latest=db_rows(f"SELECT MAX(date) FROM beauty_sales{where}",params)[0][0]
    if latest is None: raise ApiError(404,"No matching product data for this country")
    if interval=="week":
        last=latest-dt.timedelta(days=latest.weekday()); first=last-dt.timedelta(weeks=8)
        rows=db_rows("SELECT date_trunc('week',date)::date,COUNT(*),COALESCE(SUM(units_sold),0) "
                     f"FROM beauty_sales{where} AND date >= %s AND date < %s "
                     "GROUP BY date_trunc('week',date)::date",[ *params,first,last+dt.timedelta(days=7)])
        totals={r[0]:(int(r[1]),float(r[2])) for r in rows}
        points=[]
        for i in range(9):
            day=first+dt.timedelta(weeks=i); records,units=totals.get(day,(0,0))
            points.append({"period":f"W{i+1}","records":records,"units_sold":round_num(units)})
        return {"country":country,"product":product,"interval":interval,"points":points}
    trunc=interval
    rows=db_rows(f"SELECT date_trunc('{trunc}',date)::date,COUNT(*),SUM(units_sold),COUNT(units_sold),"
                 "SUM(quantity),COUNT(quantity),AVG(price),COUNT(price) "
                 f"FROM beauty_sales{where} GROUP BY date_trunc('{trunc}',date)::date "
                 f"ORDER BY date_trunc('{trunc}',date)::date",params)
    points=[{"period":date_text(r[0]),"records":int(r[1]),
             "units_sold":round_num(float(r[2])) if r[3] else None,
             "quantity":round_num(float(r[4])) if r[5] else None,
             "average_price":round_num(float(r[6])) if r[7] else None} for r in rows]
    return {"country":country,"product":product,"interval":interval,"points":points}


def db_market_comparison(query):
    product=query.get("product",[None])[0]
    category=query.get("category",[None])[0]
    country_filter=query.get("country",[None])[0]
    if not product and not category:
        raise ApiError(400,"category is required")
    if country_filter and country_filter not in FILES:
        raise ApiError(404,f"Unknown country: {country_filter}")
    try:
        months=max(1,min(36,int(query.get("months",["6"])[0])))
    except ValueError:
        raise ApiError(400,"months must be a number from 1 to 36")

    clauses=[]; params=[]
    if product:
        clauses.append("LOWER(product)=LOWER(%s)"); params.append(product)
    if category:
        category_groups = {
            "skincare": ["Skincare", "Serum", "Moisturizer", "Cleanser", "Facial Cleanser", "Face Wash", "Face Mask", "Sunscreen", "Face Oil", "Toner", "Essence", "Exfoliator", "Eye Care", "Eye Cream"],
            "makeup": ["Face Makeup", "Lip", "Eye Makeup", "Face Powder", "Eyeshadow", "Blush", "Foundation", "Eyeliner", "Mascara", "Lipstick", "Concealer", "Lip Tint", "Lip Gloss", "Lip Care", "Lip Balm", "Cushion", "Bronzer & Contour", "Highlighter", "Eyebrow", "Eyebrow Pencil", "Makeup Remover", "Makeup Tools", "Setting Spray", "Primer", "Nail", "Nail Care", "Nail Polish"],
            "hair care": ["Hair Care", "Hair Color", "Hair Treatment", "Hair Styling", "Hair Mask", "Hair Oil", "Hair Serum", "Shampoo", "Conditioner"],
            "fragrance": ["Perfume", "Fragrance", "Body Mist"],
            "body care": ["Bath & Body", "Body Wash", "Body Lotion", "Soap", "Hand Cream", "Deodorant", "Oral Care", "Toothpaste", "Feminine Care", "Baby Care", "Foot Care", "Wipes", "Shaving"],
        }
        group = category_groups.get(category.strip().lower()) if not product else None
        if group:
            clauses.append("category = ANY(%s)"); params.append(group)
        else:
            clauses.append("LOWER(category)=LOWER(%s)"); params.append(category)
    if country_filter:
        clauses.append("country=%s"); params.append(country_filter)
    rows=db_rows(
        "SELECT country,date_trunc('month',date)::date,COALESCE(SUM(units_sold),0),COUNT(*),"
        "SUM(price),COUNT(price) FROM beauty_sales WHERE "+" AND ".join(clauses)+
        " GROUP BY country,date_trunc('month',date)::date",
        params,
    )
    by_country=defaultdict(list)
    for row in rows: by_country[row[0]].append(row)
    markets=[]
    for country in ([country_filter] if country_filter else FILES.keys()):
        grouped=by_country.get(country,[])
        if not grouped:
            markets.append({"name":country,"code":country_code(country),"units_sold":0,"records":0,
                            "average_price":None,"growth":0,"score":0,
                            "index":0,"baseline_units":0,"latest_units":0})
            continue
        latest=max(row[1] for row in grouped)
        cutoff_year,cutoff_month=month_shift(latest.year,latest.month,-(months-1))
        included=[row for row in grouped if (row[1].year,row[1].month)>=(cutoff_year,cutoff_month)]
        monthly={(row[1].year,row[1].month):float(row[2]) for row in included}
        ordered=sorted(monthly)
        last=ordered[-1]
        baseline_value=monthly[ordered[0]]
        latest_value=monthly[last]
        market_index=round(latest_value/baseline_value*100) if baseline_value else 0
        growth=growth_percent(latest_value,monthly.get(previous_month(*last),0))
        price_count=sum(int(row[5]) for row in included)
        price_total=sum(float(row[4] or 0) for row in included)
        markets.append({
            "name":country,"code":country_code(country),
            "units_sold":round_num(sum(float(row[2]) for row in included)),
            "records":sum(int(row[3]) for row in included),
            "average_price":round_num(price_total/price_count) if price_count else None,
            "growth":growth,"score":0,
            "index":market_index,"baseline_units":round_num(baseline_value),"latest_units":round_num(latest_value),
        })
    maximum=max((row["units_sold"] or 0 for row in markets),default=0)
    for market in markets:
        market["score"]=round((market["units_sold"] or 0)/maximum*100) if maximum else 0
        market["status"] = growth_status(market["growth"])
    return {"product":product,"category":category,"months":months,"markets":markets}


def db_trends(query):
    where, params = db_filter(query, trend_search=True)
    where += (" AND " if where else " WHERE ") + (
        "LOWER(TRIM(product)) NOT IN ('', 'unknown', 'unknown product', 'n/a', 'na', "
        "'none', 'null', 'nan', 'not available', 'not specified')"
    )
    # Include one extra month so every displayed product has a chance to use the
    # exact prior month as its comparison baseline.
    recent_clause = "date >= (date_trunc('month', (SELECT MAX(date) FROM beauty_sales)) - INTERVAL '3 months')"
    where += (" AND " if where else " WHERE ") + recent_clause
    limit = min(1000, max(1, int(query.get("limit", ["500"])[0])))
    sql = (
        "SELECT product, category, country, date_trunc('month', date)::date, "
        "SUM(units_sold), COUNT(*), COUNT(units_sold), MAX(date) "
        f"FROM beauty_sales{where} "
        "GROUP BY product, category, country, date_trunc('month', date)::date"
    )
    import psycopg
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SET LOCAL work_mem = '64MB'")
            cursor.execute(sql, params)
            rows = cursor.fetchall()

    grouped = {}
    global_latest_month = max((row[3] for row in rows), default=None)
    display_cutoff = month_shift(global_latest_month.year, global_latest_month.month, -2) if global_latest_month else None
    for product, category, country, month, units, count, unit_count, latest_day in rows:
        key = (product, category, country)
        item = grouped.setdefault(key, {"months": {}, "records": 0, "latest": latest_day})
        item["months"][(month.year, month.month)] = (
            float(units) if units is not None else 0.0, int(count), int(unit_count)
        )
        item["records"] += int(count)
        item["latest"] = max(item["latest"], latest_day)

    candidates = []
    for (product, category, country), item in grouped.items():
        monthly = item["months"]
        latest_key = max(monthly)
        if display_cutoff and latest_key < display_cutoff:
            continue
        latest_data = monthly[latest_key]
        latest_units = latest_data[0]
        previous_data = monthly.get(previous_month(*latest_key))
        growth, change_status, signal = monthly_growth(
            latest_units, previous_data, latest_data[2] > 0
        )
        history = [monthly.get(month_shift(*latest_key, offset), (0, 0, 0))[0] for offset in range(-8, 1)]
        candidates.append({
            "product": product, "category": category, "country": country,
            "latest": latest_units, "growth": growth, "change_status": change_status,
            "signal": signal, "history": history,
            "records": item["records"], "date": item["latest"],
        })

    markets = defaultdict(list)
    for item in candidates:
        markets[(item["product"], item["category"])].append(item)
    for peers in markets.values():
        max_units = max((peer["latest"] for peer in peers), default=0)
        leader = max(peers, key=lambda peer: (peer["latest"], peer["country"]))["country"]
        for peer in peers:
            peer["market_max"] = max_units
            peer["leader"] = leader
            peer["market_scores"] = [
                {"country": other["country"], "score": round(other["latest"] / max_units * 100) if max_units else 0}
                for other in peers
            ]
            peer["country_growth"] = [
                {"country": other["country"], "score": round(other["latest"] / max_units * 100) if max_units else 0,
                 "growth": other["growth"], "change": growth_label(other["growth"], other["change_status"]),
                 "signal": other["signal"]}
                for other in peers
            ]

    total = len(candidates)
    candidates.sort(key=lambda item: (-item["latest"], item["product"].casefold(), item["country"]))
    selected = candidates[:limit]

    # The initial ranking only scans the latest three months. Fetch long history
    # only for the selected products so the dashboard graph remains complete.
    product_names = list({item["product"] for item in selected})
    histories = {}
    if product_names:
        history_where, history_params = db_filter(query, trend_search=True)
        history_where += (" AND " if history_where else " WHERE ") + "product = ANY(%s)"
        history_rows = db_rows(
            "SELECT product, category, country, date_trunc('month', date)::date, "
            "COALESCE(SUM(units_sold), 0), COUNT(*), MAX(date) "
            f"FROM beauty_sales{history_where} "
            "GROUP BY product, category, country, date_trunc('month', date)::date",
            [*history_params, product_names],
        )
        for product, category, country, month, units, count, latest_day in history_rows:
            key = (product, category, country)
            history = histories.setdefault(key, {"months": {}, "records": 0, "latest": latest_day})
            history["months"][(month.year, month.month)] = (float(units), int(count))
            history["records"] += int(count)
            history["latest"] = max(history["latest"], latest_day)
        for item in selected:
            history = histories.get((item["product"], item["category"], item["country"]))
            if history:
                latest_key = max(history["months"])
                item["history"] = [history["months"].get(month_shift(*latest_key, offset), (0, 0))[0]
                                   for offset in range(-8, 1)]
                item["records"] = history["records"]
                item["date"] = history["latest"]

    trends = [{
        "id": f"{item['country'].lower().replace(' ', '-')}-{norm(item['category'])}-{norm(item['product'])}",
        "name": item["product"], "category": item["category"], "market": item["leader"],
        "signal": item["signal"], "change": growth_label(item["growth"], item["change_status"]),
        "changeStatus": item["change_status"], "growth": item["growth"],
        "score": round(item["latest"] / item["market_max"] * 100) if item["market_max"] else 0,
        "unitsSold": item["latest"], "history": item["history"],
        "latestDate": date_text(item["date"]), "country": item["country"],
        "marketScores": item["market_scores"], "countryGrowth": item["country_growth"],
        "summary": f"{item['latest']:,.0f} units were recorded in {item['country']}'s latest dataset month.",
        "whyItMatters": f"This {item['category'].lower()} product has {item['records']:,} dated sales records in {item['country']}.",
        "cambodiaOpportunity": "Cambodia is not included in these source files. Validate regional patterns with local sales data before making a stocking decision.",
    } for item in selected]
    return {"count": total, "returned": len(trends), "trends": trends}


def filtered(query):
    rows = load_data()
    country = query.get("country", [None])[0]
    category = query.get("category", [None])[0]
    search = query.get("search", [None])[0]
    if country and country not in FILES:
        raise ApiError(404, f"Unknown country: {country}")
    if country:
        rows = [row for row in rows if row["country"] == country]
    if category:
        rows = [row for row in rows if row["category"].casefold() == category.casefold()]
    if search:
        rows = [row for row in rows if search.casefold() in row["product"].casefold()]
    return rows


def round_num(value):
    return round(value, 2) if value is not None else None


def date_text(value):
    return value.isoformat() if value else None


def aggregate(rows, key_func):
    groups = {}
    for row in rows:
        key = key_func(row)
        group = groups.get(key)
        if group is None:
            group = {"sample": row, "records": 0, "units_sold": 0, "sales_count": 0, "quantity": 0, "quantity_count": 0, "price": 0, "price_count": 0, "latest": None}
            groups[key] = group
        group["records"] += 1
        if row["units_sold"] is not None:
            group["units_sold"] += row["units_sold"]
            group["sales_count"] += 1
        if row["quantity"] is not None:
            group["quantity"] += row["quantity"]
            group["quantity_count"] += 1
        if row["price"] is not None:
            group["price"] += row["price"]
            group["price_count"] += 1
        if group["latest"] is None or row["date"] > group["latest"]:
            group["latest"] = row["date"]
    return groups


def api_result(path, query):
    if path == "/api/trends":
        return db_trends(query) if os.environ.get("DATABASE_URL") else trend_data(query)
    if path == "/api/health":
        return {"status": "ok", "service": "BeautyTrend Dataset API"}
    if path == "/api/countries":
        if os.environ.get("DATABASE_URL"): return db_countries()
        rows = load_data()
        result = []
        for country in FILES:
            dates = [row["date"] for row in rows if row["country"] == country]
            result.append({"name": country, "records": len(dates), "date_from": date_text(min(dates)) if dates else None, "date_to": date_text(max(dates)) if dates else None})
        return result
    if path == "/api/summary":
        rows = filtered(query)
        groups = aggregate(rows, lambda row: row["country"])
        dates = [row["date"] for row in rows]
        countries = []
        for group in groups.values():
            country_rows = [row for row in rows if row["country"] == group["sample"]["country"]]
            countries.append({"country": group["sample"]["country"], "records": group["records"], "products": len({row["product"] for row in country_rows}), "brands": len({row["brand"] for row in country_rows if row["brand"]}), "units_sold": round_num(group["units_sold"]) if group["sales_count"] else None, "average_price": round_num(group["price"] / group["price_count"]) if group["price_count"] else None})
        return {"records": len(rows), "products": len({row["product"] for row in rows}), "date_from": date_text(min(dates)) if dates else None, "date_to": date_text(max(dates)) if dates else None, "countries": countries}
    if path == "/api/products":
        if os.environ.get("DATABASE_URL"): return db_products(query)
        rows = filtered(query)
        groups = aggregate(rows, lambda row: (row["country"], row["product"], row["brand"], row["category"]))
        items = []
        for group in groups.values():
            sample = group["sample"]
            items.append({"country": sample["country"], "product": sample["product"], "brand": sample["brand"], "category": sample["category"], "records": group["records"], "units_sold": round_num(group["units_sold"]) if group["sales_count"] else None, "quantity": round_num(group["quantity"]) if group["quantity_count"] else None, "average_price": round_num(group["price"] / group["price_count"]) if group["price_count"] else None, "latest_date": date_text(group["latest"])})
        if query.get("sort", ["units_sold"])[0] == "records":
            items.sort(key=lambda item: (-item["records"], item["product"]))
        else:
            items.sort(key=lambda item: (-(item["units_sold"] if item["units_sold"] is not None else float("-inf")), item["product"]))
        limit = min(1000, max(1, int(query.get("limit", ["100"])[0])))
        offset = max(0, int(query.get("offset", ["0"])[0]))
        return {"total": len(items), "limit": limit, "offset": offset, "items": items[offset:offset + limit]}
    if path == "/api/market-comparison":
        return db_market_comparison(query) if os.environ.get("DATABASE_URL") else market_comparison(query)
    if path == "/api/categories":
        if os.environ.get("DATABASE_URL"): return db_categories(query)
        rows = filtered(query)
        groups = aggregate(rows, lambda row: row["category"])
        return [{"category": group["sample"]["category"], "records": group["records"], "products": len({row["product"] for row in rows if row["category"] == group["sample"]["category"]})} for group in sorted(groups.values(), key=lambda item: -item["records"])]
    if path == "/api/series":
        if os.environ.get("DATABASE_URL"): return db_series(query)
        country = query.get("country", [None])[0]
        product = query.get("product", [None])[0]
        interval = query.get("interval", ["month"])[0]
        if not country or not product:
            raise ApiError(400, "country and product query parameters are required")
        if interval not in ("day", "week", "month", "year"):
            raise ApiError(400, "interval must be day, month, or year")
        filters = {"country": [country], "search": [product]}
        category = query.get("category", [None])[0]
        if category:
            filters["category"] = [category]
        rows = [row for row in filtered(filters) if row["product"].casefold() == product.casefold()]
        if not rows:
            raise ApiError(404, "No matching product data for this country")
        if interval == "week":
            latest_date = max(row["date"] for row in rows)
            latest_monday = latest_date - dt.timedelta(days=latest_date.weekday())
            first_monday = latest_monday - dt.timedelta(weeks=8)
            totals = defaultdict(lambda: {"records": 0, "units": 0})
            for row in rows:
                monday = row["date"] - dt.timedelta(days=row["date"].weekday())
                if first_monday <= monday <= latest_monday:
                    week_index = (monday - first_monday).days // 7
                    totals[week_index]["records"] += 1
                    totals[week_index]["units"] += row["units_sold"] or 0
            points = [{"period": f"W{index + 1}", "records": totals[index]["records"], "units_sold": round_num(totals[index]["units"])} for index in range(9)]
            return {"country": country, "product": product, "interval": interval, "points": points}
        def period(row):
            date = row["date"]
            if interval == "year": return f"{date.year:04d}-01-01"
            if interval == "month": return f"{date.year:04d}-{date.month:02d}-01"
            return date.isoformat()
        groups = aggregate(rows, period)
        points = []
        for label, group in sorted(groups.items()):
            points.append({"period": label, "records": group["records"], "units_sold": round_num(group["units_sold"]) if group["sales_count"] else None, "quantity": round_num(group["quantity"]) if group["quantity_count"] else None, "average_price": round_num(group["price"] / group["price_count"]) if group["price_count"] else None})
        return {"country": country, "product": product, "interval": interval, "points": points}
    raise ApiError(404, "Not found")


def previous_month(year, month):
    return (year - 1, 12) if month == 1 else (year, month - 1)


def month_shift(year, month, amount):
    index = year * 12 + month - 1 + amount
    return index // 12, index % 12 + 1


def growth_percent(current, previous):
    """Return month-over-month growth, or None when no valid baseline exists."""
    if previous is None or previous <= 0:
        return None
    return round((current - previous) / previous * 100)


def monthly_growth(current, previous_data, current_has_data=True):
    if not current_has_data or previous_data is None or previous_data[2] == 0:
        return None, "insufficient", "insufficient"
    previous = previous_data[0]
    if previous <= 0:
        if current > 0:
            return None, "new", "new"
        return 0, "available", "stable"
    growth = growth_percent(current, previous)
    return growth, "available", growth_signal(growth)


def growth_label(growth, status="available"):
    if growth is not None:
        return f"{growth:+d}%"
    if status == "new":
        return "New / No previous data"
    return "No previous-month data"


def growth_signal(growth):
    if growth is None:
        return "insufficient"
    if growth > 0:
        return "rising"
    if growth < 0:
        return "cooling"
    return "stable"


def growth_status(growth):
    if growth is None:
        return "Insufficient previous-month data"
    if growth >= 20:
        return "Fast rising"
    if growth > 0:
        return "Growing"
    return "Stable or cooling"


def trend_data(query):
    filters = dict(query)
    search = filters.pop("search", [None])[0]
    rows = filtered(filters)
    invalid_product_names = {"", "unknown", "unknown product", "n/a", "na", "none", "null", "nan", "not available", "not specified"}
    rows = [row for row in rows if row["product"].strip().casefold() not in invalid_product_names]
    if search:
        needle = search.casefold()
        rows = [row for row in rows if needle in row["product"].casefold() or needle in row["category"].casefold() or needle in row["country"].casefold()]
    by_product = defaultdict(lambda: defaultdict(list))
    for row in rows:
        by_product[(row["product"], row["category"])][row["country"]].append(row)

    result = []
    for (product, category), country_rows in by_product.items():
        country_metrics = {}
        for country, items in country_rows.items():
            monthly = defaultdict(lambda: {"units": 0, "records": 0, "sales_records": 0})
            for item in items:
                key = (item["date"].year, item["date"].month)
                monthly[key]["records"] += 1
                monthly[key]["units"] += item["units_sold"] or 0
                monthly[key]["sales_records"] += item["units_sold"] is not None
            latest_key = max(monthly)
            previous_key = previous_month(*latest_key)
            latest_units = monthly[latest_key]["units"]
            previous_month_data = monthly.get(previous_key)
            previous_data = (
                (previous_month_data["units"], previous_month_data["records"], previous_month_data["sales_records"])
                if previous_month_data else None
            )
            rate, change_status, signal = monthly_growth(
                latest_units, previous_data, monthly[latest_key]["sales_records"] > 0
            )
            year, month = latest_key
            history = []
            for offset in range(-8, 1):
                key = month_shift(year, month, offset)
                history.append(monthly.get(key, {}).get("units", 0))
            country_metrics[country] = {"latest": latest_units, "growth": rate, "change_status": change_status,
                                        "signal": signal, "history": history, "records": len(items),
                                        "date": max(item["date"] for item in items)}
        max_sales = max((item["latest"] for item in country_metrics.values()), default=0)
        market_scores = [{"country": country, "score": round(item["latest"] / max_sales * 100) if max_sales else 0} for country, item in country_metrics.items()]
        country_growth = [{"country": country, "score": round(item["latest"] / max_sales * 100) if max_sales else 0,
                           "growth": item["growth"], "change": growth_label(item["growth"], item["change_status"]),
                           "signal": item["signal"]} for country, item in country_metrics.items()]
        leading_country = max(country_metrics, key=lambda name: country_metrics[name]["latest"])
        for country, metric in country_metrics.items():
            result.append({
                "id": f"{country.lower().replace(' ', '-')}-{norm(category)}-{norm(product)}",
                "name": product, "category": category, "market": leading_country,
                "signal": metric["signal"],
                "change": growth_label(metric["growth"], metric["change_status"]),
                "changeStatus": metric["change_status"], "growth": metric["growth"],
                "score": round(metric["latest"] / max_sales * 100) if max_sales else 0,
                "unitsSold": metric["latest"], "history": metric["history"],
                "latestDate": date_text(metric["date"]), "country": country,
                "marketScores": market_scores, "countryGrowth": country_growth,
                "summary": f"{metric['latest']:,} units were recorded in {country}'s latest dataset month.",
                "whyItMatters": f"This {category.lower()} product has {metric['records']:,} dated sales records in {country}.",
                "cambodiaOpportunity": "Cambodia is not included in these source files. Validate regional patterns with local sales data before making a stocking decision.",
            })
    total = len(result)
    result.sort(key=lambda item: (-item["unitsSold"], item["name"].casefold(), item["country"]))
    limit = min(1000, max(1, int(query.get("limit", ["500"])[0])))
    selected = result[:limit]
    return {"count": total, "returned": len(selected), "trends": selected}


def market_comparison(query):
    product = query.get("product", [None])[0]
    category = query.get("category", [None])[0]
    country_filter = query.get("country", [None])[0]
    if not product:
        raise ApiError(400, "product is required")
    if country_filter and country_filter not in FILES:
        raise ApiError(404, f"Unknown country: {country_filter}")
    try:
        months = max(1, min(36, int(query.get("months", ["6"])[0])))
    except ValueError:
        raise ApiError(400, "months must be a number from 1 to 36")
    all_rows = filtered({"category": [category] if category else [None], "search": [product]})
    all_rows = [row for row in all_rows if row["product"].casefold() == product.casefold() and (not country_filter or row["country"] == country_filter)]
    markets = []
    for country in ([country_filter] if country_filter else FILES.keys()):
        country_rows = [row for row in all_rows if row["country"] == country]
        if not country_rows:
            markets.append({"name": country, "code": country_code(country), "units_sold": 0, "records": 0, "average_price": None, "growth": 0, "score": 0,
                            "index": 0, "baseline_units": 0, "latest_units": 0})
            continue
        latest = max(row["date"] for row in country_rows)
        cutoff = month_shift(latest.year, latest.month, -(months - 1))
        included = [row for row in country_rows if (row["date"].year, row["date"].month) >= cutoff]
        monthly = defaultdict(lambda: {"units": 0, "records": 0})
        for row in included:
            key = (row["date"].year, row["date"].month)
            monthly[key]["records"] += 1
            monthly[key]["units"] += row["units_sold"] or 0
        ordered = sorted(monthly)
        last_key = ordered[-1] if ordered else (latest.year, latest.month)
        baseline_value = monthly[ordered[0]]["units"] if ordered else 0
        latest_value = monthly[last_key]["units"] if ordered else 0
        market_index = round(latest_value / baseline_value * 100) if baseline_value else 0
        prev_key = previous_month(*last_key)
        growth = growth_percent(latest_value, monthly.get(prev_key, {}).get("units", 0))
        prices = [row["price"] for row in included if row["price"] is not None]
        markets.append({"name": country, "code": country_code(country), "units_sold": sum(row["units_sold"] or 0 for row in included), "records": len(included), "average_price": round_num(sum(prices) / len(prices)) if prices else None, "growth": growth, "score": 0,
                        "index": market_index, "baseline_units": round_num(baseline_value), "latest_units": round_num(latest_value)})
    max_units = max((market["units_sold"] for market in markets), default=0)
    for market in markets:
        market["score"] = round(market["units_sold"] / max_units * 100) if max_units else 0
        market["status"] = growth_status(market["growth"])
    return {"product": product, "category": category, "months": months, "markets": markets}


def country_code(name):
    return {"South Korea": "KR", "Malaysia": "MY", "Singapore": "SG", "Thailand": "TH"}.get(name, "")
class ApiError(Exception):
    def __init__(self, status, message):
        self.status = status
        super().__init__(message)


AUTH_SCHEMA_LOCK = Lock()
AUTH_SCHEMA_READY = False
PASSWORD_ITERATIONS = 600_000
AUTH_REQUEST = local()


def ensure_auth_schema():
    global AUTH_SCHEMA_READY
    if AUTH_SCHEMA_READY:
        return
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise ApiError(503, "Account sign-in requires PostgreSQL. Set DATABASE_URL on the backend service.")
    with AUTH_SCHEMA_LOCK:
        if AUTH_SCHEMA_READY:
            return
        import psycopg
        with psycopg.connect(database_url) as connection:
            with connection.cursor() as cursor:
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS app_users (
                        id BIGSERIAL PRIMARY KEY,
                        name TEXT NOT NULL,
                        email TEXT NOT NULL UNIQUE,
                        password_hash TEXT,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                """)
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS app_sessions (
                        token_hash CHAR(64) PRIMARY KEY,
                        user_id BIGINT NOT NULL REFERENCES app_users(id) ON DELETE CASCADE,
                        expires_at TIMESTAMPTZ NOT NULL,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                    )
                """)
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS app_user_report_products (
                        user_id BIGINT NOT NULL REFERENCES app_users(id) ON DELETE CASCADE,
                        product_name TEXT NOT NULL,
                        category TEXT NOT NULL DEFAULT '',
                        source_country TEXT NOT NULL,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        PRIMARY KEY (user_id, product_name, category, source_country)
                    )
                """)
        AUTH_SCHEMA_READY = True


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS)
    return "pbkdf2_sha256${}${}${}".format(
        PASSWORD_ITERATIONS,
        base64.urlsafe_b64encode(salt).decode("ascii"),
        base64.urlsafe_b64encode(digest).decode("ascii"),
    )


def verify_password(password, stored):
    try:
        scheme, iterations, salt_text, digest_text = stored.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), base64.urlsafe_b64decode(salt_text), int(iterations))
        expected = base64.urlsafe_b64decode(digest_text)
        return hmac.compare_digest(digest, expected)
    except (ValueError, TypeError):
        return False


def session_token_hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def get_cookie(name):
    try:
        cookies = SimpleCookie()
        cookies.load(AUTH_REQUEST.handler.headers.get("Cookie", ""))
        return cookies[name].value if name in cookies else None
    except Exception:
        return None


def cookie_header(name, value, max_age=None, same_site="Lax"):
    parts = [f"{name}={value}", "Path=/", "HttpOnly", "Secure", f"SameSite={same_site}"]
    if max_age is not None:
        parts.append(f"Max-Age={max_age}")
    return "; ".join(parts)


def allowed_origin(origin):
    configured = [item.strip() for item in os.environ.get("CORS_ORIGINS", "http://localhost:5173,http://localhost:8443").split(",")]
    return bool(origin and origin in configured)


def public_user(row):
    return {"id": row[0], "name": row[1], "email": row[2]}


def issue_session(user_id, remember=True):
    ensure_auth_schema()
    token = secrets.token_urlsafe(32)
    lifetime = 30 * 24 * 60 * 60 if remember else 24 * 60 * 60
    import psycopg
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        with connection.cursor() as cursor:
            cursor.execute("INSERT INTO app_sessions (token_hash, user_id, expires_at) VALUES (%s, %s, NOW() + (%s * INTERVAL '1 second'))", (session_token_hash(token), user_id, lifetime))
    return token, lifetime


def current_user():
    ensure_auth_schema()
    token = get_cookie("beautytrend_session")
    if not token:
        raise ApiError(401, "Please log in to continue.")
    rows = db_rows("SELECT u.id, u.name, u.email FROM app_sessions s JOIN app_users u ON u.id=s.user_id WHERE s.token_hash=%s AND s.expires_at>NOW()", (session_token_hash(token),))
    if not rows:
        raise ApiError(401, "Your session has expired. Please log in again.")
    return public_user(rows[0])


def user_report_products(user_id):
    rows = db_rows(
        "SELECT product_name, category, source_country FROM app_user_report_products "
        "WHERE user_id=%s ORDER BY created_at, product_name",
        (user_id,),
    )
    return [{"name": row[0], "category": row[1], "sourceCountry": row[2]} for row in rows]


class Handler(BaseHTTPRequestHandler):
    def _headers(self, status, origin=None, extra_headers=None):
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        if allowed_origin(origin):
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Credentials", "true")
            self.send_header("Vary", "Origin")
        for name, value in (extra_headers or []):
            self.send_header(name, value)
        self.end_headers()

    def do_OPTIONS(self):
        self._headers(204, self.headers.get("Origin"))

    def do_GET(self):
        parsed = urlparse(self.path)
        AUTH_REQUEST.handler = self
        try:
            if parsed.path == "/api/auth/me":
                result = {"user": current_user()}
                body = json.dumps(result).encode("utf-8")
                self._headers(200, self.headers.get("Origin"))
                self.wfile.write(body)
                return
            if parsed.path == "/api/auth/report-products":
                user = current_user()
                body = json.dumps({"products": user_report_products(user["id"])}).encode("utf-8")
                self._headers(200, self.headers.get("Origin"))
                self.wfile.write(body)
                return
            result = api_result(parsed.path, parse_qs(parsed.query))
            body = json.dumps(result, ensure_ascii=False, allow_nan=False).encode("utf-8")
            self._headers(200, self.headers.get("Origin"))
        except ApiError as error:
            body = json.dumps({"error": str(error)}, ensure_ascii=False).encode("utf-8")
            self._headers(error.status, self.headers.get("Origin"))
        except Exception as error:
            print(f"API error: {error}", flush=True)
            body = json.dumps({"error": str(error)}, ensure_ascii=False).encode("utf-8")
            self._headers(500, self.headers.get("Origin"))
        self.wfile.write(body)

    def do_POST(self):
        AUTH_REQUEST.handler = self
        parsed = urlparse(self.path)
        origin = self.headers.get("Origin")
        try:
            if origin and not allowed_origin(origin):
                raise ApiError(403, "This website is not allowed to use the account API.")
            length = int(self.headers.get("Content-Length", "0"))
            if length < 0 or length > 16_384:
                raise ApiError(413, "Request is too large.")
            payload = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(payload, dict):
                raise ApiError(400, "Invalid request body.")
            if parsed.path == "/api/auth/report-products":
                user = current_user()
                action = payload.get("action", "add")
                import psycopg
                with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
                    with connection.cursor() as cursor:
                        cursor.execute("SELECT id FROM app_users WHERE id=%s FOR UPDATE", (user["id"],))
                        if action == "clear":
                            cursor.execute("DELETE FROM app_user_report_products WHERE user_id=%s", (user["id"],))
                        elif action in ("add", "remove"):
                            name = str(payload.get("name", "")).strip()
                            category = str(payload.get("category", "")).strip()
                            source_country = str(payload.get("sourceCountry", "")).strip()
                            if not name or len(name) > 500 or len(category) > 200 or source_country not in FILES:
                                raise ApiError(400, "Choose a valid product and source country.")
                            if action == "remove":
                                cursor.execute("DELETE FROM app_user_report_products WHERE user_id=%s AND product_name=%s AND category=%s AND source_country=%s", (user["id"], name, category, source_country))
                            else:
                                cursor.execute("SELECT COUNT(*) FROM app_user_report_products WHERE user_id=%s", (user["id"],))
                                if cursor.fetchone()[0] >= 5:
                                    cursor.execute("SELECT 1 FROM app_user_report_products WHERE user_id=%s AND product_name=%s AND category=%s AND source_country=%s", (user["id"], name, category, source_country))
                                    if not cursor.fetchone():
                                        raise ApiError(409, "Choose up to 5 products for one report.")
                                cursor.execute("INSERT INTO app_user_report_products (user_id, product_name, category, source_country) VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING", (user["id"], name, category, source_country))
                        elif action == "replace":
                            products = payload.get("products")
                            if not isinstance(products, list) or len(products) > 5:
                                raise ApiError(400, "A report can include up to 5 products.")
                            normalized = []
                            for product in products:
                                if not isinstance(product, dict):
                                    raise ApiError(400, "Invalid report product.")
                                name = str(product.get("name", "")).strip()
                                category = str(product.get("category", "")).strip()
                                source_country = str(product.get("sourceCountry", "")).strip()
                                if not name or len(name) > 500 or len(category) > 200 or source_country not in FILES:
                                    raise ApiError(400, "Choose valid products and source countries.")
                                normalized.append((user["id"], name, category, source_country))
                            cursor.execute("DELETE FROM app_user_report_products WHERE user_id=%s", (user["id"],))
                            cursor.executemany("INSERT INTO app_user_report_products (user_id, product_name, category, source_country) VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING", normalized)
                        else:
                            raise ApiError(400, "Unknown report product action.")
                body = json.dumps({"products": user_report_products(user["id"])}).encode("utf-8")
                self._headers(200, origin)
            elif parsed.path == "/api/auth/register":
                name = str(payload.get("name", "")).strip()
                email = str(payload.get("email", "")).strip().casefold()
                password = payload.get("password")
                if not name or len(name) > 120:
                    raise ApiError(400, "Enter your name (up to 120 characters).")
                if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
                    raise ApiError(400, "Enter a valid email address.")
                if not isinstance(password, str) or len(password) < 8 or len(password) > 1024:
                    raise ApiError(400, "Password must be between 8 and 1024 characters.")
                ensure_auth_schema()
                import psycopg
                try:
                    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
                        with connection.cursor() as cursor:
                            cursor.execute("INSERT INTO app_users (name,email,password_hash) VALUES (%s,%s,%s) RETURNING id,name,email", (name, email, hash_password(password)))
                            row = cursor.fetchone()
                except Exception as db_error:
                    if "unique" in str(db_error).lower() or getattr(db_error, "sqlstate", None) == "23505":
                        raise ApiError(409, "An account with this email already exists.")
                    raise
                user = public_user(row)
                token, lifetime = issue_session(row[0], bool(payload.get("remember", True)))
                body = json.dumps({"user": user}).encode("utf-8")
                self._headers(201, origin, [("Set-Cookie", cookie_header("beautytrend_session", token, lifetime, "None"))])
            elif parsed.path == "/api/auth/login":
                email = str(payload.get("email", "")).strip().casefold()
                password = payload.get("password")
                if not isinstance(password, str) or not password:
                    raise ApiError(400, "Enter your email and password.")
                ensure_auth_schema()
                rows = db_rows("SELECT id,name,email,password_hash FROM app_users WHERE lower(email)=%s", (email,))
                if not rows or not rows[0][3] or not verify_password(password, rows[0][3]):
                    raise ApiError(401, "Email or password is incorrect.")
                row = rows[0]
                token, lifetime = issue_session(row[0], bool(payload.get("remember", False)))
                body = json.dumps({"user": public_user(row[:3])}).encode("utf-8")
                self._headers(200, origin, [("Set-Cookie", cookie_header("beautytrend_session", token, lifetime, "None"))])
            elif parsed.path == "/api/auth/logout":
                token = get_cookie("beautytrend_session")
                if token and os.environ.get("DATABASE_URL"):
                    ensure_auth_schema()
                    import psycopg
                    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
                        with connection.cursor() as cursor:
                            cursor.execute("DELETE FROM app_sessions WHERE token_hash=%s", (session_token_hash(token),))
                body = b'{"ok":true}'
                self._headers(200, origin, [("Set-Cookie", cookie_header("beautytrend_session", "", 0, "None"))])
            else:
                raise ApiError(404, "Not found")
        except ApiError as error:
            body = json.dumps({"error": str(error)}).encode("utf-8")
            self._headers(error.status, origin)
        except Exception as error:
            print(f"API error: {error}", flush=True)
            body = json.dumps({"error": "The request could not be completed."}).encode("utf-8")
            self._headers(500, origin)
        self.wfile.write(body)

    def log_message(self, format_string, *args):
        print("%s - %s" % (self.address_string(), format_string % args), flush=True)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"BeautyTrend API ready at http://localhost:{PORT}", flush=True)
    print(f"Dataset folder: {DATA_DIR}", flush=True)
    server.serve_forever()

















