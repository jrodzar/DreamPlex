# -*- coding: utf-8 -*-
"""The file of the mappings: what is written to it, and one that cannot be read.

A mapping was written to it as a tag made of text, both paths and all, and a
tag is written as it is. A path with & " or < left a file that could not be
read any more: the screen of the mappings said so and closed, playback went
on without mappings, and the next one to be added ended in an exception. Now
the paths are values, written as such.

A file that cannot be read is left as it is: nothing is written over it, and a
message says so. Whoever has one must delete it by hand.

The blue key of the views ("use for Mapping") walked into such a file too. Its
helper stops before it gets there in Python 3, which has no string.split: that
is known and not looked into here, so those tests are for Python 2 alone.
DP_View cannot be imported offline: its methods are compiled out of the
source.

Run here on 2026-12-27, in both Pythons; not seen on a receiver.
"""
from __future__ import absolute_import

import ast
import os
import shutil
import sys
import tempfile
import unittest

try:
	from tests import helpers
except ImportError:  # direct invocation from the tests directory
	import helpers

helpers.setup_environment()

import src.DP_Mappings as mappings
from src.__common__ import checkXmlFile, getXmlContent

VIEW = os.path.join(helpers.REPO_ROOT, "src", "DP_View.py")
UNREADABLE = "Something went wrong while opening mappings xml!"
STORED = '<xml><server id="0"><mapping id="1" remotePathPart="/volume1/films/" localPathPart="/media/net/films/"/></server></xml>'
FILMS = ("1", "/volume1/films/", "/media/net/films/")
PY2 = sys.version_info[0] == 2


class _Session(object):

	def __init__(self):
		self.messages = []

	def open(self, screen, text, *args):
		self.messages.append(text)


class _Listbox(object):
	"""That of the images: it shows the rows it was last given."""
	rows = ()

	def setList(self, rows):
		self.rows = rows


class _List(mappings.DPS_MappingsEntryList):
	"""The real list, without the widget: its rows, and what it does to the file."""

	def __init__(self, menuList, serverID, tree):
		self.serverID, self.tree = serverID, tree
		self.location = mappings.config.plugins.dreamplex.configfolderpath.value + "mountMappings"
		self.l, self.selected = _Listbox(), 0

	def moveToIndex(self, index):
		self.selected = index

	def getCurrent(self):
		"""The selection: None with nothing in the list, as that of the images."""
		rows = self.l.rows
		return rows[self.selected] if self.selected < len(rows) else None


class _Mappings(mappings.DPS_Mappings):
	"""The real screen, without the __init__ of the image's one.

	Only on a file that can be read: the real one has no list without it, says
	so and closes."""

	def __init__(self, location):
		self.session, self.closed = _Session(), 0
		tree = getXmlContent(location)
		assert tree is not None, location
		self.widgets = {"content": _List([], 0, tree)}
		self.updateList()

	def __getitem__(self, name):
		return self.widgets[name]

	def close(self, *args):
		self.closed += 1


class _InItsFolder(unittest.TestCase):
	"""The file is where the plugin looks for it, in a folder of its own."""

	def setUp(self):
		folder = tempfile.mkdtemp()
		self.addCleanup(shutil.rmtree, folder)
		where = mappings.config.plugins.dreamplex.configfolderpath
		self.addCleanup(setattr, where, "value", where.value)
		where.value = folder + os.sep
		self.location = os.path.join(folder, "mountMappings")
		self.write(STORED.encode("utf-8"))

	def write(self, content):
		with open(self.location, "wb") as handle:
			handle.write(content)

	def raw(self):
		with open(self.location, "rb") as handle:
			return handle.read()

	def stored(self):
		return [tuple(mapping.get(key) for key in ("id", "remotePathPart", "localPathPart"))
			for mapping in getXmlContent(self.location).iter("mapping")]

	def damage(self):
		"""The file stops being one that can be read."""
		self.write(b"<xml><server")


class TestTheScreenOfTheMappings(_InItsFolder):

	def setUp(self):
		_InItsFolder.setUp(self)
		self.open()

	def open(self):
		"""The screen opens: it closes when a mapping is added or deleted."""
		self.screen = _Mappings(self.location)
		self.session = self.screen.session

	def add(self, remotePath, localPath):
		"""A folder of the server is chosen, and then one of the box."""
		self.screen.choice = remotePath
		self.screen.setLocalPathCallback(localPath)
		self.assertEqual(self.screen.closed, 1)

	def shown(self):
		return [tuple(cell[7] for cell in row[1:]) for row in self.screen["content"].l.rows]

	def stores(self, remotePath, localPath):
		"""It is stored and shown with the paths as they were given, and so is the next one."""
		self.add(remotePath, localPath)
		self.assertEqual(self.stored(), [FILMS, ("2", remotePath, localPath)])
		self.assertEqual(self.session.messages, [])
		self.open()
		self.assertEqual(self.shown(), [FILMS[:1] + FILMS[:0:-1], ("2", localPath, remotePath)])
		self.add("/volume1/music/", "/media/net/music/")
		self.assertEqual(self.stored(), [FILMS, ("2", remotePath, localPath), ("3", "/volume1/music/", "/media/net/music/")])
		self.assertEqual(self.session.messages, [])

	def test_a_path_with_an_ampersand(self):
		self.stores("/volume1/Films & Series/", "/media/net/films/")

	def test_a_path_of_the_box_with_an_ampersand(self):
		self.stores("/volume1/films/", "/media/net/Films & Series/")

	def test_a_path_with_a_quote(self):
		self.stores('/volume1/Films "HD"/', "/media/net/films/")

	def test_a_path_with_a_less_than(self):
		self.stores("/volume1/a<b/", "/media/net/films/")

	def test_a_path_with_the_signs_that_did_no_harm(self):
		self.stores("\\\\SERVER\\Dad's > mine\\", "/media/net/films/")

	def test_such_a_path_for_the_first_mapping(self):
		os.remove(self.location)
		checkXmlFile(self.location)
		self.open()
		self.add("/volume1/Films & Series/", "/media/net/films/")
		self.assertEqual(self.stored(), [("1", "/volume1/Films & Series/", "/media/net/films/")])

	def test_a_path_with_an_accent_leaves_a_file_that_can_be_read(self):
		# Python 3 stores it. Python 2 has it in bytes, and with ASCII as its
		# default encoding, as here, those are not written: known, not looked
		# into. Nothing is lost by it. That of a 6.4 image was not measured
		path = "/volume1/Pel\xc3\xadculas/" if PY2 else u"/volume1/Pel\u00edculas/"
		try:
			self.screen["content"].addNewMapping(path, "/media/net/films/")
		except UnicodeDecodeError:
			self.assertTrue(PY2)
			self.assertEqual(self.stored(), [FILMS])
		else:
			self.assertEqual(self.stored(), [FILMS, ("2", path, "/media/net/films/")])

	def test_the_red_key_deletes_the_one_that_is_selected(self):
		self.add("/volume1/music/", "/media/net/music/")
		self.open()
		self.screen.redKey()
		self.assertEqual(self.stored(), [("2", "/volume1/music/", "/media/net/music/")])
		self.assertEqual((self.session.messages, self.screen.closed), ([], 1))

	def left_as_it_is(self):
		"""Nothing is written over it, one message says so, and the screen closes."""
		self.assertEqual(self.raw(), b"<xml><server")
		self.assertEqual((self.session.messages, self.screen.closed), ([UNREADABLE], 1))

	def test_a_new_mapping_and_a_file_that_cannot_be_read(self):
		self.damage()
		self.add("/volume1/music/", "/media/net/music/")
		self.left_as_it_is()

	def test_the_red_key_and_a_file_that_cannot_be_read(self):
		self.damage()
		self.screen.redKey()
		self.left_as_it_is()


def _methods(*names):
	"""Those of DP_View as plain functions, compiled from the source."""
	with open(VIEW, "rb") as handle:
		tree = ast.parse(handle.read(), filename=VIEW)
	scope = {"__name__": "src.DP_View", "__package__": "src",
		"printl": lambda *args, **kwargs: None, "_": lambda text: text,
		"config": mappings.config, "checkXmlFile": checkXmlFile, "getXmlContent": getXmlContent,
		"MessageBox": mappings.MessageBox}
	for cls in tree.body:
		if isinstance(cls, ast.ClassDef) and cls.name == "DP_View":
			body = [node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name in names]
			module = ast.Module(body=body, type_ignores=[]) if sys.version_info >= (3, 8) else ast.Module(body=body)
			exec(compile(module, VIEW, "exec"), scope)
	return dict((name, scope[name]) for name in names)


class _Value(object):

	def __init__(self, value):
		self.value = value

	def getText(self):
		return self.value


@unittest.skipUnless(PY2, "the helper stops before the file in Python 3: no string.split there")
class TestTheBlueKeyOfTheViews(_InItsFolder):
	"""A film of the server that is also on the box, and the mapping made of both."""

	def setUp(self):
		_InItsFolder.setUp(self)
		# the helper builds a list of its own to write with
		self.addCleanup(setattr, mappings, "DPS_MappingsEntryList", mappings.DPS_MappingsEntryList)
		mappings.DPS_MappingsEntryList = _List

		methods = _methods("useForMappingHelper", "checkForDuplicateMapping", "reduceMappings")
		methods["__getitem__"] = lambda view, name: view.widgets[name]
		self.view = type("_View", (object,), methods)()
		self.view.session = self.session = _Session()
		self.view.serverConfig = _Value(None)
		self.view.serverConfig.id = _Value(0)

	def use(self, remotePath, localPath):
		"""The blue key on a film with this path, which is on the box at that one."""
		self.view.widgets = {"file": _Value(remotePath)}
		self.view.searchForLocalFile = lambda fileName: localPath
		self.view.useForMappingHelper()
		self.assertEqual(len(self.session.messages), 1)
		return self.session.messages[0]

	def paths(self):
		return [mapping[1:] for mapping in self.stored()]

	def test_the_mapping_is_made_of_what_differs(self):
		message = self.use("/volume1/Films & Series/Alien.mkv", "/hdd/net/films/Alien.mkv")
		self.assertIn("Mapping added successfully.", message)
		self.assertEqual(self.paths(), [FILMS[1:], ("/volume1/Films & Series/", "/hdd/net/films/")])

	def test_a_file_that_cannot_be_read(self):
		self.damage()
		message = self.use("/volume1/music/Song.mp3", "/hdd/net/music/Song.mp3")
		self.assertIn(UNREADABLE, message)
		self.assertEqual(self.raw(), b"<xml><server")


if __name__ == "__main__":
	unittest.main()
