# -*- coding: utf-8 -*-
"""Leaving the general settings without saving leaves every setting as it was.

Some settings have no row while another one has a certain value: with backdrop
videos there are no themes, no fastScroll and no live TV in the views, and
without "Stop Live TV on startup" there are no themes either. The screen turned
them off as soon as their row went away, and the image gives back only the
settings that have a row at that moment (ConfigListScreen, read in 6.4, 7.6 and
8.0). "Show Backdrops as Videos" turned on, then EXIT, left the themes and
fastScroll off, for good once the settings were stored again.

They are turned off when the settings are saved now. A folder that is picked is
stored at once, as always, but it no longer takes the other changes with it.

Found and fixed by the DreamFin fork, which shares this screen; its fix and its
tests are ported here. It saw the EXIT on a receiver with its own plugin (7.6.0
and 6.4, 2026-12-30); neither was seen on one with this plugin.

The real DPS_Settings is compiled out of its source, its own __init__ included,
and runs on stand-ins for enigma2.
"""
from __future__ import absolute_import

import ast
import os
import unittest

try:
	from tests import helpers
except ImportError:  # direct invocation from the tests directory
	import helpers

helpers.setup_environment()

SETTINGS = os.path.join(helpers.REPO_ROOT, "src", "DP_Settings.py")


class _Setting(object):
	"""A setting as enigma2 keeps it: the value, and the one that is stored."""

	def __init__(self, value):
		self.value = self.stored = value

	def isChanged(self):
		return self.value != self.stored

	def save(self):
		self.stored = self.value

	def cancel(self):
		self.value = self.stored


class _Settings(object):
	"""config.plugins.dreamplex: every name is a setting, off until told."""

	def __getattr__(self, name):
		if name.startswith("__"):
			raise AttributeError(name)
		setattr(self, name, _Setting(False))
		return getattr(self, name)

	def save(self):
		for setting in vars(self).values():
			setting.save()


class _Bag(object):
	def __init__(self, **kwargs):
		self.__dict__.update(kwargs)


class _Widget(object):
	"""Any label, button or list of the screen."""

	def __init__(self, *args):
		self.text, self.list, self.index = "", [], 0
		self.onSelectionChanged = []
		self.l = self

	def setText(self, text):
		self.text = text

	def setList(self, rows):
		pass

	def show(self):
		pass

	hide = show

	def getCurrent(self):
		return self.list[self.index]


class _Screen(dict):
	def __init__(self, session):
		dict.__init__(self)
		self.session, self.closed = session, 0
		self.onLayoutFinish, self.onClose = [], []

	def close(self, *args):
		self.closed += 1
		for told in self.onClose:
			told()


class _ConfigListScreen(object):
	"""EXIT as the three images do it: they look at the rows on the screen, ask
	when one of them has changed, and give those back on a yes."""

	answer = True

	def __init__(self, rows, session=None, on_change=None):
		self["config"] = _Widget()
		self.told, self.asked = on_change, 0

	def turn(self):
		setting = self["config"].getCurrent()[1]
		setting.value = not setting.value
		self.told()

	def keyLeft(self):
		self.turn()

	keyRight = keyLeft

	def keyCancel(self):
		if any(row[1].isChanged() for row in self["config"].list):
			self.asked += 1
			self.cancelConfirm(self.answer)
		else:
			self.close()

	def cancelConfirm(self, result):
		if result:
			for row in self["config"].list:
				row[1].cancel()
			self.close()


class _HelpableScreen(object):
	def __init__(self):
		pass


class _PlexScreen(object):
	def __init__(self):
		pass


class _ActionMap(object):
	def __init__(self, contexts, actions, priority=0):
		self.actions = actions


def _screen_class(settings):
	with open(SETTINGS, "rb") as handle:
		tree = ast.parse(handle.read())
	module = ast.parse("")
	module.body = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "DPS_Settings"]
	assert len(module.body) == 1
	scope = {
		"Screen": _Screen, "ConfigListScreen": _ConfigListScreen, "HelpableScreen": _HelpableScreen, "DPH_PlexScreen": _PlexScreen,
		"config": _Bag(plugins=_Bag(dreamplex=settings)), "configfile": _Setting(None), "getConfigListEntry": lambda *row: row,
		"getGuiElements": dict, "Label": _Widget, "Pixmap": _Widget, "StaticText": _Widget, "ActionMap": _ActionMap,
		"DPS_PathSelector": None, "printl": lambda *args, **kwargs: None, "_": lambda text: text}
	exec(compile(module, SETTINGS, "exec"), scope)
	return scope["DPS_Settings"]


class _Case(unittest.TestCase):

	def open(self, **stored):
		self.settings = _Settings()
		for name, value in stored.items():
			setattr(self.settings, name, _Setting(value))
		self.screen = _screen_class(self.settings)(None)
		return self.screen

	def rows(self):
		return [row[1] for row in self.screen["config"].list]

	def turn(self, name):
		"""The cursor on the row of a setting, and then ►."""
		self.screen["config"].index = [id(setting) for setting in self.rows()].index(id(getattr(self.settings, name)))
		self.screen.keyRight()

	def has_row(self, name):
		return any(getattr(self.settings, name) is setting for setting in self.rows())

	def values(self, *names):
		return dict((name, getattr(self.settings, name).value) for name in names)


class TestExitChangesNothing(_Case):

	def test_backdrop_videos_turned_on(self):
		self.open(stopLiveTvOnStartup=True, playTheme=True, fastScroll=True)
		self.turn("useBackdropVideos")
		self.assertFalse(self.has_row("playTheme") or self.has_row("fastScroll"))

		self.screen.keyCancel()

		self.assertEqual((self.screen.asked, self.screen.closed), (1, 1))
		self.assertEqual(self.values("useBackdropVideos", "playTheme", "fastScroll"), dict(useBackdropVideos=False, playTheme=True, fastScroll=True))

	def test_live_tv_in_the_views(self):
		self.open(liveTvInViews=True)
		self.turn("useBackdropVideos")
		self.screen.keyCancel()
		self.assertEqual(self.values("useBackdropVideos", "liveTvInViews"), dict(useBackdropVideos=False, liveTvInViews=True))

	def test_live_tv_no_longer_stopped(self):
		self.open(stopLiveTvOnStartup=True, playTheme=True)
		self.turn("stopLiveTvOnStartup")
		self.assertFalse(self.has_row("playTheme"))
		self.screen.keyCancel()
		self.assertEqual(self.values("stopLiveTvOnStartup", "playTheme"), dict(stopLiveTvOnStartup=True, playTheme=True))

	def test_a_change_in_a_row_that_went_away(self):
		self.open(stopLiveTvOnStartup=True)
		self.turn("playTheme")
		self.turn("useBackdropVideos")
		self.screen.keyCancel()
		self.assertEqual(self.values("useBackdropVideos", "playTheme"), dict(useBackdropVideos=False, playTheme=False))

	def test_the_same_when_the_image_has_nothing_to_ask(self):
		"""The rows on the screen are all as they were; the one that was
		changed has come and gone."""
		self.open(stopLiveTvOnStartup=False)
		self.turn("stopLiveTvOnStartup")
		self.turn("playTheme")
		self.turn("stopLiveTvOnStartup")

		self.screen.keyCancel()

		self.assertEqual((self.screen.asked, self.screen.closed), (0, 1))
		self.assertEqual(self.values("stopLiveTvOnStartup", "playTheme"), dict(stopLiveTvOnStartup=False, playTheme=False))

	def test_only_looking(self):
		stored = dict(stopLiveTvOnStartup=False, useBackdropVideos=True, playTheme=True, fastScroll=True, liveTvInViews=True)
		self.open(**stored)
		self.assertEqual(self.values(*stored), stored)
		self.screen.keyCancel()
		self.assertEqual(self.values(*stored), stored)

	def test_a_no_to_the_question_keeps_the_changes(self):
		self.open(stopLiveTvOnStartup=True, playTheme=True)
		self.screen.answer = False
		self.turn("useBackdropVideos")
		self.screen.keyCancel()
		self.assertEqual((self.screen.closed, self.settings.useBackdropVideos.value), (0, True))


class TestTurningItBack(_Case):

	def test_the_rows_come_back_as_they_were(self):
		self.open(stopLiveTvOnStartup=True, playTheme=True, fastScroll=True)
		self.turn("useBackdropVideos")
		self.turn("useBackdropVideos")
		self.assertTrue(self.has_row("playTheme") and self.has_row("fastScroll"))
		self.assertEqual(self.values("playTheme", "fastScroll"), dict(playTheme=True, fastScroll=True))


class TestSaving(_Case):

	ALL_ON = dict(stopLiveTvOnStartup=True, playTheme=True, fastScroll=True, liveTvInViews=True)

	def stored(self, *names):
		return dict((name, getattr(self.settings, name).stored) for name in names)

	def test_backdrop_videos_turn_the_others_off(self):
		self.open(**self.ALL_ON)
		self.turn("useBackdropVideos")
		self.screen.keySave()

		expected = dict(useBackdropVideos=True, stopLiveTvOnStartup=True, playTheme=False, fastScroll=False, liveTvInViews=False)
		self.assertEqual(self.screen.closed, 1)
		self.assertEqual(self.stored(*expected), expected)
		self.assertEqual(self.values(*expected), expected)

	def test_no_themes_over_live_tv(self):
		self.open(**self.ALL_ON)
		self.turn("stopLiveTvOnStartup")
		self.screen.keySave()

		expected = dict(stopLiveTvOnStartup=False, playTheme=False, fastScroll=True, liveTvInViews=True)
		self.assertEqual(self.stored(*expected), expected)
		self.assertEqual(self.values(*expected), expected)

	def test_nothing_else_is_turned_off(self):
		self.open(**self.ALL_ON)
		self.turn("showUnSeenCounts")
		self.screen.keySave()
		expected = dict(self.ALL_ON, showUnSeenCounts=True)
		self.assertEqual(self.stored(*expected), expected)


class TestPickingAFolder(_Case):

	FOLDERS = dict(media="mediafolderpath", config="configfolderpath", player="playerTempPath", log="logfolderpath", cache="cachefolderpath")

	def test_it_is_stored_at_once(self):
		for kind, name in self.FOLDERS.items():
			self.open(**{name: "/hdd/old/"})
			self.screen.savePathConfig("/hdd/new/", kind)
			self.screen.keyCancel()
			self.assertEqual((kind, getattr(self.settings, name).stored, getattr(self.settings, name).value), (kind, "/hdd/new/", "/hdd/new/"))

	def test_and_takes_no_other_change_with_it(self):
		for answer in ("/hdd/new/", None):
			self.open(stopLiveTvOnStartup=True, playTheme=True, mediafolderpath="/hdd/old/")
			self.turn("useBackdropVideos")
			self.screen.savePathConfig(answer, "media")
			self.screen.keyCancel()
			self.assertEqual(self.values("useBackdropVideos", "playTheme", "mediafolderpath"),
				dict(useBackdropVideos=False, playTheme=True, mediafolderpath=answer or "/hdd/old/"))


if __name__ == "__main__":
	unittest.main()
