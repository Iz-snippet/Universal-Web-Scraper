"""Core functionality checks, runnable with: python -m unittest discover -s tests"""
import unittest
from bs4 import BeautifulSoup
import pandas as pd

from services.extraction_engine import extract_records
from services.export_manager import build_export
from utils.validators import URLValidationError, validate_public_url
from utils.helpers import suggest_fields

class CoreTests(unittest.TestCase):
    def test_semantic_article_extraction(self):
        html='<html><head><meta property="og:description" content="Summary"></head><body><article><h2>Headline</h2><p>Body</p><a href="/story">Read</a></article></body></html>'
        records=extract_records(html,"https://example.com/",[{"name":"title"},{"name":"description"},{"name":"url"}])
        self.assertEqual(len(records),1)
        self.assertIn("Headline",records[0]["title"])
        self.assertEqual(records[0]["url"],"https://example.com/story")

    def test_jsonld_product_extraction(self):
        html='<script type="application/ld+json">{"@type":"Product","name":"Lamp","description":"A lamp","offers":{"price":"19.90"}}</script>'
        records=extract_records(html,"https://example.com/p",[{"name":"title"},{"name":"price"}])
        self.assertEqual(records[0],{"title":"Lamp","price":"19.90"})

    def test_exports(self):
        frame=pd.DataFrame([{"title":"=1+1","value":3}])
        for fmt in ("csv","xlsx","json","txt","html","xml"):
            content,mime,ext=build_export(frame,fmt)
            self.assertTrue(content)
            self.assertEqual(ext,fmt)
        self.assertIn("'=1+1",build_export(frame,"csv")[0])

    def test_field_suggestions(self):
        self.assertEqual(suggest_fields("Extract article titles, descriptions, and dates"),["title","description","date"])

    def test_local_url_blocked(self):
        with self.assertRaises(URLValidationError): validate_public_url("http://127.0.0.1/admin")

if __name__ == "__main__": unittest.main()
