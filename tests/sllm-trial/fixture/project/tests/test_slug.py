import unittest
from textkit.slug import slugify

class T(unittest.TestCase):
    def test_values(self):
        self.assertEqual(slugify('Hello, World!'), 'hello-world')
        self.assertEqual(slugify('  A  b  '), 'a-b')
        self.assertEqual(slugify('---'), '')

if __name__ == "__main__":
    unittest.main()
