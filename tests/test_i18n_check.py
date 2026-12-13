"""Run the checker on the eval fixtures and compare with the seeded problems."""
import json, os, subprocess, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.join(HERE, "..", "skills", "i18n-completeness")
SCRIPT = os.path.join(SKILL, "scripts", "i18n_check.py")


def check(case, *extra):
    root = os.path.join(SKILL, "evals", case, "files")
    p = subprocess.run([sys.executable, SCRIPT, root, "--json", *extra], capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout)


def found(rep, cat):
    return sorted((i["locale"], i["key"]) for i in rep["issues"] if i["category"] == cat)


class NextIntlFixture(unittest.TestCase):
    def test_seeded_problems(self):
        code, rep = check("nextintl-gaps-before-deploy")
        self.assertEqual(code, 1)
        self.assertEqual(found(rep, "missing"), [("de", "cart.checkout"), ("de", "cart.empty"),
                                                 ("ja", "footer.privacy"), ("ja", "hero.cta")])
        self.assertEqual(found(rep, "used_missing"), [("*", "hero.badge")])
        self.assertEqual(found(rep, "placeholder"), [("tr", "cart.greeting")])
        self.assertEqual(found(rep, "plural_other"), [("ar", "cart.items")])
        self.assertEqual(found(rep, "untranslated"), [("de", "hero.subtitle"), ("tr", "hero.cta")])
        self.assertEqual(found(rep, "extra") + found(rep, "html") + found(rep, "empty"), [])


class I18nextFixture(unittest.TestCase):
    def test_no_false_alarms(self):
        code, rep = check("i18next-namespaces-no-false-alarms")
        self.assertEqual(code, 1)
        self.assertEqual(found(rep, "missing"), [("es", "dashboard:export.button")])
        self.assertEqual(found(rep, "placeholder"), [("fr", "dashboard:export.done")])
        self.assertEqual(found(rep, "untranslated") + found(rep, "extra") + found(rep, "unused"), [])
        self.assertEqual(len(found(rep, "dynamic")), 2)


class CiFixture(unittest.TestCase):
    def test_fails(self):
        code, rep = check("ci-check-github-actions")
        self.assertEqual(code, 1)
        self.assertIn(("*", "booking.reminder"), found(rep, "used_missing"))


if __name__ == "__main__":
    unittest.main()
