import unittest
from textkit.chunks import chunk

class T(unittest.TestCase):
    def test_values(self):
        self.assertEqual(chunk([1, 2, 3, 4, 5], 2), [[1, 2], [3, 4], [5]])
        self.assertEqual(chunk([], 3), [])
    def test_size(self):
        with self.assertRaises(ValueError):
            chunk([1], 0)

if __name__ == "__main__":
    unittest.main()
