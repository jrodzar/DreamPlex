# -*- coding: utf-8 -*-
"""The rows of a server's settings screen follow its values, whatever the key.

Some rows are there only for one value of another: the MAC address of Wake on
Lan, the name of a server reached by DNS, the quality of a transcoded playback.
Left and right rebuilt the list; OK did not. Seen on a receiver by the DreamFin
fork, which shares this screen (OpenATV 7.6.0, 2026-12-17): OK on "Use Wake on
Lan" flipped the value and left the rows of the old one, until left or right
was pressed. The code here was the same; it was not seen on a receiver with
this plugin.

What the images do on OK, as that fork read it in their ConfigList: in 7.6.0 a
yes/no is flipped and a choice is picked from a menu, and the one thing called
is the on_change given to ConfigListScreen (7.2 and 8.0.1 have the same
methods; they were not read further). 6.4 does nothing with OK on either.

EXIT gives every setting its old value back, also the ones whose row is gone.
The image only looks at the rows of that moment (ConfigListScreen, read in
6.4, 7.6 and 8.0): another IP typed, then the connection changed to DNS, then
EXIT, left the new IP on, and enigma2 stored it the next time the entries were
saved. Found and fixed by the DreamFin fork too; not seen on a receiver with
this plugin.

The screen cannot be opened offline, so these tests compile its real methods
out of the source and run them on a small stand-in.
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

from Components.config import ConfigBoolean, ConfigElement, ConfigSelection

SERVER = os.path.join(helpers.REPO_ROOT, "src", "DP_Server.py")


def _server_config_class():
	with open(SERVER, "rb") as handle:
		tree = ast.parse(handle.read(), filename=SERVER)
	found = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "DPS_ServerConfig"]
	assert len(found) == 1
	return found[0]


def _real(*names):
	"""The real methods of DPS_ServerConfig, without its enigma2 base classes."""
	module = ast.parse("")
	module.body = [node for node in _server_config_class().body if isinstance(node, ast.FunctionDef) and node.name in names]
	assert len(module.body) == len(names), "a method was renamed or is gone: %r" % (names,)
	scope = {"printl": lambda *args, **kwargs: None, "_": lambda text: text, "config": helpers.get_config(), "ConfigListScreen": _ConfigListScreen,
		"getConfigListEntry": lambda *row: row, "ConfigBoolean": ConfigBoolean, "ConfigSelection": ConfigSelection}
	exec(compile(module, SERVER, "exec"), scope)
	return scope


class _ConfigListScreen(object):
	"""EXIT as the three images do it: the rows on the screen, no others."""

	def cancelConfirm(self, result):
		for row in self["config"].list:
			row[1].cancel()
		self.closed += 1


class _List(object):
	"""The widget: a list, a cursor, and how often it was filled."""

	def __init__(self):
		self.list, self.index, self.filled = [], 0, 0
		self.l = self

	def setList(self, rows):
		self.filled += 1

	def getCurrent(self):
		return self.list[self.index] if self.list else None


def _screen(**settings):
	names = ("createSetup", "addIpSettings", "addMyPlexSettings", "settingChanged", "keyCancel")
	scope = _real(*names)

	class _Screen(_ConfigListScreen):
		newmode = closed = 0
		setKeyNames = lambda self: None
		__getitem__ = lambda self, key: self.widgets[key]

		def rows(self):
			return [row[1] for row in self["config"].list]

		def press_ok(self, setting, value):
			"""OK as the images do it: the value changes, then on_change."""
			self["config"].index = self.rows().index(setting)
			setting.value = value
			self.settingChanged()

	for name in names:
		setattr(_Screen, name, scope[name])

	screen = _Screen()
	screen.widgets = {"config": _List()}
	screen.current = helpers.make_server_config(**settings)
	screen.settingsShown = []
	return screen


class TestOkRebuildsTheList(unittest.TestCase):

	def setUp(self):
		self.screen = _screen(wol=False)
		self.screen.createSetup()
		self.current = self.screen.current

	def test_the_image_is_given_the_method_to_call(self):
		init = [node for node in _server_config_class().body if isinstance(node, ast.FunctionDef) and node.name == "__init__"][0]
		calls = [node for node in ast.walk(init) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
			and node.func.attr == "__init__" and getattr(node.func.value, "id", "") == "ConfigListScreen"]
		self.assertEqual(len(calls), 1)
		given = dict((keyword.arg, keyword.value) for keyword in calls[0].keywords)
		self.assertEqual(getattr(given.get("on_change"), "attr", None), "settingChanged")
		self.assertEqual(given["on_change"].value.id, "self")

	def test_wake_on_lan(self):
		rows = (self.current.wol_mac, self.current.wol_delay)
		for row in rows:
			self.assertNotIn(row, self.screen.rows())
		self.screen.press_ok(self.current.wol, True)
		for row in rows:
			self.assertIn(row, self.screen.rows())
		self.screen.press_ok(self.current.wol, False)
		for row in rows:
			self.assertNotIn(row, self.screen.rows())

	def test_a_connection_type_picked_from_the_menu_of_ok(self):
		self.assertIn(self.current.ip, self.screen.rows())
		self.screen.press_ok(self.current.connectionType, "1")
		self.assertIn(self.current.dns, self.screen.rows())
		self.assertNotIn(self.current.ip, self.screen.rows())
		self.screen.press_ok(self.current.connectionType, "2")
		self.assertIn(self.current.myplexToken, self.screen.rows())
		self.assertNotIn(self.current.dns, self.screen.rows())

	def test_a_playback_type_picked_from_the_menu_of_ok(self):
		self.screen.press_ok(self.current.playbackType, "1")
		self.assertIn(self.current.transcodeVideoCodec, self.screen.rows())
		self.screen.press_ok(self.current.playbackType, "2")
		self.assertNotIn(self.current.transcodeVideoCodec, self.screen.rows())
		self.assertIn(self.current.useForcedSubtitles, self.screen.rows())


class TestItLeavesTheListAlone(unittest.TestCase):

	def test_when_a_text_or_a_number_changes(self):
		screen = _screen(connectionType="1", localAuth=True)
		screen.createSetup()
		current, filled = screen.current, screen["config"].filled
		for setting, value in ((current.name, "a"), (current.dns, "b"), (current.port, 32401), (current.myplexPassword, "c")):
			screen.press_ok(setting, value)
		self.assertEqual(screen["config"].filled, filled)

	def test_while_the_pin_has_not_been_given(self):
		"""The list is empty until then, and OK must not be what fills it."""
		screen = _screen(protectSettings=True)
		screen.settingChanged()
		self.assertEqual((screen.rows(), screen["config"].filled), ([], 0))


class TestExitGivesEverythingBack(unittest.TestCase):

	def setUp(self):
		"""The settings of the stubs have nothing to go back to."""
		cancel = ConfigElement.cancel
		self.addCleanup(setattr, ConfigElement, "cancel", cancel)
		ConfigElement.cancel = lambda setting: setattr(setting, "value", self.stored.get(id(setting), setting.value))

	def open(self, **settings):
		self.stored = {}
		screen = _screen(**settings)
		self.stored = dict((id(setting), setting.value) for setting in vars(screen.current).values() if isinstance(setting, ConfigElement))
		screen.createSetup()
		return screen

	def test_an_address_whose_row_went_away_with_the_connection_type(self):
		screen = self.open(host="192.0.2.10")
		screen.press_ok(screen.current.ip, [192, 0, 2, 11])
		screen.press_ok(screen.current.connectionType, "1")
		self.assertNotIn(screen.current.ip, screen.rows())

		screen.keyCancel()

		self.assertEqual((screen.current.connectionType.value, screen.current.ip.value), ("0", [192, 0, 2, 10]))
		self.assertEqual(screen.closed, 1)

	def test_a_row_that_was_not_there_when_the_screen_opened(self):
		screen = self.open(wol=False, wol_mac="000000000000")
		screen.press_ok(screen.current.wol, True)
		screen.press_ok(screen.current.wol_mac, "aabbccddeeff")
		screen.press_ok(screen.current.wol, False)

		screen.keyCancel()

		self.assertEqual((screen.current.wol.value, screen.current.wol_mac.value), (False, "000000000000"))

	def test_every_setting_that_had_a_row(self):
		screen = self.open(localAuth=True, myplexHomeUsers=True, wol=True)
		before = dict(self.stored)
		had = set()
		for playbackType, connectionType in (("0", "0"), ("1", "1"), ("2", "2"), ("0", "1")):
			screen.current.playbackType.value, screen.current.connectionType.value = playbackType, connectionType
			screen.createSetup()
			had.update(id(setting) for setting in screen.rows())
		changed = [setting for setting in vars(screen.current).values() if id(setting) in had]
		self.assertTrue(len(changed) > 20, len(changed))
		for setting in changed:
			setting.value = "changed"
		screen.current.connectionType.value = "0"
		screen.current.localAuth.value = screen.current.wol.value = False
		screen.createSetup()

		screen.keyCancel()

		self.assertEqual([setting.value for setting in changed], [before[id(setting)] for setting in changed])

	def test_before_the_pin_there_is_nothing_to_give_back(self):
		screen = _screen(protectSettings=True)
		screen.keyCancel()
		self.assertEqual(screen.closed, 1)


if __name__ == "__main__":
	unittest.main()
