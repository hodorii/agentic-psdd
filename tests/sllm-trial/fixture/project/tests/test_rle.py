import unittest
from textkit.rle import rle_encode

class T(unittest.TestCase):
    def test_values(self):
        self.assertEqual(rle_encode('aaab'), '3a1b')
        self.assertEqual(rle_encode(''), '')
        self.assertEqual(rle_encode('abc'), '1a1b1c')

if __name__ == "__main__":
    unittest.main()
