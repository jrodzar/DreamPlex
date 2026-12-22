# -*- coding: utf-8 -*-
"""Signing in to plex.tv never happens on the main loop.

A server with the user and the password of a plex.tv account and no token yet
signs in by itself. The library did it while it was being made, which is on the
main loop: with plex.tv out of reach, opening such a server left the box
standing still for 20 seconds or more. Now the first request does it, and those
leave on a thread.

The screens that wait are driven here as well: what is asked, and when. The
settings of a server have their own tests, in test_server_save.py.

Read in the code and reproduced offline on 2026-12-20; not seen on a receiver.
"""
from __future__ import absolute_import

import unittest

try:
	from tests import helpers
	from tests.plexmock import MockPMS
	from tests.plextvmock import PlexTv
except ImportError:  # direct invocation from the tests directory
	import helpers
	from plexmock import MockPMS
	from plextvmock import PlexTv

helpers.setup_environment()

import src.DP_PlexLibrary as library
import src.DP_ServerMenu as server_menu

SIGN_IN, SECTIONS, USERS = "/users/sign_in.xml", "/pms/system/library/sections", "/api/home/users"
SIGNED_IN = ("POST", SIGN_IN, None)
ACCOUNT = '<user id="7" authenticationToken="token"/>'
# made up, like the user and the password
REFUSED = "<errors><error>Invalid email, username, or password.</error></errors>"
NO_TOKEN = "<errors><error>Invalid authentication token.</error></errors>"
MOVIES = '<MediaContainer><Directory title="Films" type="movie" key="1" uuid="u"/></MediaContainer>'
# plex.tv says which server a section is of, and the menu shows the servers
SERVER = MOVIES.replace("<Directory ", '<Directory serverName="Home" ')
AT_HOME = "/library/sections"


class _Case(unittest.TestCase):

	def setUp(self):
		for owner, name in ((library, "HTTPSConnection"), (library, "callOnMainLoop"), (server_menu, "runInThread")):
			self.addCleanup(setattr, owner, name, getattr(owner, name))
		library.HTTPSConnection = self.plextv = PlexTv()
		self.main_loop, self.threads = [], []
		library.callOnMainLoop = lambda function, *args: self.main_loop.append((function, args))
		server_menu.runInThread = lambda work, onDone, screen=None: self.threads.append((work, onDone))
		self.mock = MockPMS().start()
		self.addCleanup(self.mock.stop)
		self.mock.add_xml(AT_HOME, MOVIES)

	def library(self, connectionType="2", **values):
		values.setdefault("myplexPassword", "made up")
		self.plex = helpers.make_plex_instance(self.mock, showFilter=False, connectionType=connectionType, myplexUsername="someone", **values)
		self.settings = self.plex.g_serverConfig
		return self.plex

	def at_home(self, **values):
		return self.library("0", localAuth=True, **values)

	def plex_tv_lets_in(self):
		self.plextv.answers[(SIGN_IN, None)] = ACCOUNT
		self.plextv.answers[(SECTIONS, "token")] = SERVER
		self.plextv.answers[(USERS, "token")] = "<MediaContainer/>"

	def stored(self):
		return self.settings.myplexToken.value, self.settings.myplexTokenUsername.value, str(self.settings.myplexId.value)

	def run_main_loop(self):
		while self.main_loop:
			function, args = self.main_loop.pop(0)
			function(*args)

	def answer(self):
		"""The thread ends. What it left for the main loop is done in order."""
		work, onDone = self.threads.pop(0)
		try:
			result, error = work(), None
		except Exception as e:
			result, error = None, e
		self.main_loop.append((onDone, (result, error)))
		self.run_main_loop()

	def at_home_asked_with(self):
		return [record["headers"].get("x-plex-token") for record in self.mock.requests]


class TestTheLibrary(_Case):

	def test_making_one_asks_nothing(self):
		self.plex_tv_lets_in()
		for plex in (self.library(), self.at_home(), self.library("1", localAuth=True, dns="127.0.0.1")):
			self.assertEqual((self.plextv.asked, self.mock.requests), ([], []))
			self.assertFalse(plex.g_error)

	def test_the_first_request_to_plex_tv_signs_in(self):
		self.plex_tv_lets_in()
		self.assertTrue(self.library().getAllSections())
		self.plex.getHomeUsersFromPlex()
		self.assertEqual(self.plextv.asked, [SIGNED_IN, ("GET", SECTIONS, "token"), ("GET", USERS, "token")])

	def test_the_first_request_to_the_server_signs_in_and_goes_with_the_token(self):
		self.plex_tv_lets_in()
		self.assertTrue(self.at_home().getAllSections())
		self.plex.getAllSections()
		self.assertEqual((self.plextv.asked, self.at_home_asked_with()), ([SIGNED_IN], ["token"] * 2))
		self.assertEqual(self.plex.get_rawTokenForServer(self.plex.g_currentServer), "token")

	def test_with_a_token_there_is_nothing_to_sign_in_for(self):
		self.library(myplexToken="token").getHomeUsersFromPlex()
		self.at_home(myplexToken="token").getAllSections()
		self.assertNotIn(SIGNED_IN, self.plextv.asked)

	def test_a_server_without_an_account_never_does(self):
		self.library("0").getAllSections()
		self.assertEqual((self.plextv.asked, self.at_home_asked_with()), ([], [None]))

	def test_a_token_of_its_own_stays(self):
		# the manual one, the one of the yellow key, and the one of a Home user
		self.plex_tv_lets_in()
		for values in ({"accessToken": "own"}, {"myplexLocalToken": "own"}, {}):
			self.at_home(**values)
			if not values:
				self.plex.setAccessTokenHeader(self.plex.g_currentServer, "own")
			self.plex.getAllSections()
			self.assertEqual(self.plex.serverConfig_myplexToken, "token")
		self.assertEqual(self.at_home_asked_with(), ["own"] * 3)


class TestNobodyAnswers(_Case):

	def test_plex_tv_is_not_asked_for_more(self):
		# without a token there is nothing it could say, and each try is a wait
		self.assertEqual(self.library().getAllSections(), [])
		self.assertEqual(self.plextv.asked, [SIGNED_IN])
		self.assertIn("timed out", self.plex.getLastErrorMessage())

	def test_the_next_request_to_plex_tv_tries_again(self):
		self.library().getAllSections()
		self.plex_tv_lets_in()
		self.assertTrue(self.plex.getAllSections())
		self.assertFalse(self.plex.g_error)

	def test_the_server_at_home_is_asked_and_waits_once(self):
		self.assertTrue(self.at_home().getAllSections())
		self.plex.getAllSections()
		self.assertEqual((self.plextv.asked, len(self.mock.requests)), ([SIGNED_IN], 2))

	def test_the_server_at_home_gets_the_token_once_there_is_one(self):
		self.at_home().getAllSections()
		self.plex_tv_lets_in()
		self.plex.getHomeUsersFromPlex()
		self.plex.getAllSections()
		self.assertEqual(self.at_home_asked_with()[1], "token")

	def test_what_the_message_says_when_the_server_at_home_has_nothing(self):
		# no sections at all: most likely for want of the token. A section that
		# is empty is just that
		self.mock.add_xml(AT_HOME, "<MediaContainer/>")
		self.assertEqual(self.at_home().getAllSections(), [])
		self.assertIn("timed out", self.plex.getLastErrorMessage())
		self.mock.add_xml("/library/sections/1", "<nothing/>")
		self.assertEqual(self.plex.getSectionFilter({"contentUrl": "http://%s/library/sections/1" % self.plex.g_currentServer, "type": "movie"}), [])
		self.assertIn("No data", self.plex.getLastErrorMessage())

	def test_an_answer_that_is_cut_short(self):
		def cut():
			raise ValueError("cut short")  # httplib has errors that are not of the socket
		self.plextv.answers[(SIGN_IN, None)] = type("Answer", (), {"encode": lambda *args: cut()})()
		self.assertIs(self.library().getHomeUsersFromPlex(), False)
		self.assertIn("cut short", self.plex.getLastErrorMessage())


class TestPlexTvSaysNo(_Case):

	def test_it_is_asked_once(self):
		self.plextv.answers[(SIGN_IN, None)] = REFUSED
		for path in (SECTIONS, USERS):
			self.plextv.answers[(path, "False")] = NO_TOKEN
		self.assertEqual(self.library().getAllSections(), [])
		self.plex.getHomeUsersFromPlex()
		self.assertEqual(self.plextv.asked.count(SIGNED_IN), 1)
		self.assertTrue(self.plex.g_error)
		self.assertIn("Invalid email", self.plex.getLastResponse())

	def test_what_it_said_is_not_what_it_says_now(self):
		self.plextv.answers[(SIGN_IN, None)] = REFUSED
		self.assertIs(self.library().getNewMyPlexToken(), False)
		self.assertIn("Invalid email", self.plex.getLastResponse())
		del self.plextv.answers[(SIGN_IN, None)]
		self.assertIs(self.plex.getNewMyPlexToken(), False)
		self.assertIsNone(self.plex.getLastResponse())

	def test_nor_is_it_without_a_password(self):
		self.library(myplexPassword="").getAllSections()
		self.assertNotIn(SIGNED_IN, self.plextv.asked)


class TestTheTokenIsStored(_Case):
	"""On the main loop: the settings may be open on the screen."""

	def test_on_the_main_loop(self):
		self.plex_tv_lets_in()
		self.library().getAllSections()
		self.assertEqual(self.stored(), ("", "", "0"))
		self.run_main_loop()
		self.assertEqual(self.stored(), ("token", "someone", "7"))

	def test_not_with_the_user_of_another_account(self):
		# typed in the settings, saved, and EXIT before plex.tv answered
		self.plex_tv_lets_in()
		for changed in ("myplexUsername", "myplexPassword"):
			self.library().getAllSections()
			getattr(self.settings, changed).value = "what it was"
			self.run_main_loop()
			self.assertEqual(self.stored(), ("", "", "0"))


class _Widget(object):
	text = ""

	def setText(self, text):
		self.text = text

	def setList(self, rows):
		self.list = rows

	def top(self):
		pass


class _Session(object):

	def __init__(self):
		self.messages = []

	def open(self, screen, text, *args):
		assert screen is server_menu.MessageBox, screen
		self.messages.append(text)


class _Menu(server_menu.DPS_ServerMenu):
	"""The real server menu, without the __init__ of the image's screen."""

	def __init__(self, plex):
		self.session, self.widgets, self.titles = _Session(), {"menu": _Widget(), "text_HomeUser": _Widget()}, []
		self.plexInstance, self.g_serverConfig = plex, plex.g_serverConfig
		self.widgets["menu"].list = []
		self.getInitialData()

	def __contains__(self, name):
		return name in self.widgets

	def __getitem__(self, name):
		return self.widgets[name]

	def setTitle(self, title):
		self.titles.append(title)


class TestOpeningAServer(_Case):

	def open(self, connectionType="2", **values):
		self.menu = _Menu(self.library(connectionType, **values))
		self.messages = self.menu.session.messages
		return self.menu

	def test_the_screen_is_there_at_once_and_says_that_it_is_loading(self):
		self.open()
		self.assertEqual((self.plextv.asked, len(self.threads), self.menu.titles), ([], 1, ["Loading..."]))

	def test_plex_tv_answers(self):
		self.plex_tv_lets_in()
		self.open(myplexHomeUsers=True)
		self.answer()
		self.assertEqual([row[0] for row in self.menu["menu"].list], ["Home"])
		self.assertEqual((self.messages, self.menu.titles[1:]), ([], ["Server Menu"]))
		self.assertEqual((self.stored()[0], self.menu["text_HomeUser"].text), ("token", "someone"))

	def test_nobody_answers(self):
		self.open()
		self.answer()
		self.assertEqual(["timed out" in text for text in self.messages], [True])
		self.assertEqual((self.menu["menu"].list, self.menu.titles[1:]), ([], ["Server Menu"]))
		self.assertEqual(self.plextv.asked, [SIGNED_IN])

	def test_nobody_answers_and_the_server_is_at_home(self):
		self.open("0", localAuth=True)
		self.answer()
		self.assertEqual((self.menu["menu"].list[-1][0], self.messages), ("Films", []))

	def test_a_home_user_that_was_chosen_stays(self):
		self.plex_tv_lets_in()
		self.open("0", localAuth=True, myplexHomeUsers=True, myplexCurrentHomeUser="child")
		self.menu["text_HomeUser"].setText("child")
		self.plex.setAccessTokenHeader(self.plex.g_currentServer, "token of the child")  # finishLayout()
		self.answer()
		self.assertEqual((self.menu["text_HomeUser"].text, self.at_home_asked_with()), ("child", ["token of the child"]))

	def test_the_kinds_of_media_come_with_the_account(self):
		# this menu has nothing to ask the server, and the Home users want it
		self.plex_tv_lets_in()
		option = helpers.get_config().plugins.dreamplex.summerizeSections
		self.addCleanup(setattr, option, "value", option.value)
		plex = self.library()
		option.value = True
		menu = _Menu(plex)
		self.assertEqual(self.plextv.asked, [])
		self.answer()
		self.assertEqual((self.plextv.asked, self.stored()[0], len(menu["menu"].list)), ([SIGNED_IN], "token", 3))

	def test_exit_is_the_end_of_it(self):
		for answers in (False, True):
			if answers:
				self.plex_tv_lets_in()
			menu = self.open()
			titles, rows = menu.titles, menu["menu"]
			menu.__dict__.clear()  # Screen.doClose() of the images, 6.4 to 8.0
			work, onDone = self.threads.pop(0)
			onDone(self.plex.getAllSections(), None)
			self.run_main_loop()
			self.assertEqual((self.messages, titles, rows.list), ([], ["Loading..."], []))
			# of use the next time
			self.assertEqual(self.stored()[0], "token" if answers else "")


if __name__ == "__main__":
	unittest.main()
