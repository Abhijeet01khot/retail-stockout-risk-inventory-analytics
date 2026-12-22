"""Compile public StockSight aggregates into an offline Power BI Desktop project."""

import csv
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "reports" / "phase10"
OUT = ROOT / "powerbi"
REPORT = OUT / "StockSight.Report"
MODEL = OUT / "StockSight.SemanticModel"
DEFINITION = REPORT / "definition"
SCHEMAS = "https://developer.microsoft.com/json-schemas/fabric/item/"


def save(file, obj):
    file.parent.mkdir(exist_ok=True, parents=True)
    file.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def tag(name):
    return str(uuid5(NAMESPACE_URL, "stocksight/" + name))


NUMBER = "#,0"
PERCENT = "0.00%"
MONEY = '"₹"#,0;-"₹"#,0;"₹"0'
MEASURES = {
    "Noon": {
        "Total checks": ("SUM(Noon[Checks])", NUMBER),
        "Stockouts found": ("SUM(Noon[ModelHits])", NUMBER),
        "Extra hits": ("[Stockouts found] - SUM(Noon[HistoryHits])", NUMBER),
        "Model precision": ("DIVIDE([Stockouts found], [Total checks])", PERCENT),
        "History precision": ("DIVIDE(SUM(Noon[HistoryHits]), [Total checks])", PERCENT),
        "Event recall": ("DIVIDE([Stockouts found], SUM(Noon[Events]))", PERCENT),
    },
    "Shelves": {
        "Product hours": ("SUM(Shelves[Observations])", NUMBER),
        "Hours flagged": ("SUM(Shelves[Flagged])", NUMBER),
        "Availability": ("DIVIDE([Product hours] - [Hours flagged], [Product hours])", PERCENT),
        "New stockout rate": ("DIVIDE(SUM(Shelves[NewFlags]), SUM(Shelves[AtRisk]))", PERCENT),
        "Flagged share": ("DIVIDE([Hours flagged], [Product hours])", PERCENT),
        "Peak hour": ("""VAR HourRates = ADDCOLUMNS(VALUES(Shelves[HourLabel]), "@rate", [New stockout rate])
VAR Peak = TOPN(1, FILTER(HourRates, NOT ISBLANK([@rate])), [@rate], DESC, Shelves[HourLabel], ASC)
RETURN COALESCE(MAXX(Peak, Shelves[HourLabel]), "N/A")""", None),
    },
    "Demand": {
        "Chosen method": ('SELECTEDVALUE(Demand[Method], "Weekday blend")', None),
        "Store day WAPE": ("DIVIDE(SUM(Demand[AbsoluteError]), SUM(Demand[Actual]))", PERCENT),
        "Test WAPE": ("""VAR MethodName = [Chosen method]
RETURN CALCULATE([Store day WAPE], Demand[Method] = MethodName)""", PERCENT),
        "Estimated gap": ("""VAR MethodName = [Chosen method]
RETURN CALCULATE(SUM(Demand[Estimated]) - SUM(Demand[Observed]), Demand[Method] = MethodName)""", "#,0.00"),
        "Hours masked": ("CALCULATE(SUM(Demand[MaskedHours]), REMOVEFILTERS(Demand[Method]), Demand[Method] = \"Weekday blend\")", NUMBER),
    },
    "Budget": {
        "Check limit": ("SELECTEDVALUE(Budget[DailyLimit], 5)", NUMBER),
        "Planned checks": ("""VAR K = [Check limit]
RETURN CALCULATE(SUM(Budget[Inspections]), Budget[DailyLimit] = K)""", NUMBER),
        "Identified events": ("""VAR K = [Check limit]
RETURN CALCULATE(SUM(Budget[ModelHits]), Budget[DailyLimit] = K)""", NUMBER),
        "Labor hours": ("DIVIDE([Planned checks], 30)", "#,0.0"),
        "Model net": ("[Identified events] * [Success rate] * 60 - [Planned checks] * 5", MONEY),
        "History net": ("""VAR K = [Check limit]
VAR Hits = CALCULATE(SUM(Budget[HistoryHits]), Budget[DailyLimit] = K)
RETURN Hits * [Success rate] * 60 - [Planned checks] * 5""", MONEY),
    },
    "Intervention": {
        "Success rate": ("DIVIDE(SELECTEDVALUE(Intervention[SuccessPct], 20), 100)", "0%"),
    }
}


def make_table(name):
    if name == "Intervention":
        headers, rows = ["SuccessPct"], [["10"], ["20"], ["30"]]
    else:
        with (DATA / f"{name}.csv").open(encoding="utf-8") as file:
            headers, *rows = csv.reader(file)
    columns, conversions = [], []
    types = {"string": "type text", "double": "type number", "int64": "Int64.Type"}
    for col in headers:
        kind = "int64"
        if col in ("City", "Category", "DayLabel", "HourLabel", "Method"):
            kind = "string"
        elif col in ("Actual", "AbsoluteError", "Observed", "Estimated"):
            kind = "double"
        columns.append(dict(name=col, dataType=kind, sourceColumn=col, summarizeBy="none",
                            lineageTag=tag(name + "/" + col)))
        conversions.append('{"' + col + '", ' + types[kind] + '}')
    # A typed literal table keeps the project offline and avoids private path parameters.
    records = ["    {" + ", ".join(json.dumps(v) for v in row) + "}" for row in rows]
    expression = ["let", '  Source = #table({' + ', '.join(map(json.dumps, headers)) + '}, {',
                  *(',\n'.join(records)).splitlines(), '  }),',
                  '  Typed = Table.TransformColumnTypes(Source, {' + ', '.join(conversions) + '}, "en-US")',
                  'in', '  Typed']
    measures = []
    for measure, (formula, fmt) in MEASURES[name].items():
        item = dict(name=measure, expression=formula.splitlines(), lineageTag=tag(name + "/" + measure))
        if fmt:
            item["formatString"] = fmt
        measures.append(item)
    return dict(name=name, lineageTag=tag(name), columns=columns, measures=measures,
                partitions=[dict(name=name, mode="import", source=dict(type="m", expression=expression))])


def model():
    save(OUT / "StockSight.pbip", {
        "version": "1.0", "artifacts": [{"report": {"path": REPORT.name}}],
        "settings": {"enableAutoRecovery": True}})
    save(MODEL / "definition.pbism", {"$schema": SCHEMAS + "semanticModel/definitionProperties/1.0.0/schema.json",
                                      "version": "1.0", "settings": {}})
    save(MODEL / "model.bim", {
        "name": "StockSight", "compatibilityLevel": 1601,
        "model": {"culture": "en-US", "defaultPowerBIDataSourceVersion": "powerBI_V3",
                  "sourceQueryCulture": "en-US",
                  "dataAccessOptions": {"legacyRedirects": True, "returnErrorValuesAsNull": True},
                  "tables": [make_table(name) for name in MEASURES]}})
    save(REPORT / "definition.pbir", {
        "$schema": SCHEMAS + "report/definitionProperties/1.0.0/schema.json",
        "version": "4.0", "datasetReference": {"byPath": {"path": "../" + MODEL.name}}})



def definition(kind, schema_version, **values):
    return {"$schema": SCHEMAS + f"report/definition/{kind}/{schema_version}/schema.json", **values}


NAVY, TEAL, GRAY = "#102F43", "#007365", "#466479"
WHITE, MINT, PAPER = "#FFFFFF", "#D7F1E9", "#EFF4F4"


def literal(value):
    if isinstance(value, bool):
        token = str(value).lower()
    elif isinstance(value, str):
        token = "'" + value.replace("'", "''") + "'"
    else:
        token = str(value) + "D"
    return {"expr": {"Literal": {"Value": token}}}


def color(hexcode):
    return {"solid": {"color": literal(hexcode)}}


def props(**values):
    return [{"properties": values}]


def background(fill):
    return props(show=literal(True), color=color(fill), transparency=literal(0))


def field(table, col):
    kind = "Measure" if col in MEASURES[table] else "Column"
    return {kind: {"Expression": {"SourceRef": {"Entity": table}}, "Property": col}}


def project(table, col, active=False):
    result = dict(field=field(table, col), queryRef=f"{table}.{col}", nativeQueryRef=col)
    if active:
        result["active"] = True
    return result


class Page:
    def __init__(self, index, label, table, heading, context, note):
        self.name = f"{index:020x}"
        self.path = DEFINITION / "pages" / self.name
        self.table = table
        self.index = index
        self.count = 0
        save(self.path / "page.json", definition("page", "1.3.0", name=self.name, displayName=label,
             width=1280, height=720, displayOption="FitToPage",
             objects={"background": props(color=color(PAPER), transparency=literal(0))}))
        self.text((0, 0, 1280, 82), "   StockSight     /     " + heading, 25, WHITE, NAVY)
        self.text((24, 92, 1232, 44), context, 14, GRAY, PAPER)
        self.text((24, 645, 1232, 55), note, 14, NAVY, MINT)

    def add(self, box, visual, fill=WHITE):
        self.count += 1
        x, y, w, h = box
        name = self.name[:1] + f"{self.index:03x}{self.count:016x}"
        visual.setdefault("visualContainerObjects", {})["background"] = background(fill)
        pos = dict(x=x, y=y, width=w, height=h, z=self.count * 1000, tabOrder=self.count * 1000)
        save(self.path / "visuals" / name / "visual.json", definition(
            "visualContainer", "2.1.0", name=name, position=pos, visual=visual))

    def text(self, box, content, size, ink, fill):
        style = dict(fontFamily="Segoe UI Semibold", fontSize=f"{size}pt", color=ink)
        runs = [{"value": content, "textStyle": style}]
        self.add(box, {"visualType": "textbox", "objects": {
            "general": props(paragraphs=[{"textRuns": runs, "horizontalTextAlignment": "left"}])}}, fill)

    def cards(self, items):
        for i, measure in enumerate(items):
            query = {"queryState": {"Values": {"projections": [project(self.table, measure)]}}}
            self.add((24 + i * 311, 146, 299, 110), {
                "visualType": "card", "query": query,
                "objects": {"labels": props(color=color(TEAL), labelDisplayUnits=literal(1), displayUnits=literal(1),
                                             fontSize=literal(26 if self.table != "Demand" else 21)),
                            "categoryLabels": props(show=literal(True), color=color(GRAY), fontSize=literal(12))}})

    def chart(self, side, kind, col, values, title, descending=False, table=None):
        table = table or self.table
        roles = {"Category": {"projections": [project(table, col, True)]},
                 "Y": {"projections": [project(self.table, v) for v in values]}}
        sort = {"field": field(self.table, values[0]) if descending else field(table, col),
                "direction": "Descending" if descending else "Ascending"}
        style = {"legend": props(show=literal(len(values) > 1), position=literal("Top")),
                 "categoryAxis": props(showAxisTitle=literal(False), axisType=literal("Categorical")),
                 "valueAxis": props(showAxisTitle=literal(False))}
        if len(values) == 1:
            style["dataPoint"] = props(defaultColor=color(TEAL))
        if kind == "lineChart":
            style["lineStyles"] = props(showMarker=literal(True), strokeWidth=literal(3))
        title_props = props(show=literal(True), text=literal(title),
                            fontColor=color(NAVY), fontSize=literal(14), alignment=literal("left"))
        self.add((24, 273, 712, 355) if side == 0 else (752, 273, 504, 355),
                 {"visualType": kind, "objects": style,
                  "query": {"queryState": roles, "sortDefinition": {"sort": [sort]}},
                  "visualContainerObjects": {"title": title_props}})


def report():
    save(DEFINITION / "version.json", definition("versionMetadata", "1.0.0", version="2.0.0"))
    save(DEFINITION / "report.json", definition("report", "2.0.0", themeCollection={
        "baseTheme": {"name": "CY24SU10", "reportVersionAtImport": "5.60", "type": "SharedResources"}},
        settings={"useStylableVisualContainerHeader": True, "exportDataMode": "AllowSummarized"}))
    pages = []
    p = Page(1, "01   Executive review", "Noon", "Which products deserve a noon check?",
             "26 Jun to 2 Jul 2024     /     Up to five checks per store per day     /     Select a city or date to compare performance",
             "Pilot the model alongside the 28-day rule. Extra hits count additional stockouts identified at the same workload.")
    p.cards(["Total checks", "Stockouts found", "Extra hits", "Event recall"])
    p.chart(0, "lineChart", "DayLabel", ["Model precision", "History precision"], "Share of checks that found a stockout by day")
    p.chart(1, "clusteredBarChart", "City", ["Extra hits"], "Additional hits by city", True)
    pages.append(p.name)

    p = Page(2, "02   Shelf availability", "Shelves", "When does availability start to fall?",
             "28 Mar to 25 Jun 2024     /     06:00 to 21:59     /     Select a category to inspect its hourly pattern",
             "Test a shelf check before the peak. New flags use previously available items only. The first hour has no prior comparison.")
    p.cards(["Product hours", "Hours flagged", "Availability", "Peak hour"])
    p.chart(0, "lineChart", "HourLabel", ["New stockout rate"], "Share of available items newly flagged out")
    p.chart(1, "clusteredBarChart", "Category", ["Flagged share"], "Flagged hours as a share of exposure", True)
    pages.append(p.name)

    p = Page(3, "03   Hidden demand", "Demand", "How much demand could be hidden?",
             "12 to 25 Jun 2024     /     Normalized sales units     /     Select one method to compare it with the default weekday blend",
             "Lower error is better. WAPE uses masked in-stock hours. The estimated gap uses real flags and cannot establish lost revenue.")
    p.cards(["Chosen method", "Hours masked", "Test WAPE", "Estimated gap"])
    p.chart(0, "clusteredColumnChart", "DayLabel", ["Estimated gap"], "Estimated demand less recorded sales during flags")
    p.chart(1, "clusteredBarChart", "Method", ["Store day WAPE"], "Store-day forecast error by method", True)
    pages.append(p.name)

    p = Page(4, "04   Inspection budget", "Budget", "Is another check worth the time?",
             "26 Jun to 2 Jul 2024     /     Select a limit or a success rate. Hold Ctrl to combine selections. Defaults are five checks and 20%.",
             "Illustrative only. Each check costs ₹5 and takes two minutes. Each successful intervention preserves ₹60 in contribution.")
    p.cards(["Check limit", "Identified events", "Labor hours", "Model net"])
    p.chart(0, "clusteredColumnChart", "DailyLimit", ["Model net", "History net"], "Modeled weekly net by daily limit (INR)")
    p.chart(1, "clusteredBarChart", "SuccessPct", ["Model net"], "Model net by success rate (%)", table="Intervention")
    pages.append(p.name)
    save(DEFINITION / "pages/pages.json", definition("pagesMetadata", "1.0.0", pageOrder=pages, activePageName=pages[0]))


if __name__ == "__main__":
    model()
    report()
