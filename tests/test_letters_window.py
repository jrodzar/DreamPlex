# -*- coding: utf-8 -*-
"""The letters of the number keys do not cover the settings.

On a row with text the image shows which letters each number key types. It is a
window of its own, and the screen says where it goes with a "HelpWindow". For a
screen without one OpenATV 7.6 and 8.0 make one nobody has placed, and the
letters open in the top left corner, over the title and the name of the first
row. 6.4 leaves them where its own skin wants them: there, over the clock and
the text being typed.

Seen and fixed on a receiver by the DreamFin fork, which shares these screens,
with its own plugin (2026-12-30, 7.6.0 and 6.4; 8.0 is from reading the image's
code). Its fix and its tests are ported here; not seen on a receiver with this
one.

The room for them is the strip of the help text, at its right end.
"""
from __future__ import absolute_import

import ast
import glob
import io
import os
import re
import unittest
import xml.etree.ElementTree as ElementTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
SCREENS = {"DPS_Settings": "DP_Settings.py", "DPS_ServerConfig": "DP_Server.py"}

# the size is up to the skin of the image. On the receiver where it was seen,
# 485x101 of 1280x720; the skin every image carries says 394x124. For 1920x1080
# the first one, in proportion
WINDOW = {1280: (485, 124), 1920: (728, 152)}

# a line of help text up to the window, and how many of them fit its height:
# measured with the font of the plugin in the skin with the largest one
# (BlueMod_FHD, 32), where 71 characters took 1058 pixels of 1112
LINE = 72
LINES = 2


def _pair(text):
	return tuple(int(number) for number in text.split(","))


def _source(name):
	with io.open(os.path.join(SRC, name), encoding="utf-8") as handle:
		return handle.read()


def _catalogue():
	"""{English: Spanish} of po/es.po."""
	with io.open(os.path.join(ROOT, "po", "es.po"), encoding="utf-8") as handle:
		content = handle.read()
	string = r'((?:"(?:[^"\\]|\\.)*"\s*)+)'
	joined = lambda quoted: "".join(re.findall(r'"((?:[^"\\]|\\.)*)"', quoted)).replace("\\n", "\n")
	return dict((joined(english), joined(spanish)) for english, spanish in re.findall("msgid " + string + "msgstr " + string, content) if joined(english))


def _texts_beside_the_window():
	"""[(setting, help text)] of every row with letters to type."""
	typed = set(re.findall(r"\.(\w+) = ConfigText\(", _source("__init__.py")))
	found = []
	for name in SCREENS.values():
		for node in ast.walk(ast.parse(_source(name).encode("utf-8"))):
			if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "getConfigListEntry" and len(node.args) == 3:
				setting, text = node.args[1:]
				if isinstance(setting, ast.Attribute) and setting.attr in typed:
					found.append((setting.attr, ast.literal_eval(text.args[0] if isinstance(text, ast.Call) else text)))
	return found


class TestTheSkins(unittest.TestCase):

	def screens(self):
		paths = sorted(glob.glob(os.path.join(SRC, "skins", "*", "skin*.xml")))
		self.assertEqual(len(paths), 4)
		for path in paths:
			screens = dict((screen.get("name"), screen) for screen in ElementTree.parse(path).getroot().iter("screen"))

			def widgetsOf(screen):
				"""With those of the panels it is made of: the buttons may be there."""
				found = list(screen.iter("widget"))
				for panel in screen.iter("panel"):
					if panel.get("name") in screens:
						found += widgetsOf(screens[panel.get("name")])
				return found

			for name, screen in screens.items():
				if name in SCREENS:
					widgets = dict((widget.get("name") or widget.get("source"), widget) for widget in widgetsOf(screen))
					yield "%s of %s" % (screen.get("name"), os.path.relpath(path, SRC)), screen, widgets

	def test_the_letters_go_under_the_list_and_inside_the_screen(self):
		seen = 0
		for where, screen, widgets in self.screens():
			seen += 1
			self.assertIn("HelpWindow", widgets, where)
			x, y = _pair(widgets["HelpWindow"].get("position"))
			width, height = _pair(screen.get("size"))
			_, top = _pair(widgets["config"].get("position"))
			_, tall = _pair(widgets["config"].get("size"))
			self.assertGreaterEqual(y, top + tall, "over the list: " + where)
			self.assertLessEqual(x + WINDOW[width][0], width, where)
			buttons = [name for name in widgets if name.startswith("btn_")]
			self.assertIn("btn_green", buttons, where)
			for name in buttons:
				self.assertLessEqual(y + WINDOW[width][1], _pair(widgets[name].get("position"))[1], "over %s: %s" % (name, where))
		self.assertEqual(seen, 8)

	def test_the_help_of_those_rows_ends_before_them(self):
		spanish = _catalogue()
		texts = _texts_beside_the_window()
		settings = [setting for setting, _ in texts]
		self.assertIn("accessToken", settings)
		self.assertIn("myplexToken", settings)
		self.assertIn("boxName", settings)
		for setting, text in texts:
			for shown in (text, spanish.get(text, text)):
				self.assertLessEqual(len(shown.split("\n")), LINES, "%s: %r" % (setting, shown))
				for line in shown.split("\n"):
					self.assertLessEqual(len(line), LINE, "%s: %r" % (setting, line))


class TestTheScreens(unittest.TestCase):

	def test_both_say_so_before_the_image_does_it_for_them(self):
		for name, path in SCREENS.items():
			classes = [node for node in ast.parse(_source(path).encode("utf-8")).body if isinstance(node, ast.ClassDef) and node.name == name]
			init = [node for node in classes[0].body if isinstance(node, ast.FunctionDef) and node.name == "__init__"][0]
			lines = {}
			for node in ast.walk(init):
				if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Subscript) and "'HelpWindow'" in ast.dump(node.targets[0]):
					lines["ours"] = node.lineno
					self.assertEqual(getattr(node.value.func, "id", None), "Pixmap")
				if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "__init__" and getattr(node.func.value, "id", "") == "ConfigListScreen":
					lines["the image's"] = node.lineno
			self.assertEqual(sorted(lines), ["ours", "the image's"], name)
			self.assertLess(lines["ours"], lines["the image's"], name)


if __name__ == "__main__":
	unittest.main()
