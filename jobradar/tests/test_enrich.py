"""Unit tests for the pure text helpers in jobradar.enrich."""
import pytest

from jobradar import enrich


@pytest.fixture(scope="module")
def lexicon():
    return enrich.load_lexicon()


class TestHtmlToText:
    def test_strips_tags_and_keeps_paragraph_breaks(self):
        out = enrich.html_to_text("<p>Hello <b>world</b></p><p>Second</p>")
        assert out == "Hello world\n\nSecond"

    def test_unescapes_double_escaped_greenhouse_content(self):
        out = enrich.html_to_text("&lt;p&gt;Fish &amp;amp; chips&lt;/p&gt;")
        assert out == "Fish & chips"

    def test_list_items_become_bullets(self):
        out = enrich.html_to_text("<ul><li>SQL</li><li>Python</li></ul>")
        assert out == "• SQL\n• Python"

    def test_empty_input(self):
        assert enrich.html_to_text(None) == ""


class TestRoleFamily:
    @pytest.mark.parametrize("title,family", [
        ("Senior Data Analyst", "Analytics"),
        ("Product Analyst - Payments", "Analytics"),
        ("Analytics Engineer", "Engineering"),
        ("Data Engineer II", "Engineering"),
        ("Data Scientist, Pricing", "Science"),
        ("Machine Learning Engineer", "ML / AI"),
        ("AI Engineer (LLMs)", "ML / AI"),
        ("Business Intelligence Developer", "Analytics"),
        ("Quantitative Researcher", "Science"),
    ])
    def test_data_titles(self, title, family):
        assert enrich.role_family(title) == family

    @pytest.mark.parametrize("title", [
        "Account Manager", "Backend Engineer", "Data Center Technician",
        "Financial Analyst", "Security Analyst", "Head of Data Protection",
        "Stage AI Content & Communicatie", "Accounting & Reporting Intern",
        "Product Manager - Business Intelligence", "AI Forward Deployed Engineer",
    ])
    def test_non_data_titles(self, title):
        assert enrich.role_family(title) is None


class TestSeniority:
    @pytest.mark.parametrize("title,level", [
        ("Data Analyst Intern", "Intern"),
        ("Graduate Data Scientist", "Junior"),
        ("Campus Quantitative Researcher (Full-Time)", "Junior"),
        ("Junior Data Engineer", "Junior"),
        ("Medior BI Developer", "Mid"),
        ("Senior Data Scientist", "Senior"),
        ("Staff Machine Learning Engineer", "Senior"),
        ("Lead Data Engineer", "Lead"),
        ("Data Analyst", "Mid"),
    ])
    def test_levels(self, title, level):
        assert enrich.seniority(title) == level


class TestDutch:
    def test_requirement_detected(self):
        assert enrich.dutch_required("You speak fluent Dutch and English.")
        assert enrich.dutch_required("Dutch language is a must")
        assert enrich.dutch_required("Native-level Dutch is required")

    def test_nice_to_have_is_not_required(self):
        assert not enrich.dutch_required("Dutch is a plus, but not required.")
        assert not enrich.dutch_required("Speaking Dutch is nice to have")

    def test_dutch_text_counts_as_required(self):
        text = "Wij zoeken een data analist die van de cijfers houdt en het team versterkt. Je werkt met een groot team voor de klant."
        assert enrich.is_dutch_text(text)
        assert enrich.dutch_required(text)

    def test_english_text(self):
        assert not enrich.is_dutch_text("We are looking for a data analyst who loves numbers and works with the team.")


class TestSalary:
    def test_monthly_range_dutch_format(self):
        s = enrich.parse_salary("Salary: € 4.000 - € 5.500 gross per month")
        assert s == {"min": 4000, "max": 5500, "period": "month", "monthly_min": 4000}

    def test_yearly_range_with_k(self):
        s = enrich.parse_salary("Compensation €65k–€80k per year")
        assert s["min"] == 65000 and s["max"] == 80000 and s["period"] == "year"
        assert s["monthly_min"] == round(65000 / 12.96)

    def test_yearly_comma_format(self):
        s = enrich.parse_salary("EUR 60,000 - 75,000 annually")
        assert (s["min"], s["max"], s["period"]) == (60000, 75000, "year")

    def test_single_value_monthly(self):
        s = enrich.parse_salary("up to €5,200 per month")
        assert (s["min"], s["max"]) == (5200, 5200)

    def test_no_salary(self):
        assert enrich.parse_salary("Competitive salary and great benefits") is None

    def test_ignores_budget_amounts_without_period(self):
        assert enrich.parse_salary("You get a €1,500 learning budget and a laptop") is None

    def test_k_on_high_end_applies_to_low_end(self):
        s = enrich.parse_salary("Salary €60–80k per year")
        assert (s["min"], s["max"], s["period"]) == (60000, 80000, "year")

    def test_structured_range_with_bad_values_is_none(self):
        assert enrich.salary_from_range("60k", "competitive", "year") is None

    def test_ignores_perks_next_to_other_amounts(self):
        text = "a travel budget: €1.5k after 2 years and €3k after 4 years.\n€1500 annual learning budget\n€60 monthly allowance"
        assert enrich.parse_salary(text) is None

    def test_range_with_salary_label_infers_period(self):
        s = enrich.parse_salary("Salary range: €4,000 - €5,000 depending on experience")
        assert s["period"] == "month" and s["min"] == 4000

    def test_ignores_non_salary_amounts(self):
        assert enrich.parse_salary("We process €1 trillion in payments every year") is None

    def test_from_structured_range(self):
        s = enrich.salary_from_range(48000, 60000, "year")
        assert s["monthly_min"] == round(48000 / 12.96)
        assert enrich.salary_from_range(None, None, "month") is None


class TestSkills:
    def test_extracts_canonical_names(self, lexicon):
        text = "You know Python, SQL (Postgres) and dbt. Experience with Power BI or Looker. R is a plus."
        got = enrich.extract_skills(text, lexicon)
        for name in ["Python", "SQL", "dbt", "Power BI", "Looker", "R"]:
            assert name in got

    def test_case_sensitive_r_and_no_false_positive(self, lexicon):
        got = enrich.extract_skills("Our R&D team, a regular role, with rest", lexicon)
        assert "R" not in got

    def test_java_not_matched_by_javascript(self, lexicon):
        got = enrich.extract_skills("JavaScript developer", lexicon)
        assert "Java" not in got and "TypeScript" in got

    def test_order_follows_lexicon_and_is_unique(self, lexicon):
        got = enrich.extract_skills("SQL python SQL Python", lexicon)
        assert got == ["Python", "SQL"]
