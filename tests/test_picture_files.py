# -*- coding: utf-8 -*-
"""The picture files of a library: whose they are, and deleting them.

The name of a file is the name of the entry, the number of the title and the
kind of picture. That number is one of the server of the title: any other server
has a title with it too. Two servers behind one plex.tv account, or two entries
with the same name ("PlexServer", unless somebody changes it), shared their
files, and the poster of one showed on the title with that number on the other.

"delete Medias" (key 3 and then YELLOW, in any library) removed the poster and
the backdrop of the row without a look at whether they were there: a second
press, or a title without a backdrop, raised. On a folder row the poster is the
picture of the skin, and that is what it went for.

Both found and fixed by the DreamFin fork, which shares this view; the servers
behind one account are of this plugin alone. Not seen on a receiver with it.

DP_View and DP_Player cannot be imported offline (they are enigma2 screens), so
their real methods are compiled out of the source and run on a stand-in. The
library and the syncer are the real ones, against the mock server.
"""
from __future__ import absolute_import

import ast
import os
import shutil
import tempfile
import unittest

try:
	from tests import helpers
	from tests.plextvmock import PlexTv
except ImportError:  # direct invocation from the tests directory
	import helpers
	from plextvmock import PlexTv

helpers.setup_environment()

from src import DP_PlexLibrary as plex_library
from src.DP_Syncer import BackgroundMediaSyncer

VIEW = os.path.join(helpers.REPO_ROOT, "src", "DP_View.py")
PLAYER = os.path.join(helpers.REPO_ROOT, "src", "DP_Player.py")


def _method(path, className, name, scope):
	with open(path, "rb") as handle:
		tree = ast.parse(handle.read())
	owner = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == className][0]
	module = ast.parse("")
	module.body = [node for node in owner.body if isinstance(node, ast.FunctionDef) and node.name == name]
	assert len(module.body) == 1, "%s.%s" % (className, name)
	exec(compile(module, path, "exec"), scope)
	return scope[name]


class _MessageBox(object):
	TYPE_INFO, TYPE_ERROR = "info", "error"


class _Session(object):
	def __init__(self):
		self.shown = []

	def open(self, screen, text, kind):
		self.shown.append((kind, text))


class TestDeleteMedias(unittest.TestCase):

	def setUp(self):
		self.folder = tempfile.mkdtemp() + "/"
		self.addCleanup(shutil.rmtree, self.folder)
		self.asked = []

		def translate(text):
			self.asked.append(text)
			return "<" + text + ">"

		scope = {"printl": lambda *args, **kwargs: None, "_": translate, "MessageBox": _MessageBox, "os": os}
		view = type("DP_View", (object,), {"deleteMedias": _method(VIEW, "DP_View", "deleteMedias", scope)})()
		view.session = _Session()
		view.mediaPath, view.image_prefix = self.folder, "home"
		view.whatPoster = view.whatBackdrop = None
		self.view = view

	def file(self, name):
		with open(self.folder + name, "wb") as handle:
			handle.write(b"picture")
		return self.folder + name

	def row(self):
		self.view.whatPoster = self.file("home_7_poster.jpg")
		self.view.whatBackdrop = self.file("home_7_backdrop.jpg")

	def test_the_two_pictures_of_the_row_go_and_no_other(self):
		self.row()
		self.file("home_8_poster.jpg")

		self.view.deleteMedias()

		self.assertEqual(os.listdir(self.folder), ["home_8_poster.jpg"])
		self.assertEqual(self.view.session.shown, [("info", "\n<Successfully removed images!>")])

	def test_the_text_is_one_the_catalogue_can_have(self):
		self.row()
		self.view.deleteMedias()
		self.assertEqual(self.asked, ["Successfully removed images!"])

	def test_a_title_without_a_backdrop(self):
		self.row()
		os.remove(self.view.whatBackdrop)

		self.view.deleteMedias()

		self.assertEqual(os.listdir(self.folder), [])
		self.assertEqual(self.view.session.shown, [("info", "\n<Successfully removed images!>")])

	def test_a_second_press_has_nothing_to_remove(self):
		self.row()
		self.view.deleteMedias()
		self.view.deleteMedias()
		self.assertEqual(self.view.session.shown[1:], [("info", "\n<There are no images to remove.>")])

	def test_before_any_row_has_named_its_pictures(self):
		self.view.deleteMedias()
		self.assertEqual(self.view.session.shown, [("info", "\n<There are no images to remove.>")])

	def test_a_folder_row_keeps_the_picture_of_the_skin_and_the_backdrop_of_the_row_before(self):
		self.row()
		self.view.whatPoster = self.file("folder-fs8.png")

		self.view.deleteMedias()

		self.assertEqual(sorted(os.listdir(self.folder)), ["folder-fs8.png", "home_7_backdrop.jpg", "home_7_poster.jpg"])
		self.assertEqual(self.view.session.shown, [("info", "\n<There are no images to remove.>")])

	def test_a_file_that_cannot_be_removed_is_said_and_the_other_one_goes(self):
		self.row()
		os.remove(self.view.whatPoster)
		os.mkdir(self.view.whatPoster)  # os.remove() refuses a folder on every system

		self.view.deleteMedias()

		self.assertEqual(os.listdir(self.folder), ["home_7_poster.jpg"])
		(kind, text), = self.view.session.shown
		self.assertEqual(kind, "error")
		self.assertIn("Could not remove the images:", text)
		self.assertIn("home_7_poster.jpg", text)


class _PicturesCase(unittest.TestCase):

	def setUp(self):
		self.entries = helpers.get_config().plugins.dreamplex.Entries
		before = list(self.entries)
		self.addCleanup(lambda: self.entries.__setitem__(slice(None), before))
		del self.entries[:]

	def entry(self, name, host="192.0.2.10", port=32400, **values):
		return helpers.make_server_config(name=name, host=host, port=port, **values)  # adds itself to the list

	def library(self, entry):
		return plex_library.PlexLibrary(session=None, serverConfig=entry)

	def prefix(self, entry):
		"""That of a title of the server the entry is set to."""
		library = self.library(entry)
		return library.getImagePrefix(library.g_currentServer)


class TestTwoEntries(_PicturesCase):

	def setUp(self):
		_PicturesCase.setUp(self)
		self.resolves = {"plex.example.com": "192.0.2.10", "a.example.com": "192.0.2.10", "b.example.com": "192.0.2.11"}
		self.addCleanup(setattr, plex_library, "socket", plex_library.socket)
		plex_library.socket = type("socket", (object,), {"gethostbyname": staticmethod(self.resolves.get)})

	def test_the_only_entry_with_its_name_keeps_the_files_it_has(self):
		entry = self.entry("Living Room", "192.0.2.10")
		self.entry("Other", "192.0.2.11")
		self.assertEqual(len(self.entries), 2)
		self.assertEqual(self.prefix(entry), "living room")

	def test_whatever_its_port_and_the_way_it_is_reached(self):
		by_ip = self.entry("Plex", port=32401)
		by_name = self.entry("Other", port=443, dns="plex.example.com", connectionType="1")
		self.assertEqual((self.prefix(by_ip), self.prefix(by_name)), ("plex", "other"))

	def test_two_servers_with_the_same_name_do_not_share_files(self):
		one, two = self.entry("PlexServer", "192.0.2.10"), self.entry("plexserver", "192.0.2.11")
		self.assertNotEqual(self.prefix(one), self.prefix(two))
		for entry in (one, two):
			self.assertTrue(self.prefix(entry).startswith("plexserver-"))
			self.assertEqual(self.prefix(entry), self.prefix(entry))
			self.assertNotIn(":", self.prefix(entry))  # it is the name of a file

	def test_two_servers_behind_one_address_have_different_ports(self):
		one, two = self.entry("Plex", port=32400), self.entry("Plex", port=32401)
		self.assertNotEqual(self.prefix(one), self.prefix(two))

	def test_the_address_of_an_entry_by_name_is_its_name(self):
		"""And not what the name resolves to, which changes at home."""
		one = self.entry("Plex", dns="a.example.com", connectionType="1")
		two = self.entry("Plex", dns="b.example.com", connectionType="1")
		self.assertEqual(self.library(one).g_currentServer, "192.0.2.10:32400")
		before = self.prefix(one)
		self.assertNotEqual(before, self.prefix(two))
		self.resolves["a.example.com"] = "192.0.2.12"
		self.assertEqual(self.library(one).g_currentServer, "192.0.2.12:32400")
		self.assertEqual(self.prefix(one), before)

	def test_two_entries_of_one_server_share_theirs_as_before(self):
		one, two = self.entry("Plex", playbackType="0"), self.entry("Plex", playbackType="1")
		self.assertEqual((self.prefix(one), self.prefix(two)), ("plex", "plex"))


class _AccountCase(_PicturesCase):

	HOME, FRIEND = "192.0.2.10:32400", "198.51.100.7:32400"
	ALL = ((HOME, "machine-home"), (FRIEND, "machine-friend"))

	def setUp(self):
		_PicturesCase.setUp(self)
		self.addCleanup(setattr, plex_library, "HTTPSConnection", plex_library.HTTPSConnection)
		plex_library.HTTPSConnection = self.plextv = PlexTv()
		config = helpers.get_config().plugins.dreamplex
		for option, value in ((config.summerizeServers, False), (config.useCache, False)):
			self.addCleanup(setattr, option, "value", option.value)
			option.value = value

	def account(self, name="Plex", token="token", servers=ALL):
		"""An entry of plex.tv, and the servers its account has."""
		self.announces(servers, token)
		return self.entry(name, connectionType="2", myplexUsername="someone", myplexPassword="made up", myplexToken=token)

	def announces(self, servers, token="token"):
		sections = ""
		for number, (address, machine) in enumerate(servers):
			host, port = address.split(":")
			sections += '<Directory serverName="%s" address="%s" port="%s" accessToken="made-up" serverVersion="1.40.0.1" title="Films" type="movie" key="%d" path="/library/sections/%d" uuid="%d"%s/>' % (
				host, host, port, number, number, number, ' machineIdentifier="%s"' % machine if machine else "")
		self.plextv.answers[("/pms/system/library/sections", token)] = "<MediaContainer>%s</MediaContainer>" % sections

	def entered(self, entry):
		"""The library of an entry whose sections are on the screen."""
		library = self.library(entry)
		self.assertTrue(library.getAllSections())
		return library


class TestTheServersOfAnAccount(_AccountCase):

	def test_two_servers_do_not_share_files(self):
		library = self.entered(self.account())
		home, friend = library.getImagePrefix(self.HOME), library.getImagePrefix(self.FRIEND)
		self.assertNotEqual(home, friend)
		self.assertTrue(home.startswith("plex-") and friend.startswith("plex-"))

	def test_one_server_keeps_the_files_it_has(self):
		library = self.entered(self.account(servers=self.ALL[:1]))
		self.assertEqual(library.getImagePrefix(self.HOME), "plex")

	def test_two_sections_of_one_server_are_one_server(self):
		library = self.entered(self.account(servers=self.ALL[:1] * 2))
		self.assertEqual(library.getImagePrefix(self.HOME), "plex")

	def test_with_the_servers_in_a_menu_of_their_own(self):
		"""The sections of one of them are listed then, and no others."""
		helpers.get_config().plugins.dreamplex.summerizeServers.value = True
		library = self.library(self.account())
		self.assertEqual(len(library.getAllSections(serverFilterActive="198.51.100.7")), 1)
		self.assertNotEqual(library.getImagePrefix(self.HOME), library.getImagePrefix(self.FRIEND))

	def test_another_address_of_the_same_server_finds_its_files(self):
		entry = self.account()
		before = self.entered(entry).getImagePrefix(self.FRIEND)
		self.announces((self.ALL[0], ("203.0.113.9:32400", "machine-friend")))
		self.assertEqual(self.entered(entry).getImagePrefix("203.0.113.9:32400"), before)

	def test_plex_tv_does_not_say_which_server_it_is(self):
		library = self.entered(self.account(servers=((self.HOME, None), (self.FRIEND, None))))
		self.assertNotEqual(library.getImagePrefix(self.HOME), library.getImagePrefix(self.FRIEND))

	def test_a_library_made_later_for_the_same_entry_says_the_same(self):
		"""The settings of a server make one, and the player asks the last one."""
		entry = self.account()
		said = self.entered(entry).getImagePrefix(self.HOME)
		self.assertNotEqual(said, "plex")
		self.assertEqual(self.library(entry).getImagePrefix(self.HOME), said)

	def test_the_servers_of_one_account_are_not_those_of_another(self):
		one = self.account("One", "token-1", self.ALL[:1])
		two = self.account("Two", "token-2", self.ALL[1:])
		self.assertEqual((self.entered(one).getImagePrefix(self.HOME), self.entered(two).getImagePrefix(self.FRIEND)), ("one", "two"))

	def test_an_entry_that_was_an_account_and_is_an_address_now(self):
		entry = self.account()
		self.entered(entry)
		entry.connectionType.value = "0"
		self.assertEqual(self.prefix(entry), "plex")

	def test_two_accounts_with_the_same_name_do_not_share_files(self):
		one = self.account("Plex", "token-1", self.ALL[:1])
		two = self.account("Plex", "token-2", self.ALL[1:])
		self.assertNotEqual(self.entered(one).getImagePrefix(self.HOME), self.entered(two).getImagePrefix(self.FRIEND))

	def test_nor_an_account_and_an_address(self):
		account, address = self.account(servers=self.ALL[1:]), self.entry("Plex")
		self.assertNotEqual(self.entered(account).getImagePrefix(self.FRIEND), self.prefix(address))


class TestWhoAsks(_AccountCase):
	"""The list, the player and the syncer look for the same file."""

	def names(self, server):
		"""(list, player, syncer): the file each one has for title 1001."""
		scope = {"printl": lambda *args, **kwargs: None, "os": os, "config": helpers.get_config(), "fileExists": lambda path: True}
		view = type("DP_View", (object,), {"getPictureInformationToLoad": _method(VIEW, "DP_View", "getPictureInformationToLoad", scope)})()
		view.usePicCache, view.mediaPath, view.plexInstance = True, "/media/", self.plex
		view.details = {"server": server, "ratingKey": "1001"}
		view.pname = view.bname = "1001"
		view.poster_postfix = view.backdrop_postfix = "_poster_195x268_v2.jpg"
		view.currentViewType = view.currentViewMode = ""
		view.getPictureInformationToLoad()

		scope["Singleton"] = lambda: type("Singleton", (object,), {"getPlexInstance": lambda singleton: self.plex})()
		player = type("DP_Player", (object,), {"buildPosterData": _method(PLAYER, "DP_Player", "buildPosterData", scope)})()
		player.width, player.height, player.isShow = "195", "268", False
		player.media_id, player.server = "1001", server
		player.buildPosterData()

		asked = []
		syncer = BackgroundMediaSyncer.__new__(BackgroundMediaSyncer)
		syncer.plexInstance, syncer.cancel = self.plex, False
		syncer.messages = syncer.progress = type("Messages", (object,), {"push": lambda queue, message: None})()
		syncer.messagePump = syncer.progressPump = type("Pump", (object,), {"send": lambda pump, value: None})()
		syncer.backdropVariants, syncer.posterVariants = [], [("268", "195", "_poster_195x268_v2.jpg")]
		syncer.downloadMedia = lambda url, location, width, height: asked.append(location)
		syncer.decreaseQueueCount = lambda myType: None
		for name in ("movie", "show", "season", "episode", "artist", "album"):
			setattr(syncer, name + "Count", 0)
		syncer.syncThrougMediaLibrary([("title", {"ratingKey": "1001", "title": "x", "server": server, "thumb": "http://192.0.2.1/thumb"})], myType="Movie")
		return view.whatPoster, player.whatPoster, asked[0]

	def setUp(self):
		_AccountCase.setUp(self)
		folder = helpers.get_config().plugins.dreamplex.mediafolderpath
		self.addCleanup(setattr, folder, "value", folder.value)
		folder.value = "/media/"
		self.plex = self.entered(self.account())

	def test_the_same_name_from_all_three(self):
		home, friend = self.names(self.HOME), self.names(self.FRIEND)
		self.assertEqual((len(set(home)), len(set(friend))), (1, 1))
		self.assertNotEqual(home[0], friend[0])
		self.assertTrue(home[0].startswith("/media/plex-") and home[0].endswith("_1001_poster_195x268_v2.jpg"), home[0])


if __name__ == "__main__":
	unittest.main()
