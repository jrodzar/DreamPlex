# -*- coding: utf-8 -*-
"""The folder selector: what "Cancel" and EXIT answer with, and "Add Entry".

"Cancel" (the red key) and EXIT of the folder selector answered with the folder
under the cursor, as "Ok" does. A new mapping went on with that folder, and
was written right then when a folder of the server had been picked before. A
folder row of the settings took it as well. They answer with no folder now.

The green key of the screen of the mappings ("Add Entry") opens a list of the
folders of the server first. That list is what the server answered with, and
when it answered with none the list was a box with nothing in it, only there
to be left again. Now the folders of the box come first then.

The on-screen keyboard, for the path of the server when none was picked, came
up with three example paths in it, as its text: they had to be deleted before
the path could be typed, and accepted as they were they were the mapping. It
starts empty now.

The screens are the real ones, the selector and the screen of the mappings
with their own __init__, on the stand-ins for enigma2 of the harness. A key is
pressed through the table the screen gave to its ActionMap, and what a screen
is closed with goes to who waits for it, as on a box. The tests look at the
file of the mappings and at the folder a row holds.

Run here on 2026-12-29, in both Pythons; not seen on a receiver.
"""
from __future__ import absolute_import

import unittest

try:
	from tests import helpers
	from tests import test_mappings_file as mappings_file
except ImportError:  # direct invocation from the tests directory
	import helpers
	import test_mappings_file as mappings_file

helpers.setup_environment()

import src.DP_Mappings as mappings
import src.DP_PathSelector as selector
import src.DP_Settings as settings

NOT_COMPLETED = "Adding new mapping was not completed"
KEYBOARD = "Enter your remote path segment here:"
FILMS = mappings_file.FILMS
SERVER = ["/volume1/films/", "/volume1/series/"]
SERIES = ("/volume1/series/", "/volume1/series/", 1)

# the rows of the selector by the folder it is opened on: the folder each one
# answers with. At the top the first one is the list of the storage devices,
# which is no folder, and inside a folder it is the folder above; the cursor
# starts on the first row. Read in the FileList of openATV (its master, on
# 2026-12-29), not seen on a receiver
HELD = "/media/hdd/dreamplex/media/"
ROWS = {
	"/": [None, "/hdd/", "/media/"],
	HELD: ["/media/hdd/dreamplex/", "/media/hdd/dreamplex/media/posters/"],
}
FOLDER_ROWS = [("media", "mediafolderpath"), ("config", "configfolderpath"), ("player", "playerTempPath"),
	("log", "logfolderpath"), ("cache", "cachefolderpath")]


def _keys(contexts, actions, prio=0):
	"""An ActionMap: the table of what each key runs."""
	return actions


class _FileList(object):
	"""That of the images as far as the selector asks it: the row the cursor is on, as (folder, is one)."""

	def __init__(self, directory, **kwargs):
		self.rows, self.index = ROWS[directory], 0

	def getSelection(self):
		return (self.rows[self.index], True)

	def down(self):
		self.index += 1


class _Session(object):
	"""What the screens asked to open, in order, each with who waits for its answer."""

	def __init__(self):
		self.opened = []

	def open(self, screen, *args, **kwargs):
		self.opened.append((screen, args, kwargs, None))

	def openWithCallback(self, callback, screen, *args, **kwargs):
		self.opened.append((screen, args, kwargs, callback))

	def screens(self):
		return [screen for screen, args, kwargs, callback in self.opened]

	def messages(self):
		return [args[0] for screen, args, kwargs, callback in self.opened if screen is mappings.MessageBox]


class _OfABox(object):
	"""What a Screen of the images has and that of the harness has not: its
	widgets by name. And what it was closed with, None while it is open."""
	closedWith = None

	def __setitem__(self, name, widget):
		self.__dict__.setdefault("widgets", {})[name] = widget

	def __getitem__(self, name):
		return self.widgets[name]

	def close(self, *args):
		self.closedWith = args


class _Selector(_OfABox, selector.DPS_PathSelector):
	"""The real selector, its own __init__ included."""


class _Mappings(_OfABox, mappings.DPS_Mappings):
	"""The real screen of the mappings, its own __init__ included."""


class _Value(object):

	def __init__(self, value):
		self.value = self.stored = value

	def save(self):
		self.stored = self.value


class _Cursor(object):
	"""The list of the settings: the row the cursor is on."""

	def __init__(self, row):
		self.row = row

	def getCurrent(self):
		return self.row


class _Settings(settings.DPS_Settings):
	"""The real screen, without the __init__ of the image's one: its folder
	rows, each holding the same folder, and the cursor on one of them."""

	def __init__(self, session, name):
		self.session = session
		for myType, row in FOLDER_ROWS:
			setattr(self, row, (row, _Value(HELD)))
		self.widgets = {"config": _Cursor(getattr(self, name))}

	def __getitem__(self, name):
		return self.widgets[name]


class _OnABox(mappings_file._InItsFolder):
	"""The screens as a box has them, and a key of the selector."""

	def setUp(self):
		mappings_file._InItsFolder.setUp(self)
		for module, name, standin in (
				(selector, "FileList", _FileList),
				(selector, "ActionMap", _keys),
				(selector, "getGuiElements", dict),  # the pictures of the keys: no skin is loaded here
				(mappings, "ActionMap", _keys),
				(mappings, "getGuiElements", dict),
				(mappings, "DPS_MappingsEntryList", mappings_file._List),
				(mappings, "DPS_PathSelector", _Selector),
				(settings, "DPS_PathSelector", _Selector)):
			self.addCleanup(setattr, module, name, getattr(module, name))
			setattr(module, name, standin)
		self.session = _Session()

	def pressed(self, key, down, screen=_Selector, args=("/", "mapping")):
		"""The selector opens as it was asked for, the cursor goes down, and
		the key is pressed: what it is closed with."""
		shown = screen(self.session, *args)
		for step in range(down):
			shown["actions"]["down"]()
		shown["actions"][key]()
		self.assertIsNotNone(shown.closedWith, key)
		return shown.closedWith

	def selector(self, key, down=1):
		"""The same for the selector that was asked for last: its answer goes
		to who waits for it."""
		screen, args, kwargs, callback = self.session.opened[-1]
		self.assertIs(screen, _Selector)
		self.assertEqual(kwargs, {})
		callback(*self.pressed(key, down, screen, args))

	def answer(self, *answer):
		"""The screen that was asked for last is closed with this."""
		self.session.opened[-1][3](*answer)


class TestTheKeysOfTheFolderSelector(_OnABox):

	def test_cancel_and_exit_answer_with_no_folder(self):
		for key in ("red", "back"):
			for down in (0, 1, 2):
				self.assertEqual(self.pressed(key, down), (None, "mapping"), (key, down))

	def test_ok_answers_with_the_folder_under_the_cursor(self):
		self.assertEqual(self.pressed("green", 0), (None, "mapping"))
		self.assertEqual(self.pressed("green", 1), ("/hdd/", "mapping"))
		self.assertEqual(self.pressed("green", 2), ("/media/", "mapping"))


class _AddEntry(_OnABox):
	"""The green key of the screen of the mappings, followed as a box follows it."""

	def green(self, serverpaths):
		"""The screen opens with these folders of the server, and the key is pressed."""
		self.session = _Session()
		self.screen = _Mappings(self.session, 0, list(serverpaths))
		self.assertFalse(self.screen.error)
		self.screen["actions"]["green"]()

	def to_the_keyboard(self):
		"""The list is left with nothing picked, and a folder of the box is chosen."""
		self.green(SERVER)
		self.answer(None)
		self.selector("green")
		self.assertEqual(self.session.screens(), [mappings.ChoiceBox, _Selector, mappings.VirtualKeyBoard])

	def nothing_added(self):
		"""The file is as it was, one message says so, and the screen closes."""
		self.assertEqual(self.stored(), [FILMS])
		self.assertEqual(self.session.messages(), [NOT_COMPLETED])
		self.assertEqual(self.screen.closedWith, ())


class TestAddEntry(_AddEntry):

	def test_with_folders_of_the_server_their_list_comes_first(self):
		self.green(SERVER)
		self.assertEqual(self.session.screens(), [mappings.ChoiceBox])
		self.assertEqual(self.session.opened[-1][2], {"title": "Select plex folder",
			"list": [("/volume1/films/", "/volume1/films/", 0), SERIES]})
		self.assertIsNone(self.screen.closedWith)

	def test_without_folders_of_the_server_those_of_the_box_come_first(self):
		self.green([])
		self.assertEqual(self.session.screens(), [_Selector])
		self.assertEqual(self.session.opened[-1][1:3], (("/", "mapping"), {}))
		self.assertIsNone(self.screen.closedWith)

	def test_without_folders_of_the_server_the_path_is_typed(self):
		self.green([])
		self.selector("green")
		self.assertEqual(self.session.screens(), [_Selector, mappings.VirtualKeyBoard])
		self.answer("/volume1/music/")
		self.assertEqual(self.stored(), [FILMS, ("2", "/volume1/music/", "/hdd/")])
		self.assertEqual((self.session.messages(), self.screen.closedWith), ([], ()))

	def test_one_picked_from_the_list_needs_no_keyboard(self):
		self.green(SERVER)
		self.answer(SERIES)
		self.selector("green")
		self.assertEqual(self.session.screens(), [mappings.ChoiceBox, _Selector])
		self.assertEqual(self.stored(), [FILMS, ("2", "/volume1/series/", "/hdd/")])
		self.assertEqual((self.session.messages(), self.screen.closedWith), ([], ()))

	def test_the_keyboard_starts_empty(self):
		self.to_the_keyboard()
		self.assertEqual(self.session.opened[-1][2], {"title": KEYBOARD, "text": ""})

	def test_the_keyboard_accepted_as_it_opens_adds_nothing(self):
		# with the three examples in it, that was a mapping to them
		self.to_the_keyboard()
		self.answer(self.session.opened[-1][2]["text"])
		self.nothing_added()

	def test_the_keyboard_left_with_exit_adds_nothing(self):
		self.to_the_keyboard()
		self.answer(None)
		self.nothing_added()

	def test_the_path_that_is_typed_is_the_mapping(self):
		for path in ("/volume1/music/", "C:\\Videos\\", "\\\\SERVER\\Videos\\"):
			self.write(mappings_file.STORED.encode("utf-8"))
			self.to_the_keyboard()
			self.answer(path)
			self.assertEqual(self.stored(), [FILMS, ("2", path, "/hdd/")])
			self.assertEqual((self.session.messages(), self.screen.closedWith), ([], ()))


class TestCancelWhileAddingAMapping(_AddEntry):

	def test_cancelled_on_a_folder_no_mapping_is_added(self):
		for key in ("red", "back"):
			self.green(SERVER)
			self.answer(None)
			self.selector(key)
			self.assertEqual(self.session.screens(), [mappings.ChoiceBox, _Selector, mappings.MessageBox], key)
			self.nothing_added()

	def test_cancelled_after_a_folder_of_the_server_was_picked(self):
		# nothing was left to ask: the mapping was written as "Cancel" was pressed
		for key in ("red", "back"):
			self.green(SERVER)
			self.answer(SERIES)
			self.selector(key)
			self.nothing_added()

	def test_cancelled_without_folders_of_the_server(self):
		for key in ("red", "back"):
			self.green([])
			self.selector(key)
			self.assertEqual(self.session.screens(), [_Selector, mappings.MessageBox], key)
			self.nothing_added()

	def test_ok_on_the_row_that_is_no_folder_adds_nothing_either(self):
		self.green(SERVER)
		self.answer(SERIES)
		self.selector("green", down=0)
		self.nothing_added()


class TestAFolderRowOfTheSettings(_OnABox):
	"""OK on a folder row opens the selector on the folder the row holds."""

	def row(self, name, key, down):
		"""OK on that row and the key in the selector: the folder the row holds
		then, which is the one that is stored too."""
		self.session = _Session()
		screen = _Settings(self.session, name)
		screen.ok()
		self.assertEqual(len(self.session.opened), 1)
		self.selector(key, down)
		setting = getattr(screen, name)[1]
		self.assertEqual(setting.stored, setting.value)
		return setting.value

	def test_each_row_asks_for_its_own_folder_and_kind(self):
		for myType, name in FOLDER_ROWS:
			self.session = _Session()
			_Settings(self.session, name).ok()
			self.assertEqual([opened[:3] for opened in self.session.opened], [(_Selector, (HELD, myType), {})])

	def test_opened_and_left_again_the_row_keeps_its_folder(self):
		for myType, name in FOLDER_ROWS:
			for key in ("red", "back"):
				self.assertEqual(self.row(name, key, 0), HELD, (myType, key))

	def test_cancelled_on_another_folder_the_row_keeps_its_folder(self):
		for myType, name in FOLDER_ROWS:
			for key in ("red", "back"):
				self.assertEqual(self.row(name, key, 1), HELD, (myType, key))

	def test_ok_gives_the_row_the_folder_under_the_cursor(self):
		for myType, name in FOLDER_ROWS:
			self.assertEqual(self.row(name, "green", 0), "/media/hdd/dreamplex/", myType)
			self.assertEqual(self.row(name, "green", 1), "/media/hdd/dreamplex/media/posters/", myType)


if __name__ == "__main__":
	unittest.main()
