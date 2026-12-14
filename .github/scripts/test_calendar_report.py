import datetime as dt
import unittest
from unittest.mock import patch

import check_match_calendar as check


def fixture(identifier, title, date, time, opponent, location="Zaal"):
    return dict(id=identifier, title=title, date=date, time=time,
                team="J18", home=False, opponent=opponent, location=location)


class ReportLayoutTests(unittest.TestCase):
    def test_orders_both_sources_and_marks_changed_or_missing_fields(self):
        clubee = [fixture("1", "Clubee laat", "2026-12-19", "18:00", "gent"),
                  fixture("2", "Verplaatste wedstrijd", "2026-12-27", "15:00", "eeklo")]
        twizzit = [fixture("3", "HBC Izegem - J18", "2026-12-19", "16:30", "izegem"),
                   fixture("4", "Eeklo - J18", "2026-12-18", "14:00", "eeklo", "Sporthal Krekel")]
        plain, markup = check.render_report(clubee, twizzit, [], dt.date(2026, 12, 14))
        for value in (plain, markup):
            self.assertLess(value.index("Verplaatste wedstrijd"), value.index("HBC Izegem - J18"))
            self.assertLess(value.index("HBC Izegem - J18"), value.index("Clubee laat"))
            self.assertIn("Niet gevonden in Clubee", value)
            self.assertIn("Niet gevonden in Twizzit", value)
            self.assertIn("Uur verschilt", value)
            self.assertIn("Locatie controleren", value)
        self.assertIn("<table", markup)
        self.assertIn("Open wedstrijd in Clubee", markup)

    def test_unknown_or_ambiguous_is_not_called_missing(self):
        clubee = [fixture("1", "A", "2026-12-19", "18:00", "gent"),
                  fixture("2", "B", "2026-12-20", "18:00", "gent")]
        twizzit = [fixture("3", "A of B", "2026-12-21", "18:00", "gent"),
                   dict(fixture("4", "Tornooi", "2026-12-22", "16:00", ""), team=None)]
        plain, _ = check.render_report(clubee, twizzit, [], dt.date(2026, 12, 14))
        self.assertIn("Geen eenduidige koppeling in Clubee: A of B", plain)
        self.assertIn("Alleen in Twizzit: ploeg of tegenstander niet herkend: Tornooi", plain)

    def test_incomplete_report_is_explicit_and_escapes_all_source_values(self):
        entry = fixture("3", "<script>alert(1)</script>", "2026-12-19", "16:30", "izegem", "<b>Zaal</b>")
        plain, markup = check.render_report([], [entry], ["<error>"], dt.date(2026, 12, 14))
        self.assertIn("ONVOLLEDIGE CONTROLE", plain)
        self.assertIn("Niet gevonden in opgehaalde gegevens van Clubee", plain)
        self.assertIn("&lt;script&gt;", markup)
        self.assertNotIn("<script>", markup)
        self.assertIn("&lt;error&gt;", markup)

    def test_html_is_the_email_alternative_and_plain_text_is_kept(self):
        with patch.dict(check.os.environ, {"SMTP_PASSWORD": "fake"}), patch.object(check.smtplib, "SMTP") as smtp:
            check.send_report("tekst", "peter@example.test", "<p>visueel</p>")
            msg = smtp.return_value.__enter__.return_value.send_message.call_args.args[0]
            self.assertEqual(msg.get_content_type(), "multipart/alternative")
            self.assertEqual(msg.get_body(("plain",)).get_content().strip(), "tekst")
            self.assertEqual(msg.get_body(("html",)).get_content().strip(), "<p>visueel</p>")
