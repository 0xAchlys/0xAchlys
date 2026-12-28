import datetime
import unittest
import xml.etree.ElementTree as ET
from unittest.mock import patch

from github_client import _fetch_contribution_history
from render_hero import (
    _REF_NEW_MOON,
    _SYNODIC_MONTH,
    _element_stage,
    _growth_fraction,
    _lunar_cycle_fraction,
    render_hero_svg,
)


class ContributionHistoryTests(unittest.TestCase):
    def test_fetches_complete_history_across_calendar_years(self):
        def calendar_response(_query, _headers, variables):
            start = datetime.date.fromisoformat(variables["from"][:10])
            end = datetime.date.fromisoformat(variables["to"][:10])
            days = []
            current = start
            while current <= end:
                days.append({
                    "date": current.isoformat(),
                    "contributionCount": current.day % 5,
                })
                current += datetime.timedelta(days=1)
            return {
                "user": {
                    "contributionsCollection": {
                        "contributionCalendar": {
                            "weeks": [{"contributionDays": days}],
                        },
                    },
                },
            }

        with patch(
            "github_client._graphql_request", side_effect=calendar_response
        ) as request:
            total, latest_day = _fetch_contribution_history(
                {}, "octocat", datetime.date(2023, 12, 30), datetime.date(2024, 1, 2)
            )

        self.assertEqual((total, latest_day), (4, 2))
        self.assertEqual(request.call_count, 2)

    def test_rejects_incomplete_calendar(self):
        response = {
            "user": {
                "contributionsCollection": {
                    "contributionCalendar": {
                        "weeks": [{"contributionDays": []}],
                    },
                },
            },
        }
        with patch("github_client._graphql_request", return_value=response):
            with self.assertRaisesRegex(RuntimeError, "calendar is incomplete"):
                _fetch_contribution_history(
                    {}, "octocat", datetime.date(2024, 1, 1), datetime.date(2024, 1, 1)
                )


class BonsaiGrowthTests(unittest.TestCase):
    def test_growth_is_monotonic_and_saturates(self):
        fractions = [
            _growth_fraction(count)
            for count in (0, 100, 1_000, 10_000, 100_000, 200_000)
        ]

        self.assertEqual(fractions[0], 0)
        self.assertEqual(fractions[-1], 1)
        self.assertEqual(fractions[-2], fractions[-1])
        self.assertEqual(fractions, sorted(fractions))

    def test_hero_displays_daily_and_lifetime_contributions(self):
        svg = render_hero_svg(
            {
                "rank": "B",
                "repos": 3,
                "this_week": 5,
                "current_streak": 0,
                "best_day": 4,
                "lifetime_contributions": 1_234,
                "latest_day_contributions": 7,
            },
            367,
            "octocat",
        )

        self.assertIn("+7 yesterday · 1,234 contributions", svg)
        self.assertIn('viewBox="0 0 900 236"', svg)
        self.assertIn('id="moonlitHalo"', svg)
        self.assertIn('class="pot-shadow"', svg)
        ET.fromstring(svg)

    def test_moon_and_lantern_progress_in_ten_stages(self):
        stages = [_element_stage(i / 10) for i in range(11)]
        self.assertEqual(stages[0], 1)
        self.assertEqual(stages[-1], 10)
        self.assertEqual(stages, sorted(stages))
        self.assertEqual(set(stages), set(range(1, 11)))

        renders = []
        for contribs in (0, 1122, 100_000):
            svg = render_hero_svg(
                {
                    "rank": "B-",
                    "repos": 26,
                    "this_week": 12,
                    "current_streak": 0,
                    "best_day": 10,
                    "lifetime_contributions": contribs,
                    "latest_day_contributions": 1,
                },
                180,
                "0xAchlys",
            )
            ET.fromstring(svg)
            renders.append(svg)
        self.assertEqual(len(set(renders)), 3)
        self.assertNotIn('fill="url(#lanternAura)"', renders[0])
        self.assertIn('fill="url(#lanternAura)"', renders[1])
        self.assertIn('fill="url(#lanternAura)"', renders[2])
        for svg in renders:
            self.assertIn('id="realistic-moon"', svg)

    def test_real_lunar_cycle_phases(self):
        for offset_days, expected in (
            (0.0, 0.0),
            (_SYNODIC_MONTH * 0.25, 0.25),
            (_SYNODIC_MONTH * 0.5, 0.5),
            (_SYNODIC_MONTH * 0.75, 0.75),
        ):
            ts = _REF_NEW_MOON + datetime.timedelta(days=offset_days)
            self.assertAlmostEqual(_lunar_cycle_fraction(ts), expected, places=5)

        stats = {
            "rank": "B-",
            "repos": 26,
            "this_week": 12,
            "current_streak": 0,
            "best_day": 10,
            "lifetime_contributions": 1200,
            "latest_day_contributions": 5,
        }
        phase_svgs = [
            render_hero_svg(stats, 180, "0xAchlys", now=_REF_NEW_MOON + datetime.timedelta(days=_SYNODIC_MONTH * f))
            for f in (0.0, 0.25, 0.5, 0.75)
        ]
        for svg in phase_svgs:
            ET.fromstring(svg)
        self.assertEqual(len(set(phase_svgs)), 4)


if __name__ == "__main__":
    unittest.main()
