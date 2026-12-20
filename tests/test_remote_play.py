# -*- coding: utf-8 -*-
"""A title sent from a phone plays, or the television says why it does not.

For a server of plex.tv, the token of that server is asked from plex.tv each
time. With plex.tv out of reach the code went on with no answer in its hands
and ended in an exception, which the HTTP thread swallows: nothing played and
nothing was said, and the phone had been told that all was well.

Going on without the token is not enough either. A server that wants one sends
no titles, and the player would be opened with an empty list, which ends in an
IndexError on the main loop.

Read in the code on 2026-12-19; not seen on a receiver.
"""
from __future__ import absolute_import

import ast
import os
import unittest

try:
	from tests import helpers, plexmock
	from tests.plextvmock import PlexTv
except ImportError:  # direct invocation from the tests directory
	import helpers
	import plexmock
	from plextvmock import PlexTv

helpers.setup_environment()

import src.DP_PlexLibrary as library
import src.DPH_RemoteHandler as remote
from src.DPH_Singleton import Singleton

KEY = "/library/metadata/7"
VIDEO = '<MediaContainer size="1"><Video ratingKey="7" key="%s" type="movie" title="A film"><Media id="1"><Part id="2" key="/library/parts/2/file.mkv" file="/film.mkv"/></Media></Video></MediaContainer>' % KEY
SERVERS = '<MediaContainer><Server machineIdentifier="other" accessToken="not this"/><Server machineIdentifier="home" accessToken="for home"/></MediaContainer>'


class _Closed(object):

	def close(self):
		pass


class _Remote(remote.RemoteHandler):
	"""The real handler, without the socket it is made with."""

	def __init__(self, mock):
		self.path = "/player/playback/playMedia?key=%s&address=%s&port=%s&machineIdentifier=home" % (KEY, mock.host, mock.port)
		self.headers, self.client_address, self.wfile = {}, ("127.0.0.1", 0), _Closed()
		self.commands = []
		self.playerCallback = self.commands.append

	def response(self, body, headers={}, code=200):
		pass


class TestRemotePlayback(unittest.TestCase):

	def setUp(self):
		self.addCleanup(setattr, library, "HTTPSConnection", library.HTTPSConnection)
		library.HTTPSConnection = self.plextv = PlexTv()
		self.mock = plexmock.MockPMS().start()
		self.addCleanup(self.mock.stop)

		self.entries = helpers.get_config().plugins.dreamplex.Entries
		self.addCleanup(self.entries.__setitem__, slice(None), self.entries[:])
		del self.entries[:]

		# the library that the screens are using
		self.inUse = helpers.make_plex_instance()
		del self.entries[:]
		Singleton().getPlexInstance(self.inUse)

	def add(self, connectionType, **values):
		return helpers.make_server_config(connectionType=connectionType, machineIdentifier="home",
			host=self.mock.host, port=self.mock.port, **values)

	def play(self):
		"""What reaches the main loop, by the name of the command."""
		handler = _Remote(self.mock)
		handler.answer_request()
		return dict((data["command"], data) for data in handler.commands if data["command"] not in ("idle", "updateCommandId"))

	def tokens(self):
		return set(record["headers"].get("x-plex-token") for record in self.mock.requests)

	def plays(self, commands):
		self.assertEqual(list(commands), ["playMedia"])
		self.assertEqual([entry[1]["ratingKey"] for entry in commands["playMedia"]["listViewList"]], ["7"])
		self.assertIsNot(Singleton().getPlexInstance(), self.inUse)

	def says(self, commands, expected):
		self.assertEqual(list(commands), ["showError"])
		self.assertIn(expected, commands["showError"]["message"])
		self.assertIs(Singleton().getPlexInstance(), self.inUse)

	def test_with_the_token_of_that_server(self):
		self.mock.add_xml(KEY, VIDEO)
		self.plextv.answers[("/pms/servers", "token")] = SERVERS
		self.add("2", myplexToken="token")
		self.plays(self.play())
		self.assertEqual(self.tokens(), set(["for home"]))

	def test_plex_tv_out_of_reach_and_the_server_wants_a_token(self):
		self.mock.add_error(KEY, 401)
		self.add("2", myplexToken="token")
		self.says(self.play(), "timed out")

	def test_plex_tv_out_of_reach_and_the_server_does_not(self):
		self.mock.add_xml(KEY, VIDEO)
		self.add("2", myplexToken="token")
		self.plays(self.play())
		self.assertEqual(self.tokens(), set([None]))

	def test_plex_tv_out_of_reach_and_a_token_that_we_have(self):
		# the libraries of plex.tv share one table of tokens, by address. The
		# one that a screen got for this server is used, and is still there
		for answers in (True, False):
			if not answers:
				self.mock.add_error(KEY, 401)
			else:
				self.mock.add_xml(KEY, VIDEO)
			del self.entries[:]
			self.add("2", myplexToken="token")
			self.inUse = library.PlexLibrary(None, self.entries[0])
			Singleton().getPlexInstance(self.inUse)
			address = "%s:%s" % (self.mock.host, self.mock.port)
			self.inUse.setAccessTokenHeader(address, "browsing")
			self.addCleanup(library.PlexLibrary.g_myplex_accessTokenDict.clear)
			commands = self.play()
			if answers:
				self.plays(commands)
			else:
				self.says(commands, "timed out")
			self.assertEqual(self.tokens(), set(["browsing"]))
			self.assertEqual(self.inUse.get_rawTokenForServer(address), "browsing")

	def test_the_account_can_not_sign_in_and_the_server_wants_a_token(self):
		self.mock.add_error(KEY, 401)
		self.add("0", localAuth=True, myplexUsername="someone", myplexPassword="made up")
		self.says(self.play(), "timed out")
		self.assertEqual([path for method, path, token in self.plextv.asked], ["/users/sign_in.xml"])

	def test_a_server_that_sends_nothing(self):
		self.mock.add_error(KEY, 401)
		self.add("0")
		self.says(self.play(), "401")

	def test_the_same_server_twice_and_one_of_them_plays(self):
		# by plex.tv and by its address, in either order
		self.mock.add_xml(KEY, VIDEO)
		self.plextv.answers[("/pms/servers", "token")] = "<MediaContainer/>"
		real = remote.PlexLibrary.getMixedContentFromSection
		self.addCleanup(setattr, remote.PlexLibrary, "getMixedContentFromSection", real)
		remote.PlexLibrary.getMixedContentFromSection = lambda plex, *args, **kwargs: (
			([], {}) if plex.serverConfig_connectionType == "2" else real(plex, *args, **kwargs))
		for order in ("20", "02"):
			del self.entries[:]
			for connectionType in order:
				self.add(connectionType, myplexToken="token")
			Singleton().getPlexInstance(self.inUse)
			self.plays(self.play())
			self.assertEqual(Singleton().getPlexInstance().serverConfig_connectionType, "0")

	def test_no_server_of_ours(self):
		self.add("0").machineIdentifier.value = "another"
		self.assertEqual(self.play(), {})


class TestTheMessage(unittest.TestCase):
	"""plugin.py needs the player, which can not be imported offline: its real
	gotThreadMsg() is compiled out of the source."""

	def test_the_main_loop_shows_it(self):
		path = os.path.join(helpers.REPO_ROOT, "src", "plugin.py")
		with open(path, "rb") as handle:
			tree = ast.parse(handle.read(), filename=path)
		module = ast.parse("")
		module.body = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "gotThreadMsg"]
		self.assertEqual(len(module.body), 1)

		shown = []

		class MessageBox(object):
			TYPE_INFO = 1

		class Notifications(object):
			AddNotification = staticmethod(lambda screen, text, **kwargs: shown.append((screen, text)))

		class globalvars(object):
			lastKey = "what was played before"

			class HttpDeamonThread(object):
				class PlayerData(object):
					pop = staticmethod(lambda: ({"command": "showError", "message": "why"},))

		scope = {"globalvars": globalvars, "inStandby": None, "MessageBox": MessageBox, "Notifications": Notifications}
		exec(compile(module, path, "exec"), scope)
		scope["gotThreadMsg"](None)

		self.assertEqual(shown, [(MessageBox, "why")])
		# or the same title, sent again, would be dropped as a repetition
		self.assertEqual(globalvars.lastKey, "what was played before")


if __name__ == "__main__":
	unittest.main()
