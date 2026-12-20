import tempfile
import unittest
from pathlib import Path
from devloop.demo_privacy import DemoPolicy, MASK

class PrivacyTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def policy(self, text=""):
        (self.root/".demoignore").write_text(text)
        return DemoPolicy.load(self.root)

    def test_default_and_custom_paths(self):
        p = self.policy("private/**\n")
        for path in [".env","nested/.env.local","key.pem","a/b/key.pem","secrets/a","a/secrets/a","private/a"]:
            self.assertTrue(p.excluded(path), path)
        self.assertFalse(p.excluded("src/main.py"))

    def test_invalid_rules(self):
        for text in ["!secret", "../secret", "/secret", "[unknown]", "[api]\n$.a[0]", "a/**b"]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                self.policy(text)

    def test_path_escape_and_symlink(self):
        p = self.policy()
        (self.root/"link").symlink_to(self.root/"outside")
        for path in ["../secret","/etc/passwd","link"]:
            with self.assertRaises(ValueError):
                p.excluded(path)

    def test_headers(self):
        p = self.policy("[api]\nAccept\n")
        result = p.headers({"aUtHoRiZaTiOn":"sentinel","X-Custom":"sentinel","Accept":"sentinel","Content-Type":"application/json"})
        self.assertEqual(result,{"aUtHoRiZaTiOn":MASK,"X-Custom":MASK,"Accept":MASK,"Content-Type":"application/json"})

    def test_nested_and_arrays(self):
        p = self.policy("[api]\n$.users[*].name\n$.profile.address\n")
        original = {"users":[{"name":"sentinel","password":"sentinel","id":1}],
                    "profile":{"address":"sentinel","nested":{"access_token":"sentinel"}}}
        result = p.body(original)
        self.assertNotIn("sentinel",str(result))
        self.assertEqual(result["users"][0]["id"],1)
        self.assertEqual(original["users"][0]["name"],"sentinel")

    def test_root_array(self):
        p = self.policy("[api]\n$.name\n")
        self.assertEqual(p.body([{"name":"sentinel"}]),[{"name":MASK}])

    def test_opaque_and_wrong_shape(self):
        p = self.policy("[api]\n$.users[*].name\n")
        for value in ["sentinel", {"users":"sentinel"}]:
            with self.assertRaises(ValueError):
                p.body(value)

    def test_terminal(self):
        p = self.policy("[terminal]\n*CUSTOM_VALUE=*\n")
        result = p.terminal("ok\nAPI_KEY=sentinel\npassword: sentinel\nCUSTOM_VALUE=sentinel\n")
        self.assertNotIn("sentinel",result)
        self.assertTrue(result.startswith("ok"))
        with self.assertRaises(ValueError):
            p.terminal("unsafe\routput")

    def test_command_fails_closed_on_secret_arguments(self):
        p = self.policy("[terminal]\n*CUSTOM_SECRET*\n")
        self.assertEqual(p.command("python3 check.py --verbose"), "python3 check.py --verbose")
        for command in (
            "fixture --token ARG_SENTINEL",
            "fixture --api-key=ARG_SENTINEL",
            "fixture --password ARG_SENTINEL",
            "fixture API_KEY=ARG_SENTINEL",
            "fixture CUSTOM_SECRET text",
        ):
            with self.subTest(command=command), self.assertRaises(ValueError):
                p.command(command)

    def test_policy_revision_and_browser(self):
        first = self.policy()
        second = self.policy("[browser]\n.user-email\n")
        self.assertNotEqual(first.revision,second.revision)
        self.assertIn(".user-email",second.browser_selectors)
        self.assertIn('[data-sensitive]',second.browser_selectors)

    def test_url(self):
        p = self.policy()
        self.assertNotIn("sentinel", p.url("http://localhost:8080/search?token=sentinel#sentinel"))
        for url in ["https://example.com/search", "http://user:pass@localhost/a"]:
            with self.assertRaises(ValueError):
                p.url(url)

    def test_builtin_policy_without_project_file(self):
        p = DemoPolicy.load(self.root)
        self.assertIn("[data-sensitive]", p.browser_selectors)
        self.assertIn('input[type="password"]', p.browser_selectors)
        self.assertEqual(p.headers({"Authorization": "sentinel"}), {"Authorization": MASK})
        self.assertEqual(p.body({"password": "sentinel"}), {"password": MASK})

    def test_browser_attribute_selector_and_section_transition(self):
        p = self.policy('[browser]\n[data-private]\n[api]\n$.name\n[terminal]\n*PRIVATE=*\n')
        self.assertIn("[data-private]", p.browser_selectors)
        self.assertEqual(p.body({"name": "sentinel"}), {"name": MASK})
        self.assertEqual(p.terminal("PRIVATE=sentinel"), MASK)

    def test_recursive_glob_zero_or_more_directories(self):
        p = self.policy("private/**\n")
        for path in ("key.pem", "a/key.pem", "a/b/key.pem",
                     "private", "private/nested/data", "secrets", "a/secrets/nested"):
            with self.subTest(path=path):
                self.assertTrue(p.excluded(path))
        for path in ("key.pem.example", "src/key.py", "a/private/data"):
            with self.subTest(path=path):
                self.assertFalse(p.excluded(path))
