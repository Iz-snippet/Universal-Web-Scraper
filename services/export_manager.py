"""Safe and consistent serialization for the supported download formats."""
import html
import json
import re
from io import BytesIO
import pandas as pd

def _safe(value):
    if not isinstance(value,str): return value
    # Prevent spreadsheet formula execution while retaining the original visible text.
    return "'"+value if value[:1] in ("=","+","-","@","\t","\r") else value

def build_export(frame: pd.DataFrame, fmt: str):
    safe=frame.copy().map(_safe)
    fmt=fmt.lower()
    if fmt=="csv": return safe.to_csv(index=False,encoding="utf-8-sig"),"text/csv","csv"
    if fmt=="xlsx":
        stream=BytesIO()
        with pd.ExcelWriter(stream,engine="openpyxl") as writer: safe.to_excel(writer,index=False,sheet_name="Scraped data")
        return stream.getvalue(),"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet","xlsx"
    if fmt=="json": return safe.to_json(orient="records",force_ascii=False,indent=2,date_format="iso"),"application/json","json"
    if fmt=="txt": return safe.to_csv(index=False,sep="\t"),"text/plain","txt"
    if fmt=="html": return safe.to_html(index=False,escape=True,border=0),"text/html","html"
    if fmt=="xml":
        cols=[]
        for column in safe.columns:
            name=re.sub(r"[^A-Za-z0-9_.-]","_",str(column)) or "field"
            if not re.match(r"[A-Za-z_]",name): name="field_"+name
            cols.append(name)
        body=[]
        for _,row in safe.iterrows():
            body.append("  <record>\n"+"\n".join(f"    <{name}>{html.escape('' if pd.isna(val) else str(val))}</{name}>" for name,val in zip(cols,row))+"\n  </record>")
        return "<?xml version=\"1.0\" encoding=\"utf-8\"?>\n<records>\n"+"\n".join(body)+"\n</records>","application/xml","xml"
    raise ValueError("Unsupported export format.")
