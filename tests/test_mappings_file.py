# -*- coding: utf-8 -*-
"""The file of the mappings: what is written to it, and one that cannot be read.

A mapping was written to it as a tag made of text, both paths and all, and a
tag is written as it is. A path with & " or < left a file that could not be
read any more: the screen of the mappings said so and closed, playback went
on without mappings, and the next one to be added ended in an exception. Now
the paths are values, written as such.

A file that cannot be read is left as it is: nothing is written over it, and a
message says so. Whoever has one must delete it by hand.

The blue key of the views ("use for Mapping", after the key 3) walked into such
a file too, in Python 2. In Python 3 it did not get that far: its helper split
the path with string.split, which is not there, and the key ended in an
exception before it looked at anything. Now it is the path that is split.
Python 2 has both, so there it is a test that reads the code which tells the
old helper from the new one.

A new mapping gets a number of its own: one more than the highest its server
has in the file. It was one more than that of the last row of the list on the
screen, and the blue key has no list on a screen: each of its mappings got the
number 1, and the screen then went on from the last row, which repeated
another. The red key deletes by number, so it took all those that shared one.
A last row without a number, or with one that is not a number, ended the next
one of the screen in an exception; now such a mapping does not count. Those
that share a number already are left as they are, and so is the red key.

The folders that both paths end in are left out of what the blue key stores.
Its helper looked for the name of each as a piece of text, in both paths, and
cut them where it first came: "music" was found in "music.box", and a folder
that a path had twice was cut at the first one. Now a name counts when it is
the last one of both paths, and the whole of it.

DP_View cannot be imported offline: its methods are compiled out of the
source.

Run here on 2026-12-27 and 2026-12-28, in both Pythons; not seen on a receiver.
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


def _file(mine, theirs=()):
	"""One with mappings of these numbers for the server, and of those for another one.

	None is a mapping without a number."""
	def rows(numbers):
		return "".join('<mapping%s remotePathPart="/volume1/old%d/" localPathPart="/media/net/old%d/"/>'
			% ("" if number is None else ' id="%s"' % number, index, index) for index, number in enumerate(numbers))
	return ('<xml><server id="0">%s</server><server id="5">%s</server></xml>' % (rows(mine), rows(theirs))).encode("utf-8")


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

	def numbers(self, server="0"):
		"""Those of the mappings of a server, as they are in the file."""
		return [mapping.get("id") for node in getXmlContent(self.location).findall("server")
			if node.get("id") == server for mapping in node.findall("mapping")]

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


def _nodes(*names):
	"""Those of DP_View as they are in the source."""
	with open(VIEW, "rb") as handle:
		tree = ast.parse(handle.read(), filename=VIEW)
	for cls in tree.body:
		if isinstance(cls, ast.ClassDef) and cls.name == "DP_View":
			found = [node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name in names]
			assert len(found) == len(names), names
			return found
	raise AssertionError("class DP_View not found")


def _methods(*names):
	"""... and as plain functions, compiled from it."""
	body = _nodes(*names)
	scope = {"__name__": "src.DP_View", "__package__": "src",
		"printl": lambda *args, **kwargs: None, "_": lambda text: text,
		"config": mappings.config, "checkXmlFile": checkXmlFile, "getXmlContent": getXmlContent,
		"MessageBox": mappings.MessageBox}
	module = ast.Module(body=body, type_ignores=[]) if sys.version_info >= (3, 8) else ast.Module(body=body)
	exec(compile(module, VIEW, "exec"), scope)
	return dict((name, scope[name]) for name in names)


class _Value(object):

	def __init__(self, value):
		self.value = value

	def getText(self):
		return self.value


class _WithTheBlueKey(_InItsFolder):
	"""A view whose blue key is "use for Mapping"."""

	def setUp(self):
		_InItsFolder.setUp(self)
		# the helper builds a list of its own to write with
		self.addCleanup(setattr, mappings, "DPS_MappingsEntryList", mappings.DPS_MappingsEntryList)
		mappings.DPS_MappingsEntryList = _List

		methods = _methods("useForMappingHelper", "checkForDuplicateMapping", "reduceMappings", "getIndexOfLastName")
		methods["__getitem__"] = lambda view, name: view.widgets[name]
		self.view = type("_View", (object,), methods)()
		self.view.session = self.session = _Session()
		self.view.serverConfig = _Value(None)
		self.view.serverConfig.id = _Value(0)

	def use(self, remotePath, localPath):
		"""The blue key on a film with this path, which is on the box at that one, or is not."""
		self.session.messages[:] = []
		self.view.widgets = {"file": _Value(remotePath)}
		self.view.searchForLocalFile = lambda fileName: localPath
		self.view.useForMappingHelper()
		self.assertEqual(len(self.session.messages), 1)
		return self.session.messages[0]


class TestTheBlueKeyOfTheViews(_WithTheBlueKey):
	"""A film of the server that is also on the box, and the mapping made of both."""

	def test_the_mapping_is_made_of_what_differs(self):
		message = self.use("/volume1/Films & Series/Alien.mkv", "/hdd/net/films/Alien.mkv")
		self.assertIn("Mapping added successfully.", message)
		self.assertEqual(self.stored(), [FILMS, ("2", "/volume1/Films & Series/", "/hdd/net/films/")])

	def test_the_folders_that_are_the_same_are_left_out(self):
		message = self.use("/volume1/video/Films/Alien/Alien.mkv", "/hdd/net/Films/Alien/Alien.mkv")
		self.assertIn("Mapping added successfully.", message)
		self.assertEqual(self.stored(), [FILMS, ("2", "/volume1/video/", "/hdd/net/")])

	def test_a_path_of_windows_keeps_its_backslashes(self):
		message = self.use("\\\\SERVER\\Films\\Alien.mkv", "/hdd/net/films/Alien.mkv")
		self.assertIn("Mapping added successfully.", message)
		self.assertEqual(self.stored(), [FILMS, ("2", "\\\\SERVER\\Films\\", "/hdd/net/films/")])

	def test_the_same_mapping_is_not_stored_twice(self):
		self.use("/volume1/video/Alien.mkv", "/hdd/net/films/Alien.mkv")
		message = self.use("/volume1/video/Brazil.mkv", "/hdd/net/films/Brazil.mkv")
		self.assertIn("Duplicate mapping detected.", message)
		self.assertEqual(self.stored(), [FILMS, ("2", "/volume1/video/", "/hdd/net/films/")])

	def test_a_film_that_is_not_on_the_box(self):
		before = self.raw()
		message = self.use("/volume1/video/Alien.mkv", None)
		self.assertIn("Couldn't find the file on your box.", message)
		self.assertEqual(self.raw(), before)

	def test_a_file_that_cannot_be_read(self):
		self.damage()
		message = self.use("/volume1/music/Song.mp3", "/hdd/net/music/Song.mp3")
		self.assertIn(UNREADABLE, message)
		self.assertEqual(self.raw(), b"<xml><server")

	def test_the_path_is_split_without_the_string_module(self):
		# Python 2 has string.split and Python 3 does not: in 2 nothing but
		# the code tells the one from the other
		helper = _nodes("useForMappingHelper")[0]
		imported = [alias.name for node in ast.walk(helper) if isinstance(node, ast.Import) for alias in node.names]
		used = [node.attr for node in ast.walk(helper)
			if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "string"]
		self.assertEqual((imported, used), ([], []))


class TestTheNumberOfANewMapping(_WithTheBlueKey):
	"""One more than the highest its server has in the file, whoever adds it."""

	def blue(self, theirs, ours):
		"""The blue key on a film that is in this folder of the server and in that one of the box."""
		message = self.use("/volume1/%s/Film.mkv" % theirs, "/hdd/net/%s/Film.mkv" % ours)
		self.assertIn("Mapping added successfully.", message)

	def screen(self, name):
		"""The screen of the mappings: a folder of the server, and then one of the box."""
		screen = _Mappings(self.location)
		screen.choice = "/volume1/%s/" % name
		screen.setLocalPathCallback("/media/net/%s/" % name)
		self.assertEqual((screen.session.messages, screen.closed), ([], 1))

	def test_the_blue_key_goes_on_from_what_is_stored(self):
		self.blue("music", "audio")
		self.assertEqual(self.stored(), [FILMS, ("2", "/volume1/music/", "/hdd/net/audio/")])
		self.blue("series", "shows")
		self.assertEqual(self.numbers(), ["1", "2", "3"])

	def test_the_screen_the_blue_key_and_the_screen(self):
		self.screen("music")
		self.blue("series", "shows")
		self.screen("photos")
		self.assertEqual(self.numbers(), ["1", "2", "3", "4"])

	def test_the_blue_key_the_screen_and_the_blue_key(self):
		self.blue("music", "audio")
		self.screen("series")
		self.blue("photos", "pictures")
		self.assertEqual(self.numbers(), ["1", "2", "3", "4"])

	def test_the_first_one_of_a_server_by_the_blue_key(self):
		self.write(b'<xml><server id="5"><mapping id="7" remotePathPart="/a/" localPathPart="/b/"/></server></xml>')
		self.blue("music", "audio")
		self.assertEqual((self.numbers(), self.numbers("5")), (["1"], ["7"]))

	def test_a_server_that_has_none_left(self):
		self.write(b'<xml><server id="0"/></xml>')
		self.blue("music", "audio")
		self.assertEqual(self.numbers(), ["1"])

	def test_the_highest_counts_and_not_the_last_for_the_screen(self):
		self.write(_file(["10", "9"]))
		self.screen("music")
		self.assertEqual(self.numbers(), ["10", "9", "11"])

	def test_the_highest_counts_and_not_the_last_for_the_blue_key(self):
		self.write(_file(["10", "9"]))
		self.blue("music", "audio")
		self.assertEqual(self.numbers(), ["10", "9", "11"])

	def test_a_number_that_is_free_in_between_is_not_taken(self):
		self.write(_file(["1", "3"]))
		self.blue("music", "audio")
		self.assertEqual(self.numbers(), ["1", "3", "4"])

	def test_those_of_another_server_do_not_count(self):
		self.write(_file(["1"], theirs=["7", "8"]))
		self.blue("music", "audio")
		self.screen("series")
		self.assertEqual((self.numbers(), self.numbers("5")), (["1", "2", "3"], ["7", "8"]))

	def test_a_file_with_a_number_twice_gets_no_more_of_them(self):
		# what the blue key left before, which stays as it is
		self.write(_file(["1", "1"]))
		before = self.stored()
		self.blue("music", "audio")
		self.screen("series")
		self.assertEqual(self.numbers(), ["1", "1", "2", "3"])
		self.assertEqual(self.stored()[:2], before)

	def test_the_red_key_on_an_old_one_leaves_that_of_the_blue_key(self):
		self.blue("music", "audio")
		screen = _Mappings(self.location)
		self.assertEqual(screen["content"].getCurrent()[1][7], "1")
		screen.redKey()
		self.assertEqual(self.stored(), [("2", "/volume1/music/", "/hdd/net/audio/")])
		self.assertEqual((screen.session.messages, screen.closed), ([], 1))

	def test_a_number_that_is_not_one_does_not_count_for_the_screen(self):
		# written by hand, and the last row: the screen went on from it
		self.write(_file(["2", "x"]))
		self.screen("music")
		self.assertEqual(self.numbers(), ["2", "x", "3"])

	def test_a_mapping_without_a_number_does_not_count_for_the_screen(self):
		self.write(_file(["2", None]))
		self.screen("music")
		self.assertEqual(self.numbers(), ["2", None, "3"])

	def test_neither_of_them_counts_for_the_blue_key(self):
		self.write(_file(["x", "2", None]))
		self.blue("music", "audio")
		self.assertEqual(self.numbers(), ["x", "2", None, "3"])


class TestTheFoldersOfAMapping(_WithTheBlueKey):
	"""The folders that both paths end in are left out: the last ones, and whole names."""

	def mapping(self, remotePath, localPath):
		"""What the blue key stores for a film with this path that is on the box at that one."""
		message = self.use(remotePath, localPath)
		self.assertIn("Mapping added successfully.", message)
		stored = self.stored()
		self.assertEqual(stored[:-1], [FILMS])
		number, remotePart, localPart = stored[-1]
		# each part is the beginning of its path, and what follows is the same in both
		self.assertEqual(remotePath[:len(remotePart)], remotePart)
		self.assertEqual(localPart + remotePath[len(remotePart):].replace("\\", "/"), localPath)
		return remotePart, localPart

	def test_a_folder_of_the_box_whose_name_begins_with_that_of_the_server(self):
		self.assertEqual(self.mapping("/volume1/music/Film.mkv", "/hdd/net/music.box/Film.mkv"),
			("/volume1/music/", "/hdd/net/music.box/"))

	def test_a_folder_of_the_box_whose_name_ends_with_that_of_the_server(self):
		self.assertEqual(self.mapping("/volume1/music/Film.mkv", "/hdd/net/oldmusic/Film.mkv"),
			("/volume1/music/", "/hdd/net/oldmusic/"))

	def test_a_folder_of_the_server_whose_name_begins_with_that_of_the_box(self):
		self.assertEqual(self.mapping("/volume1/music.old/Film.mkv", "/hdd/net/music/Film.mkv"),
			("/volume1/music.old/", "/hdd/net/music/"))

	def test_the_name_inside_that_of_a_folder_further_up_on_the_box(self):
		self.assertEqual(self.mapping("/volume1/video/Film.mkv", "/hdd/videos-nas/films/Film.mkv"),
			("/volume1/video/", "/hdd/videos-nas/films/"))

	def test_a_folder_of_that_name_further_up_on_the_box(self):
		self.assertEqual(self.mapping("/volume1/hdd/Film.mkv", "/hdd/x/Film.mkv"),
			("/volume1/hdd/", "/hdd/x/"))

	def test_a_folder_that_the_path_of_the_server_has_twice(self):
		self.assertEqual(self.mapping("/data/films/hd/films/Film.mkv", "/hdd/films/Film.mkv"),
			("/data/films/hd/", "/hdd/"))

	def test_a_folder_that_the_path_of_the_box_has_twice(self):
		self.assertEqual(self.mapping("/data/films/Film.mkv", "/hdd/films/copy/films/Film.mkv"),
			("/data/", "/hdd/films/copy/"))

	def test_the_name_of_the_film_in_that_of_a_folder_of_the_server(self):
		self.assertEqual(self.mapping("/volume1/Film.mkv.parts/Film.mkv", "/hdd/other/Film.mkv"),
			("/volume1/Film.mkv.parts/", "/hdd/other/"))

	def test_the_name_of_the_film_in_that_of_a_folder_of_the_box(self):
		self.assertEqual(self.mapping("/volume1/other/Film.mkv", "/hdd/Film.mkv.parts/Film.mkv"),
			("/volume1/other/", "/hdd/Film.mkv.parts/"))

	def test_names_that_differ_in_their_capitals_are_not_the_same(self):
		self.assertEqual(self.mapping("/volume1/Films/Film.mkv", "/hdd/net/films/Film.mkv"),
			("/volume1/Films/", "/hdd/net/films/"))

	def test_a_folder_with_an_accent_that_both_end_in(self):
		self.assertEqual(self.mapping("/volume1/Pel·lícules/Film.mkv", "/hdd/net/Pel·lícules/Film.mkv"),
			("/volume1/", "/hdd/net/"))

	def test_all_the_folders_of_the_box_are_at_the_end_of_those_of_the_server(self):
		self.assertEqual(self.mapping("/mnt/hdd/Films/Film.mkv", "/hdd/Films/Film.mkv"), ("/mnt/", "/"))

	def test_the_same_path_on_both(self):
		self.assertEqual(self.mapping("/hdd/Films/Film.mkv", "/hdd/Films/Film.mkv"), ("/", "/"))

	def test_a_film_at_the_top_of_the_server(self):
		self.assertEqual(self.mapping("/Film.mkv", "/hdd/net/Film.mkv"), ("/", "/hdd/net/"))

	def test_the_drive_of_a_path_of_windows_stays(self):
		self.assertEqual(self.mapping("C:\\Videos\\Film.mkv", "/hdd/Videos/Film.mkv"), ("C:\\", "/hdd/"))

	def test_a_path_of_the_server_without_a_folder_is_left_whole(self):
		# never a part of the server with nothing in it
		self.assertEqual(self.mapping("Film.mkv", "/hdd/net/Film.mkv"), ("Film.mkv", "/hdd/net/Film.mkv"))


if __name__ == "__main__":
	unittest.main()
