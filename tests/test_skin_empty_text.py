# -*- coding: utf-8 -*-
"""No skin gives a widget an empty text.

Seen on a real box (SF8008, OpenATV 6.4, 2026-12-23): while the player waited
for the server, a block that starts with "Project-Id-Version: OpenATV" stood
under "Loading...". The skins had text="" on the description, OpenATV 6.3 and
6.4 translate that attribute even when it is empty, and what gettext answers
to an empty string is the header of the catalogue. title goes the same way.

From 7.0 on an empty value is not translated, but it is still written over
whatever the widget had. A widget with no text yet starts empty by itself, so
the attribute has no use on any image.
"""
from __future__ import absolute_import

import glob
import os
import unittest
import xml.etree.ElementTree as etree

SKINS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "skins")

# the attributes OpenATV 6.4 hands to gettext as they are (skin.py)
TRANSLATED = ("text", "title")


def emptyTexts(root):
	"""["<screen>: <widget> <attribute>"] for every translated attribute left empty."""
	found = []
	for screen in root.iter("screen"):
		for element in screen.iter():
			for attribute in TRANSLATED:
				if element.get(attribute) == "":
					widget = element.get("name") or element.get("source") or element.tag
					found.append("%s: %s %s" % (screen.get("name"), widget, attribute))
	return found


class SkinEmptyTextTest(unittest.TestCase):

	def test_no_widget_has_an_empty_text(self):
		paths = sorted(glob.glob(os.path.join(SKINS, "*", "skin.xml")))
		names = [os.path.basename(os.path.dirname(path)) for path in paths]
		self.assertEqual(names, ["BlueMod", "BlueMod_FHD", "default", "default_FHD"])

		found = []
		for name, path in zip(names, paths):
			root = etree.parse(path).getroot()
			# the player is where it was seen: without it nothing was looked at
			self.assertIn("DPS_VideoPlayer", [screen.get("name") for screen in root.iter("screen")])
			found.extend("%s/%s" % (name, item) for item in emptyTexts(root))

		self.assertEqual(found, [])

	def test_an_empty_text_is_found(self):
		root = etree.fromstring(
			'<skin><screen name="S" title=""><widget name="a" text=""/>'
			'<widget source="Title" text="Title"/><widget name="b"/><panel><widget name="c" text=""/></panel></screen></skin>')
		self.assertEqual(emptyTexts(root), ["S: S title", "S: a text", "S: c text"])


if __name__ == "__main__":
	unittest.main()
