# -*- coding: utf-8 -*-
"""Switching to another Plex Home user is done whole or not at all.

The switch takes two requests to plex.tv: one for the token of the new user,
and one, made with it, for the token that user has on this server. Both were
made on the main loop, and the code took the answers for granted: a plex.tv
out of reach froze the screen for up to 8 seconds per attempt, two attempts,
and then ended in an exception. When the second request found nothing there
was a message, but the library had already become the new user.

Read in the code on 2026-12-19; not seen on a receiver.
"""
from __future__ import absolute_import

import unittest

try:
	from tests import helpers
except ImportError:  # direct invocation from the tests directory
	import helpers

helpers.setup_environment()

import src.DP_PlexLibrary as library
import src.DP_ServerMenu as server_menu

SWITCH, SERVERS = "/api/home/users/%s/switch?pin=", "/pms/servers"
USER = '<user id="%s" title="%s" authenticationToken="plextv-%s"/>'
# made up: what plex.tv answers to a pin it does not take was not captured
NO_USER = '<errors><error code="1041">Invalid PIN</error></errors>'
MY_SERVER = '<MediaContainer><Server localAddresses="%s" accessToken="%s"/></MediaContainer>'


class _PlexTv(object):
	"""plex.tv, as far as HTTPSConnection goes. What it has no answer for
	cannot be reached."""

	def __init__(self):
		self.answers, self.asked = {}, []

	def __call__(self, *args, **kwargs):
		return _Connection(self)


class _Connection(object):

	def __init__(self, plextv):
		self.plextv = plextv

	def request(self, url, method, headers):
		self.answer = self.plextv.answers.get((url, headers["X-Plex-Token"]))
		self.plextv.asked.append((method, url, headers["X-Plex-Token"]))
		if self.answer is None:
			raise library.socket.error("timed out")

	def getresponse(self):
		return self

	def read(self):
		return self.answer.encode("utf-8")

	def close(self):
		pass


class _Label(object):
	text = "Owner"

	def setText(self, text):
		self.text = text


class _Session(object):

	def __init__(self):
		self.messages = []

	def open(self, screen, text, *args):
		assert screen is server_menu.MessageBox, screen
		self.messages.append(text)


class _Menu(server_menu.DPS_ServerMenu):
	"""The real server menu, without the __init__ of the image's screen."""

	def __init__(self, plex):
		self.session, self.label, self.busy = _Session(), _Label(), 0
		self.plexInstance, self.g_serverConfig = plex, plex.g_serverConfig

	def __getitem__(self, name):
		assert name == "text_HomeUser", name
		return self.label

	def startBusy(self):
		self.busy = True

	def stopBusy(self):
		self.busy = False

	def pick(self, user):  # one without a pin, so nothing is asked
		self.displayOptionsMenuCallback(("user" + user, "", "saved token", True, user))


class TestTheSwitch(unittest.TestCase):

	def setUp(self):
		for module, name in ((library, "HTTPSConnection"), (server_menu, "runInThread")):
			self.addCleanup(setattr, module, name, getattr(module, name))
		self.threads = []
		server_menu.runInThread = lambda work, onDone: self.threads.append((work, onDone))
		library.HTTPSConnection = self.plextv = _PlexTv()

		self.plex = helpers.make_plex_instance(myplexToken="owner", myplexHomeUsers=True)
		self.plex.setAccessTokenHeader(self.plex.g_currentServer, "owner here")
		self.menu = _Menu(self.plex)
		self.before = self.state()

	def knows(self, user):
		"""plex.tv lets the owner switch to this user."""
		self.plextv.answers[(SWITCH % user, "owner")] = USER % (user, "user" + user, user)

	def may_use(self, user, address="127.0.0.1"):
		"""... who has a server at this address."""
		self.plextv.answers[(SERVERS, "plextv-" + user)] = MY_SERVER % (address, "local-" + user)

	def answer(self, position=0):
		"""The thread ends, and what it found reaches the main loop."""
		work, onDone = self.threads.pop(position)
		try:
			result, error = work(), None
		except Exception as e:
			result, error = None, e
		onDone(result, error)

	def state(self):
		config = self.plex.g_serverConfig
		return (self.menu.label.text, self.plex.serverConfig_myplexToken,
			self.plex.g_myplex_accessTokenDict[self.plex.g_currentServer]["rawToken"],
			config.myplexCurrentHomeUser.value, config.myplexCurrentHomeUserAccessToken.value, config.myplexCurrentHomeUserId.value)

	def stays(self, expected):
		"""The user is the one there was, all of it, and a message says why."""
		self.answer()
		self.assertEqual(self.state(), self.before)
		self.assertEqual([expected in text for text in self.menu.session.messages], [True], self.menu.session.messages)
		self.assertFalse(self.menu.busy)

	def test_it_becomes_the_new_user(self):
		self.knows("42")
		self.may_use("42")
		self.menu.pick("42")
		self.answer()
		self.assertEqual(self.state(), ("user42", "plextv-42", "local-42", "user42", "local-42", "42"))
		self.assertEqual(self.plextv.asked, [("POST", SWITCH % "42", "owner"), ("GET", SERVERS, "plextv-42")])
		self.assertEqual(self.menu.session.messages, [])
		self.assertFalse(self.menu.busy)

	def test_plex_tv_out_of_reach(self):
		self.menu.pick("42")
		self.stays("timed out")

	def test_plex_tv_out_of_reach_halfway(self):
		self.knows("42")
		self.menu.pick("42")
		self.stays("No accessToken")

	def test_an_answer_without_a_user(self):
		self.plextv.answers[(SWITCH % "42", "owner")] = NO_USER
		self.menu.pick("42")
		self.stays("No accessToken")

	def test_a_user_without_this_server(self):
		self.knows("42")
		self.may_use("42", address="192.0.2.7")
		self.menu.pick("42")
		self.stays("No accessToken")

	def test_nothing_is_asked_on_the_main_loop(self):
		self.menu.pick("42")
		self.assertEqual((self.plextv.asked, len(self.threads), self.menu.busy), ([], 1, True))

	def test_a_screen_closed_meanwhile_is_left_alone(self):
		for reachable in (False, True):
			if reachable:
				self.knows("42")
				self.may_use("42")
			menu = _Menu(self.plex)
			menu.pick("42")
			messages = menu.session.messages
			menu.__dict__.clear()  # Screen.doClose() of the images, 6.4 to 8.0
			self.answer()
			self.assertEqual((self.state(), messages), (self.before, []))

	def test_the_last_one_picked_counts_whichever_answers_first(self):
		for user in ("42", "43"):
			self.knows(user)
			self.may_use(user)
		for order in ((0, 0), (1, 0)):
			self.menu.pick("42")
			self.menu.pick("43")
			for position in order:
				self.answer(position)
			self.assertEqual(self.state()[:3], ("user43", "plextv-43", "local-43"))
			self.assertFalse(self.menu.busy)
			self.plex.serverConfig_myplexToken = "owner"


class TestTheLocalToken(unittest.TestCase):
	"""The settings of a server ask for it too, on the yellow key."""

	def test_plex_tv_out_of_reach_is_no_token(self):
		self.addCleanup(setattr, library, "HTTPSConnection", library.HTTPSConnection)
		library.HTTPSConnection = _PlexTv()
		plex = helpers.make_plex_instance(myplexToken="owner")
		self.assertIs(plex.getPlexUserTokenForLocalServerAuthentication("127.0.0.1"), False)


if __name__ == "__main__":
	unittest.main()
