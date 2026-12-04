"""Site-agnostic extraction from structured metadata and semantic HTML."""
import json
from urllib.parse import urljoin

from bs4 import BeautifulSoup

def _meta(soup, keys):
    for key in keys:
        tag = soup.find("meta", attrs={"property": key}) or soup.find("meta", attrs={"name": key})
        if tag and tag.get("content"): return tag["content"].strip()

def _jsonld_objects(soup):
    objects=[]
    for script in soup.select('script[type="application/ld+json"]'):
        try:
            value=json.loads(script.string or script.get_text())
            objects.extend(value if isinstance(value,list) else [value])
        except (ValueError, TypeError): pass
    return objects

def _flatten_jsonld(items):
    out=[]
    def visit(item):
        if isinstance(item,dict):
            if "@graph" in item: visit(item["@graph"])
            elif "@type" in item:
                t=item["@type"]
                if isinstance(t,list): t=" ".join(t)
                if any(word in str(t).lower() for word in ("article","product","newsarticle","blogposting","video","socialmediapost")): out.append(item)
                for val in item.values():
                    if isinstance(val,(dict,list)): visit(val)
            else:
                for val in item.values():
                    if isinstance(val,(dict,list)): visit(val)
        elif isinstance(item,list):
            for x in item: visit(x)
    visit(items)
    return out

def extract_records(html: str, base_url: str, fields: list[dict]) -> list[dict]:
    soup=BeautifulSoup(html,"html.parser")
    # Only data extraction: never execute or render untrusted HTML in the application UI.
    for node in soup(["script","style","noscript","iframe"]): node.decompose()
    cards=soup.select("article") or soup.select("[itemtype*='Article'], [itemtype*='Product'], [class*='post'], [class*='product'], [class*='card']")
    structured=_flatten_jsonld(_jsonld_objects(BeautifulSoup(html,"html.parser")))
    if not cards and structured: return [_structured_row(obj, fields, base_url) for obj in structured]
    if not cards: cards=[soup]
    result=[]
    for card in cards:
        row={}
        for field in fields:
            name=field.get("name","").strip(); selector=field.get("selector","").strip(); attr=field.get("attribute","text").strip()
            if not name: continue
            elem=card.select_one(selector) if selector else _semantic_element(card,name)
            value=None
            if elem:
                value=elem.get(attr) if attr!="text" else elem.get_text(" ",strip=True)
                if value and attr in {"href","src"}: value=urljoin(base_url,value)
            if value is None and card is soup: value=_fallback_value(soup,name,base_url)
            row[name]=value
        if any(v not in (None,"") for v in row.values()): result.append(row)
    # If semantic analysis finds one meaningful page-level result, preserve it.
    return result

def extract_json_records(payload, fields):
    """Recursively map public JSON objects to requested fields by property name."""
    requested={str(f.get("name","")).strip().casefold():str(f.get("name","")).strip() for f in fields if f.get("name")}
    rows=[]
    def visit(value):
        if isinstance(value,dict):
            row={}
            for key,item in value.items():
                target=requested.get(str(key).casefold())
                if target:
                    if isinstance(item,(str,int,float,bool)) or item is None: row[target]=item
                    elif isinstance(item,dict): row[target]=item.get("name") or item.get("url")
            if row: rows.append(row)
            for child in value.values():
                if isinstance(child,(dict,list)): visit(child)
        elif isinstance(value,list):
            for child in value: visit(child)
    visit(payload)
    return rows

def _semantic_element(card,name):
    n=name.lower()
    mapping={"title":"h1, h2, h3, [itemprop='headline'], [itemprop='name']","headline":"h1, h2, h3, [itemprop='headline']","name":"h1, h2, h3, [itemprop='name']","description":"[itemprop='description'], p, [class*='description'], [class*='summary']","summary":"[itemprop='description'], p, [class*='summary']","content":"[itemprop='articleBody'], [class*='content'], p","author":"[rel='author'], [itemprop='author'], [class*='author'], [class*='byline']","username":"[class*='author'], [class*='user']","date":"time[datetime], [itemprop='datePublished'], [class*='date'], [class*='time']","publication date":"time[datetime], [itemprop='datePublished'], time","price":"[itemprop='price'], [class*='price']","rating":"[itemprop='ratingValue'], [class*='rating']","score":"[class*='score'], [class*='vote']","comments":"[class*='comment']","views":"[class*='view']","url":"a[href]","link":"a[href]"}
    return card.select_one(mapping.get(n, "[itemprop='"+n.replace(" ","")+"'], [class*='"+n.split()[0]+"']"))

def _fallback_value(soup,name,base_url):
    n=name.lower()
    if n in ("title","headline","name"): return _meta(soup,["og:title","twitter:title"]) or (soup.title.get_text(strip=True) if soup.title else None) or (soup.h1.get_text(" ",strip=True) if soup.h1 else None)
    if n in ("description","summary","content"): return _meta(soup,["og:description","description","twitter:description"])
    if n in ("author","username"): return _meta(soup,["author","article:author"])
    if n in ("date","publication date"): return _meta(soup,["article:published_time","datePublished","date"])
    if n in ("url","link"): return _meta(soup,["og:url"]) or base_url
    return None

def _structured_row(obj, fields, base_url):
    vals={"title":obj.get("headline") or obj.get("name"),"description":obj.get("description"),"author":obj.get("author"),"date":obj.get("datePublished"),"publication date":obj.get("datePublished"),"url":obj.get("url") or base_url,"price":obj.get("offers",{}).get("price") if isinstance(obj.get("offers"),dict) else None,"rating":obj.get("aggregateRating",{}).get("ratingValue") if isinstance(obj.get("aggregateRating"),dict) else None}
    out={}
    for field in fields:
        key=field.get("name",""); value=vals.get(key.lower())
        if key and value is None: value=obj.get(key)
        if isinstance(value,dict): value=value.get("name") or value.get("url") or str(value)
        out[key]=value
    return out
