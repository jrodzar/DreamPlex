# -*- coding: utf-8 -*-
"""An answer that comes back once its screen is closed is dropped.

What a screen asks the server runs in a thread, and EXIT works meanwhile. When
enigma2 closes a screen it takes its session away, destroys its elements and
empties its __dict__ (Screen.doClose()). An answer that came after that found
a screen with nothing in it, and in the lists and in the player it ended in an
exception. The player's had by then told the library which version of the title
to play, and the library is shared with the next title.

The menu of a server, its settings and the Home users already dropped it, each
with a check of its own. They are here so that they go on doing so.

Found and fixed first in DreamFin, which shares these screens.
"""
from __future__ import absolute_import

import ast
import os
import unittest

try:
	from tests import helpers
	from tests.test_main_menu_autostart import _class_node, _compile_methods
	from tests.test_robustness import QueueingReactor
except ImportError:  # direct invocation from the tests directory
	import helpers
	from test_main_menu_autostart import _class_node, _compile_methods
	from test_robustness import QueueingReactor

helpers.setup_environment()

import src.__common__ as common

SRC = os.path.join(helpers.REPO_ROOT, "src")


def close(screen):
	"""What Screen.doClose() leaves of a screen."""
	del screen.session
	for name in list(screen):
		del screen[name]
	screen.__dict__.clear()


class _Value(object):
	def __init__(self, value):
		self.value = value


class _Config(object):
	class plugins(object):
		class dreamplex(object):
			summerizeSections = _Value(True)


class _Plugin(object):
	MENU_MOVIES, MENU_TVSHOWS, MENU_MUSIC, MENU_FILTER, MENU_SERVERFILTER = range(5)


class _MessageBox(object):
	TYPE_INFO = 1


class _Plex(object):
	"""The library: every screen has the same one, so what a screen leaves in
	it is there for the next."""

	http, g_host = "http", "test"

	def __init__(self):
		self.answer = None
		self.versions = []

	def _answered(self, *args, **kwargs):
		if isinstance(self.answer, Exception):
			raise self.answer
		return self.answer

	getSectionTypes = getAllSections = getSectionFilter = getHomeUsersFromPlex = _answered
	getMediaOptionsToPlay = playLibraryMedia = doRequest = _answered

	def _nothing(self, *args, **kwargs):
		pass

	signIn = setPlaybackType = _nothing

	def setSelectedVersion(self, version):
		self.versions.append(version)

	def getLastErrorMessage(self):
		return "no answer"

	def getLastResponse(self):
		return "no answer"

	def mediaType(self, entry, server):
		return "http://test/" + entry["key"]


class _Session(object):
	def __init__(self):
		self.done = []

	def open(self, screen, text, *args, **kwargs):
		self.done.append(text)


class _Widget(object):
	"""A label or a list: it keeps what it is given."""

	current = ("A film", {"ratingKey": "1", "server": "test", "tagType": "Video"})

	def __init__(self):
		self.list = []

	def setText(self, text):
		pass

	setIndex = setText

	def setList(self, entries):
		self.list = entries

	def getCurrent(self):
		return self.current


class _Screen(dict):
	"""What the image and the skin give a screen; the methods are the real ones."""

	def __init__(self, plex):
		dict.__init__(self, [(name, _Widget()) for name in ("menu", "total", "listview", "mediaTitle", "help", "btn_greenText")])
		self.session = _Session()
		self.did = self.session.done
		self.plexInstance = plex
		# the menu of a server
		self.currentMenuDataDict, self.currentIndexDict = {}, {}
		self.g_serverConfig = type("Entry", (object,), {"myplexHomeUsers": _Value(False)})
		# a list
		self.serverConfig = type("Entry", (object,), {"loadExtraData": _Value("1")})
		self.deleteUrl = "http://test/1"
		# the player
		self.listViewList, self.currentIndex, self.playerData = [_Widget.current], 0, {}
		self.playbackMode = "0"
		# the Home users
		self.username = "me"

	def _nothing(self, *args, **kwargs):
		pass

	startBusy = stopBusy = getBusyWidget = setTitle = refreshMenu = setPoster = _nothing

	def close(self, *args):
		self.did.append("close")

	def loadLibrary(self, entryData, forceUpdate):
		return self.plexInstance._answered()

	def getViewListData(self):
		self.did.append("reload")


FAILED = RuntimeError("no answer")
NOTHING = (None, FAILED)
VERSION = ("key", "file", None, None, None, None, None, "v1")  # one way to play a title


class TestAnAnswerForAClosedScreen(unittest.TestCase):

	def setUp(self):
		self.addCleanup(setattr, common, "reactor", common.reactor)
		self.plex = _Plex()
		singleton = type("Singleton", (object,), {"getPlexInstance": lambda _self: self.plex})
		self.namespace = {"printl": lambda *args, **kwargs: None, "_": lambda text: text,
			"config": _Config, "Plugin": _Plugin, "MessageBox": _MessageBox, "Singleton": singleton,
			"runInThread": common.runInThread, "buildMediaChoiceName": str}

	def screenOf(self, fileName, className):
		path = os.path.join(SRC, fileName)
		node = _class_node(path, className)
		body = {}
		for statement in node.body:
			if isinstance(statement, ast.Assign):
				try:
					value = ast.literal_eval(statement.value)
				except ValueError:
					continue
				for target in statement.targets:
					body[target.id] = value
		for name, method in _compile_methods(path, node, self.namespace).items():
			# what _Screen stands in for stays stood in for
			if name != "__init__" and name not in _Screen.__dict__:
				body[name] = method
		return type(className, (_Screen,), body)(self.plex)

	def late(self, screen, ask, answer, closed):
		"""Ask, close the screen or not, and only then let the answer in."""
		reactor = common.reactor = QueueingReactor()
		self.plex.answer = answer
		ask(screen)
		self.assertTrue(reactor.handedOver.wait(10), "nothing was asked")
		did = screen.did
		if closed:
			close(screen)
		reactor.runPending()
		return did

	def check(self, fileName, className, ask, answers=NOTHING):
		for answer in answers:
			# with the screen still there the same answer does do something
			screen = self.screenOf(fileName, className)
			self.assertNotEqual(self.late(screen, ask, answer, closed=False) + screen["menu"].list, [])
			screen = self.screenOf(fileName, className)
			self.assertEqual(self.late(screen, ask, answer, closed=True), [])
			self.assertEqual((screen.__dict__, dict(screen)), ({}, {}))

	def test_a_list(self):
		self.check("DP_View.py", "DP_View", lambda screen: screen._load())

	def test_the_extras_of_a_title(self):
		self.check("DP_View.py", "DP_View", lambda screen: screen.onKeyVideo(), NOTHING + ((0, [], "test"),))

	def test_a_title_deleted(self):
		self.check("DP_View.py", "DP_View", lambda screen: screen.executeLibraryDelete(True))

	def test_the_versions_of_a_title(self):
		self.check("DP_Player.py", "DP_Player", lambda screen: screen.playMedia())

	def test_the_version_to_play_is_not_left_for_the_next_title(self):
		for closed, versions, asked in ((True, [], []), (False, ["v1"], ["http://test/key"])):
			del self.plex.versions[:]
			screen = self.screenOf("DP_Player.py", "DP_Player")
			screen.buildPlayerData = screen.did.append  # the next request: not this test's
			try:
				did = self.late(screen, lambda screen: screen.playMedia(), (1, [VERSION], "test"), closed)
			except AttributeError:
				did = "an exception"
			self.assertEqual((self.plex.versions, did), (versions, asked))

	def test_the_data_to_play_it(self):
		self.check("DP_Player.py", "DP_Player", lambda screen: screen.buildPlayerData("http://test/1"))

	def test_the_menu_of_a_server(self):
		for ask in (lambda screen: screen.getServerData(), lambda screen: screen.getServerData("movies"),
				lambda screen: screen.getFilterData({})):
			self.check("DP_ServerMenu.py", "DPS_ServerMenu", ask, NOTHING + ([("Films", 1)],))

	def test_a_switch_of_home_user(self):
		def ask(screen):
			screen.currentHomeUserId, screen.currentHomeUserPin = "1", ""
			screen.switchUser()
		self.plex.switchHomeUser = self.plex._answered
		self.check("DP_ServerMenu.py", "DPS_ServerMenu", ask, (False, FAILED))

	def test_the_settings_of_a_server(self):
		self.check("DP_Server.py", "DPS_ServerConfig",
			lambda screen: screen.ask(self.plex._answered, lambda result, error, did=screen.did: did.append("asked")))

	def test_a_new_home_user(self):
		self.check("DP_Users.py", "DPS_Users", lambda screen: screen.setPinCallback("1"), (False, FAILED))


class TestWhoAsks(unittest.TestCase):

	def test_a_screen_is_closed_when_the_image_took_its_session_away(self):
		from Screens.Screen import Screen

		class _Closed(Screen, dict):
			pass

		screen = _Closed(_Session())
		self.assertIs(common.isScreenClosed(screen), False)
		close(screen)
		self.assertIs(common.isScreenClosed(screen), True)

	def test_without_a_screen_the_answer_always_comes(self):
		"""The reports to the server, and what else belongs to no screen."""
		for reactor in (None, QueueingReactor()):
			self.addCleanup(setattr, common, "reactor", common.reactor)
			common.reactor = reactor
			got = []
			common.runInThread(lambda: 42, lambda result, error: got.append((result, error)))
			if reactor is not None:
				self.assertTrue(reactor.handedOver.wait(10))
				reactor.runPending()
			self.assertEqual(got, [(42, None)])

	def test_every_request_of_a_screen_names_it(self):
		"""runInThread() can only drop an answer if it knows the screen."""
		asked = []
		for fileName in sorted(os.listdir(SRC)):
			if not fileName.endswith(".py") or fileName == "__common__.py":
				continue
			with open(os.path.join(SRC, fileName), "rb") as handle:
				tree = ast.parse(handle.read(), filename=fileName)
			for node in ast.walk(tree):
				if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "runInThread":
					named = [keyword.value for keyword in node.keywords if keyword.arg == "screen"]
					asked.append(("%s:%d" % (fileName, node.lineno), [getattr(value, "id", None) for value in named]))
		self.assertGreater(len(asked), 10)
		self.assertEqual([where for where, named in asked if named != ["self"]], [])

	def test_no_screen_that_asks_has_a_session_of_its_class(self):
		"""It would never look closed; and one set to None, never open."""
		for fileName in sorted(os.listdir(SRC)):
			if not fileName.endswith(".py") or fileName == "__common__.py":
				continue
			with open(os.path.join(SRC, fileName), "rb") as handle:
				tree = ast.parse(handle.read(), filename=fileName)
			for node in [node for node in tree.body if isinstance(node, ast.ClassDef)]:
				asks = [call for call in ast.walk(node) if isinstance(call, ast.Call) and getattr(call.func, "id", None) == "runInThread"]
				names = [target.id for line in node.body if isinstance(line, ast.Assign) for target in line.targets if isinstance(target, ast.Name)]
				self.assertFalse(asks and "session" in names, "%s of %s" % (node.name, fileName))


if __name__ == "__main__":
	unittest.main()
