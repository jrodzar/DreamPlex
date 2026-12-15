# -*- coding: utf-8 -*-
"""A catalogue is in the language of its file name.

po/da.po was not Danish. It was a copy of the Spanish catalogue, with some
French left in it, under a header that said "Language: fr": a receiver set to
Danish showed the plugin in Spanish. It went unseen for as long as nobody
read the plugin in Danish: a catalogue full of translated entries looks like
a finished one.

Nothing here can read Danish either. What can be checked is the header: a
catalogue that names its language must name the one of its file. That is the
mark the copy carried all along.
"""
from __future__ import absolute_import

import io
import os
import re
import unittest

PO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "po")


def _declared_language(path):
	"""What the header of that catalogue says after "Language:", or None."""
	with io.open(path, encoding="utf-8") as handle:
		header = re.split(r"\n[ \t]*\n", handle.read())[0]
	match = re.search(r'^"Language:[ \t]*([^"\\]*)\\n"$', header, re.M)
	return match.group(1).strip() if match else None


def _catalogues():
	return sorted(name for name in os.listdir(PO) if name.endswith(".po"))


class TestACatalogueSaysWhatItIs(unittest.TestCase):

	def test_there_are_catalogues_to_look_at(self):
		# a guard that stops seeing anything passes exactly like one that works
		names = _catalogues()
		self.assertIn("da.po", names)
		self.assertIn("es.po", names)
		declared = [name for name in names if _declared_language(os.path.join(PO, name))]
		self.assertTrue(len(declared) >= 5, declared)

	def test_the_language_named_in_the_header_is_the_one_of_the_file(self):
		for name in _catalogues():
			declared = _declared_language(os.path.join(PO, name))
			if not declared:
				continue  # a header that names none claims nothing
			language = name[:-3]
			# "cs_CZ" in cs.po is the same language with its country
			self.assertEqual(declared.split("_")[0], language.split("_")[0],
				"%s says it is '%s'" % (name, declared))


if __name__ == "__main__":
	unittest.main()
