"""Fast unit tests that do not need Ollama:  python -m unittest discover tests"""
import unittest

from assistant.agents import is_not_found
from assistant.coordinator import Coordinator
from assistant.ingest import clean_text, sections_from_plain_text
from assistant.language import EN, ROMAN_UR, UR, detect_language, normalize_urdu_terms
from assistant.validation import numbers_in, translation_kept_numbers, validate_answer


class LanguageDetection(unittest.TestCase):
    def test_cases(self):
        cases = {
            "What is the fee for BS CS?": EN,
            "Is there a hostel for girls?": EN,
            "Fees structure for MBA": EN,
            "What is the main campus address?": EN,
            "What are the eligibility requirements for the PhD program?": EN,
            "I could not find this information in the official admissions documents.": EN,
            "BS computer science ki fees kitni hai?": ROMAN_UR,
            "mujhe scholarship kaise milegi": ROMAN_UR,
            "CUT-AT kab hoga?": ROMAN_UR,
            "بی ایس کمپیوٹر سائنس کی فیس کتنی ہے؟": UR,
            "داخلہ ٹیسٹ کب ہوگا؟": UR,
        }
        for text, lang in cases.items():
            self.assertEqual(detect_language(text), lang, text)


class UrduTerms(unittest.TestCase):
    def test_program_names_normalized(self):
        self.assertEqual(normalize_urdu_terms("ایم ایس میں داخلے کے لیے سی جی پی اے"),
                         "MS میں داخلے کے لیے CGPA")
        self.assertEqual(normalize_urdu_terms("پی ایچ ڈی کی فیس"), "PhD کی فیس")


class Validation(unittest.TestCase):
    SOURCES = {1: "BS Computer Science: PKR 145,000 per semester",
               2: "Admission fee: PKR 30,000 (one-time, non-refundable)"}

    def test_grounded_answer_passes(self):
        v = validate_answer("The fee is PKR 145,000 per semester [1].", self.SOURCES)
        self.assertTrue(v.passed)
        self.assertEqual(v.cited, [1])

    def test_wrong_number_fails(self):
        v = validate_answer("The fee is PKR 150,000 per semester [1].", self.SOURCES)
        self.assertFalse(v.passed)
        self.assertEqual(v.unsupported_numbers, ["150000"])

    def test_missing_and_invalid_citations_fail(self):
        self.assertFalse(validate_answer("The fee is PKR 145,000.", self.SOURCES).passed)
        self.assertFalse(validate_answer("The fee is PKR 145,000 [7].", self.SOURCES).passed)

    def test_urdu_digits_and_separators(self):
        self.assertEqual(numbers_in("فیس ۱۴۵،۰۰۰ روپے [1]"), {"145000"})
        self.assertEqual(translation_kept_numbers("PKR 145,000 and 30,000", "PKR 145000"), ["30000"])


class NotFoundDetection(unittest.TestCase):
    def test_only_bare_not_found_counts(self):
        self.assertTrue(is_not_found("NOT_FOUND"))
        self.assertTrue(is_not_found("NOT FOUND."))
        self.assertFalse(is_not_found("- The CGPA is 3.00 [1].\n- The rest is not found in the documents."))


class PdfCleaning(unittest.TestCase):
    def test_rejoins_wrapped_lines_and_detects_headings(self):
        raw = ("Admission Policies   \n   \nDeferment of Admission    \n\n"
               "Students may defer their admis-\nsion by one academic   \nyear only once.  \n")
        title, sections = sections_from_plain_text(clean_text(raw), "fallback")
        self.assertEqual(title, "Admission Policies")
        self.assertEqual(sections, [("Deferment of Admission",
                                     "Students may defer their admission by one academic year only once.")])


class KeywordRouting(unittest.TestCase):
    def test_scores(self):
        s = Coordinator.keyword_scores("What is the tuition fee for BS Computer Science?")
        self.assertEqual(max(s, key=s.get), "fees_scholarships")
        s = Coordinator.keyword_scores("When is the CUT-AT held?")
        self.assertEqual(max(s, key=s.get), "admission_tests")


if __name__ == "__main__":
    unittest.main()
