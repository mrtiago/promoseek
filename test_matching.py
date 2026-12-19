import unittest

from matching import matches


class MatchingTest(unittest.TestCase):
    def test_ignores_spacing_case_and_punctuation(self):
        for text in (
            "Placa RTX5060TI 16GB",
            "Placa RTX 5060 Ti 16GB GDDR7",
            "GeForce RTX 5060 Ti , 16GB , GDDR7",
            "RTX 5060 TI 16 GB",
            "**RTX 5060**Ti 16GB",
            "RTX-5060-Ti-16G",
        ):
            with self.subTest(text):
                self.assertTrue(matches("5060ti 16", text))

    def test_rejects_other_products(self):
        for text in (
            "RTX 5060 Ti 8GB",
            "RTX 5060 8GB por R$ 1.600",
            "RTX 5070 Ti 16GB",
            "RTX 15060 Ti 16GB",
            "RTX 5060 Ti 160Hz",
        ):
            with self.subTest(text):
                self.assertFalse(matches("5060ti 16", text))

    def test_model_codes(self):
        self.assertTrue(matches("75c7k", "Smart TV TCL 75C7K"))
        self.assertTrue(matches("75c7k", "TV TCL 75 C7K"))
        self.assertFalse(matches("75c7k", "TV TCL 65C7K"))
        self.assertTrue(matches("vader 5", "Controle Flydigi Vader5 Pro"))
        self.assertFalse(matches("vader 5", "Controle Flydigi Vader 4 Pro"))

    def test_accents(self):
        self.assertTrue(matches("cafeteira eletrica", "Cafeteira Elétrica"))

    def test_keeps_old_substring_behaviour(self):
        self.assertTrue(matches("note", "Notebook gamer"))

    def test_does_not_join_unrelated_parts(self):
        self.assertFalse(matches("vader 5", "Cafeteira Darth Vader - 5 anos de garantia"))
        self.assertFalse(matches("vader 5", "Caneca Darth Vader\n5 unidades"))

    def test_excluded_words(self):
        comparison = "Radeon RX 9060 XT 16GB, desempenho de RTX 5060 Ti 16GB"
        self.assertTrue(matches("5060ti 16", comparison))
        self.assertFalse(matches("5060ti 16 -radeon", comparison))
        self.assertTrue(matches("5060ti 16 -radeon", "GeForce RTX 5060 Ti 16GB"))
        self.assertFalse(matches("5060 -ti", "RTX 5060 Ti"))
        self.assertTrue(matches("5060 -ti", "RTX 5060 em oferta, latitude"))
        self.assertFalse(matches("-radeon", "GeForce"))

    def test_empty_keyword_never_matches(self):
        self.assertFalse(matches("  ", "qualquer texto"))
        self.assertFalse(matches("🔥", "qualquer texto"))


if __name__ == "__main__":
    unittest.main()
