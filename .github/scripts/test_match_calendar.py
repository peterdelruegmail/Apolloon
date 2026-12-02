import datetime as dt
import importlib.util
import io
import sys
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("calendar_check", Path(__file__).with_name("check_match_calendar.py"))
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


class CalendarTests(unittest.TestCase):
    def event(self, start="DTSTART;TZID=Europe/Brussels:20270417T000000", extra=""):
        return "BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:a\n" + start + "\nSUMMARY:Schoten - D1\n" + extra + "\nEND:VEVENT\nEND:VCALENDAR"

    def game(self, **changes):
        result = dict(id="123", title="Schoten - Apolloon", date="2027-04-17", time="12:45",
                      team="D1", opponent="schoten", home=False, location="Sporthal Vordensteyn")
        result.update(changes)
        return result

    def test_timezone_conversion_twizzit_utc(self):
        event = check.parse_ical(self.event("DTSTART:20270417T104500Z"))[0]
        self.assertEqual(event["time"], "12:45")

    def test_unfolding_and_escaped_location(self):
        event = check.parse_ical(self.event(extra="LOCATION:Sporthal Vor\n densteyn\\, Schoten"))[0]
        self.assertEqual(event["location"], "Sporthal Vordensteyn, Schoten")

    def test_cancelled_twizzit_is_not_active(self):
        active = self.event().replace("END:VCALENDAR", "")
        cancelled = self.event(extra="STATUS:CANCELLED").replace("BEGIN:VCALENDAR\n", "").replace("UID:a", "UID:b")
        self.assertEqual(len(check.parse_ical(active + cancelled)), 1)

    def test_invalid_calendar_fails(self):
        with self.assertRaises(ValueError):
            check.parse_ical("An error occurred.")

    def test_title_without_opponent_remains_unmapped(self):
        body = self.event().replace("SUMMARY:Schoten - D1", "SUMMARY:H1")
        event = check.parse_ical(body)[0]
        self.assertEqual(event["title"], "H1")
        self.assertIsNone(event["team"])

    def test_changed_time_is_reported(self):
        other = check.parse_ical(self.event())[0]
        rows, extras, count = check.compare([self.game()], [other])
        self.assertEqual(rows[0][0], "Uur verschilt")
        self.assertFalse(extras)
        self.assertEqual(count, 1)

    def test_same_time_is_not_a_difference(self):
        other = check.parse_ical(self.event("DTSTART;TZID=Europe/Brussels:20270417T124500",
                                            extra="LOCATION:Sporthal Vordensteyn - straat"))[0]
        self.assertFalse(check.compare([self.game()], [other])[0])

    def test_rescheduled_match_is_linked(self):
        other = check.parse_ical(self.event("DTSTART;TZID=Europe/Brussels:20270418T124500"))[0]
        self.assertIn("Mogelijke datumwijziging", check.compare([self.game()], [other])[0][0][0])

    def test_ambiguous_opponent_is_not_guessed(self):
        other = check.parse_ical(self.event())[0]
        rows, extras, count = check.compare([self.game()], [other, dict(other, id="b")])
        self.assertEqual(rows[0][0], "Mogelijke koppeling onduidelijk")
        self.assertEqual(count, 0)

    def test_short_name_keeps_reserve_team_uncertain(self):
        other = check.parse_ical(self.event())[0]
        rows, extras, count = check.compare([self.game(opponent="schoten 2")], [other])
        self.assertIn("Ploegnummer controleren", rows[0][0])
        self.assertFalse(extras)

    def test_sponsor_aliases(self):
        self.assertEqual(check.opponent("Handbal Hestia Bilzen"), check.opponent("H. Bilzen D1 M VHV (Senior M)"))
        self.assertEqual(check.opponent("Elita Lebbeke"), check.opponent("Lebbeke D1 M (Senior M)"))
        self.assertEqual(check.opponent("DHC Waasmunster M14 Regionale Beker (U14 F)"), "waasmunster")

    def test_missing_game_is_reported(self):
        self.assertEqual(check.compare([self.game()], [])[0][0][0], "Niet gevonden in Twizzit")

    def test_api_wall_clock_matches_public_clubee(self):
        payload = '{"id":123,"start_date":"2027-04-17T12:45:00+00:00"}'
        with patch.object(check, "fetch", return_value=payload):
            self.assertEqual(check.hydrate(self.game())["time"], "12:45")

    def test_alias_and_team_mapping(self):
        self.assertEqual(check.opponent("HC Don Bosco Gent 2"), check.opponent("DB Gent U12 VHV R 2 (U12 M)"))
        self.assertEqual(check.team_code("Apolloon G14 VHV R (U14 F)"), "M14")
        self.assertEqual(check.team_code("Apolloon D1 M VHV (Senior M)"), "H2")

    def test_failed_sources_never_report_success(self):
        report = check.render([], [], ["Clubee niet bereikbaar"], dt.date(2026, 11, 25))
        self.assertIn("ONVOLLEDIGE CONTROLE", report)
        self.assertNotIn("Geen verschillen gevonden", report)

    def test_version_in_successful_and_incomplete_reports(self):
        for errors in ([], ["Clubee niet bereikbaar"]):
            with self.subTest(errors=errors), patch.object(check, "VERSION", "9.8.7"):
                report = check.render([], [], errors, dt.date(2026, 12, 2))
                self.assertIn("Versie wedstrijdcontrole: 9.8.7", report)

    def test_github_revision_identifies_report_source(self):
        revision = "abc12345" * 5
        for value in (revision, "", "invalid"):
            with self.subTest(value=value), patch.dict(check.os.environ, {"GITHUB_SHA": value}):
                report = check.render([], [], [], dt.date(2026, 12, 2))
                self.assertEqual("Broncodecommit:" in report, value == revision)
                if value == revision:
                    self.assertIn(revision, report)
        with patch.dict(check.os.environ, {}, clear=True):
            self.assertNotIn("Broncodecommit:", check.render([], [], [], dt.date(2026, 12, 2)))

    def test_version_option_exits_without_network_or_email(self):
        with patch.object(check, "fetch") as fetch, patch.object(check, "send_report") as mail, \
                patch.object(sys, "argv", ["calendar", "--version"]), \
                patch("sys.stdout", new_callable=io.StringIO) as output:
            with self.assertRaises(SystemExit) as result:
                check.main()
            self.assertEqual(result.exception.code, 0)
            self.assertEqual(output.getvalue().strip(), "Wedstrijdcontrole " + check.VERSION)
        fetch.assert_not_called()
        mail.assert_not_called()

    def test_gmail_delivery_uses_tls_and_requested_recipient(self):
        with patch.dict(check.os.environ, {"SMTP_PASSWORD": "app password"}, clear=True):
            with patch.object(check.smtplib, "SMTP") as smtp:
                check.send_report("rapport", "peter.delrue@gmail.com")
                smtp.assert_called_once_with("smtp.gmail.com", 587, timeout=30)
                session = smtp.return_value.__enter__.return_value
                session.starttls.assert_called_once()
                session.login.assert_called_once_with("peter.delrue@gmail.com", "apppassword")
                message = session.send_message.call_args.args[0]
                self.assertEqual(message["To"], "peter.delrue@gmail.com")
                self.assertEqual(message["Subject"], "Apolloon - wekelijkse controle Clubee / Twizzit - v" + check.VERSION)
                self.assertIn("rapport", message.get_content())

    def test_mail_to_environment_and_command_line_override(self):
        with patch.dict(check.os.environ, {"MAIL_TO": "bestuur@example.com"}, clear=True):
            self.assertEqual(check.arguments([]).recipient, "bestuur@example.com")
            self.assertEqual(check.arguments(["--recipient", "test@example.com"]).recipient,
                             "test@example.com")

    def test_empty_mail_to_keeps_default(self):
        with patch.dict(check.os.environ, {"MAIL_TO": ""}, clear=True):
            self.assertEqual(check.arguments([]).recipient, "peter.delrue@gmail.com")

    def test_separate_sender_and_recipient(self):
        config = {"MAIL_FROM": "afzender@gmail.com", "MAIL_TO": "bestuur@example.com",
                  "SMTP_PASSWORD": "app password"}
        with patch.dict(check.os.environ, config, clear=True):
            with patch.object(check.smtplib, "SMTP") as smtp:
                check.send_report("rapport", check.arguments([]).recipient)
                session = smtp.return_value.__enter__.return_value
                session.login.assert_called_once_with("afzender@gmail.com", "apppassword")
                message = session.send_message.call_args.args[0]
                self.assertEqual(message["From"], "afzender@gmail.com")
                self.assertEqual(message["To"], "bestuur@example.com")

    def test_recipient_does_not_change_default_gmail_login(self):
        with patch.dict(check.os.environ, {"SMTP_PASSWORD": "app password"}, clear=True):
            with patch.object(check.smtplib, "SMTP") as smtp:
                check.send_report("rapport", "bestuur@example.com")
                session = smtp.return_value.__enter__.return_value
                session.login.assert_called_once_with("peter.delrue@gmail.com", "apppassword")
                message = session.send_message.call_args.args[0]
                self.assertEqual(message["From"], "peter.delrue@gmail.com")
                self.assertEqual(message["To"], "bestuur@example.com")

    def test_smtp_missing_secrets_fails_before_sending(self):
        with patch.dict(check.os.environ, {}, clear=True):
            with self.assertRaisesRegex(ValueError, "SMTP_PASSWORD"):
                check.send_report("test", "recipient@example.com")


if __name__ == "__main__":
    unittest.main()
