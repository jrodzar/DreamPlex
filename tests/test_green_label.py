# -*- coding: utf-8 -*-
"""The label of GREEN in a library says what GREEN does.

GREEN is a different function on each of the levels of the keys 1, 2 and 3,
and "fastScroll" is the one of level 2. refresh() paints that one again on
every move of the cursor, and did it on whatever level was on: with 1 the
button that turns the resume question on and off said "fastScroll 'Off'", and
with 3 so did the one that opens the general settings.

Seen and fixed on a receiver by the DreamFin fork, which shares this view, with
its own plugin (OpenATV 7.6.0 and 6.4, 2026-12-30); its tests are ported here.
Not seen on a receiver with this one.

The real methods of DP_View and of DPH_ScreenHelper, on a stand-in screen.
"""
from __future__ import absolute_import

import unittest

try:
	from tests.test_letter_filter import loadClass
except ImportError:  # direct invocation from the tests directory
	from test_letter_filter import loadClass


class _Label(object):

	def __init__(self):
		self.text, self.visible = "", 1

	def setText(self, text):
		self.text = text

	def getVisible(self):
		return self.visible

	def show(self):
		self.visible = 1

	def hide(self):
		self.visible = 0

	def setForegroundColorNum(self, number):
		pass


class _Screen(object):

	def __init__(self, fastScroll):
		self.widgets = {}
		self.levels = 4
		self.filterMode = self.keyOneDisabled = self.seen = False
		self.fastScroll = fastScroll
		self.setLevelActive("1")

	def __getitem__(self, name):
		return self.widgets.setdefault(name, _Label())

	def initPlayMode(self):
		self["btn_redText"].setText("play mode")

	def initResumeMode(self):
		self["btn_greenText"].setText("resume mode")


def _screen_class(filename, className, base, stubbed=()):
	methods = loadClass(filename, className)[1]
	return type(className, (base,), dict((name, method) for name, method in methods.items() if name not in stubbed))


Helper = _screen_class("DPH_ScreenHelper.py", "DPH_MultiColorFunctions", _Screen)
View = _screen_class("DP_View.py", "DP_View", Helper, ("initPlayMode", "initResumeMode"))


def _view(fastScroll=False):
	view = View(fastScroll)
	view.colorFunctionContainer = dict((color, {}) for color in ("red", "green", "yellow", "blue"))
	names = {"1": "", "2": "", "3": "General Settings", "4": None}
	for color in ("red", "green", "yellow", "blue"):
		for level, name in names.items():
			view.setColorFunction(color, level, None if name is None else (name, None))
	return view


class TestTheLabelOfGreen(unittest.TestCase):

	def label(self, view):
		return view["btn_greenText"].text

	def test_a_move_leaves_the_one_of_level_1(self):
		view = _view()
		view.onKey1()
		self.assertEqual(self.label(view), "resume mode")
		view.initFastScroll()  # what refresh() does of it on a move
		self.assertEqual(self.label(view), "resume mode")

	def test_a_move_leaves_the_one_of_level_3(self):
		view = _view()
		view.onKey3()
		view.initFastScroll()
		self.assertEqual(self.label(view), "General Settings")

	def test_level_2_says_whether_it_is_on(self):
		for fastScroll, text in ((False, "fastScroll 'Off'"), (True, "fastScroll 'On'")):
			view = _view(fastScroll)
			view.onKey2()
			self.assertEqual(self.label(view), text)
			view.initFastScroll()
			self.assertEqual(self.label(view), text)

	def test_back_to_level_1_from_level_2(self):
		view = _view()
		view.onKey2()
		view.onKey1()
		view.initFastScroll()
		self.assertEqual(self.label(view), "resume mode")

	def test_the_info_row_goes_with_it_off_on_any_level(self):
		for key in ("onKey1", "onKey2", "onKey3"):
			view = _view()
			getattr(view, key)()
			view["info"].show()
			view["infoLabel"].show()
			view.initFastScroll()
			self.assertEqual((view["info"].visible, view["infoLabel"].visible), (0, 0), key)

	def test_and_stays_with_it_on(self):
		view = _view(True)
		view.onKey2()
		self.assertEqual((view["info"].visible, view["infoLabel"].visible), (1, 1))


if __name__ == "__main__":
	unittest.main()
