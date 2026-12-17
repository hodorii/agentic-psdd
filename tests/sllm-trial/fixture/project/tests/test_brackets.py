import unittest
from textkit.brackets import is_balanced

class T(unittest.TestCase):
    def test_values(self):
        self.assertEqual(is_balanced('([]{})'), True)
        self.assertEqual(is_balanced('(]'), False)
        self.assertEqual(is_balanced('(('), False)

if __name__ == "__main__":
    unittest.main()
