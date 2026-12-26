# -*- coding: utf-8 -*-
"""Adding a Plex Home user, with or without an answer from plex.tv.

It takes two requests to plex.tv: the users of the home, and the token of the
one that was typed. Both were made on the main loop. With plex.tv out of reach
for the first one the message was "The user was not found!", which is not what
had happened; for the second one, or when its answer had no user in it, it
ended in an exception.

And an edit that came to nothing was remembered: the next user to be added
took the place of the one that was selected.

Read in the code on 2026-12-19; not seen on a receiver.

And the yellow key with nobody in the list: the list of the images answers
None for the selection of an empty list (read in their source, 6.4 and
master), and the screen took the name out of it.

Read in the code on 2026-12-26; not seen on a receiver.
"""
from __future__ import absolute_import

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

import src.DP_PlexLibrary as library
import src.DP_Users as users

HOME, SWITCH = ("/api/home/users", "owner"), "/api/home/users/%s/switch?pin=%s"
EVERYBODY = '<home><User id="1" title="Ann"/><User id="2" title="Ben"/><User id="3" title="Cat"/></home>'
TOKEN = '<user id="%s" title="x" authenticationToken="token-%s"/>'
# made up: what plex.tv answers to a pin it does not take was not captured
NO_USER = '<errors><error code="1041">Invalid PIN</error></errors>'
STORED = '<xml><server id="0"><user id="1" username="Ann" pin="1111" token="token-1"/><user id="2" username="Ben" pin="" token="token-2"/></server></xml>'


class _Label(object):
	text = "Add User"

	def setText(self, text):
		self.text = text


class _Session(object):

	def __init__(self):
		self.messages, self.keyboards = [], []

	def open(self, screen, text, *args):
		assert screen is users.MessageBox, screen
		self.messages.append(text)

	def openWithCallback(self, callback, screen, title, text):
		assert screen is users.VirtualKeyBoard, screen
		self.keyboards.append((callback, text))


class _List(users.DPS_UsersEntryList):
	"""The real list, without the widget: what it does to the file."""

	def __init__(self, location):
		self.location, self.serverID, self.selected = location, 0, 0

	def stored(self):
		return [tuple(user.get(key) for key in ("id", "username", "pin", "token"))
			for user in users.getXmlContent(self.location).iter("user")]

	def getCurrent(self):
		"""The selection: None with nobody in the list, as that of the images."""
		stored = self.stored()
		if not stored:
			return None
		return [None] + [(None,) * 7 + (text,) for text in stored[self.selected]]


class _Users(users.DPS_Users):
	"""The real screen, without the __init__ of the image's one."""

	def __init__(self, plex, location):
		self.session, self.plexInstance = _Session(), plex
		self.widgets = {"content": _List(location), "btn_greenText": _Label()}

	def __getitem__(self, name):
		return self.widgets[name]

	def type(self, *texts):
		"""What is typed in each keyboard that opens; None is EXIT."""
		for text in texts:
			self.session.keyboards.pop()[0](text)


class TestAddingAUser(unittest.TestCase):

	def setUp(self):
		for module, name in ((library, "HTTPSConnection"), (users, "runInThread")):
			self.addCleanup(setattr, module, name, getattr(module, name))
		self.threads = []
		users.runInThread = lambda work, onDone, screen=None: self.threads.append((work, onDone))
		library.HTTPSConnection = self.plextv = PlexTv()

		folder = tempfile.mkdtemp()
		self.addCleanup(shutil.rmtree, folder)
		self.location = os.path.join(folder, "homeUsers")
		with open(self.location, "wb") as handle:
			handle.write(STORED.encode("utf-8"))

		self.screen = _Users(helpers.make_plex_instance(myplexToken="owner"), self.location)
		self.session = self.screen.session

	def knows(self, userId, pin):
		self.plextv.answers[HOME] = EVERYBODY
		self.plextv.answers[(SWITCH % (userId, pin), "owner")] = TOKEN % (userId, userId)

	def answer(self):
		"""The thread ends, and what it found reaches the main loop."""
		work, onDone = self.threads.pop(0)
		try:
			result, error = work(), None
		except Exception as e:
			result, error = None, e
		onDone(result, error)

	def names(self):
		return [user[1] for user in self.screen["content"].stored()]

	def stays(self, expected):
		"""Nothing is written, one message says why, and the keys work."""
		self.answer()
		with open(self.location, "rb") as handle:
			self.assertEqual(handle.read().decode("utf-8"), STORED)
		self.assertEqual([expected in text for text in self.session.messages], [True], self.session.messages)
		self.assertEqual(self.screen["btn_greenText"].text, "Add User")
		self.screen.greenKey()
		self.assertEqual(len(self.session.keyboards), 1)

	def test_a_new_user(self):
		self.knows("3", "4321")
		self.screen.greenKey()
		self.screen.type("Cat", "4321")
		self.answer()
		self.assertEqual(self.screen["content"].stored()[2], ("3", "Cat", "4321", "token-3"))
		self.assertEqual(self.names(), ["Ann", "Ben", "Cat"])
		self.assertEqual(self.session.messages, ["Confirmed User from Plex was configured!"])
		self.assertEqual(self.plextv.asked, [("GET",) + HOME, ("POST", SWITCH % ("3", "4321"), "owner")])

	def test_plex_tv_out_of_reach(self):
		self.screen.greenKey()
		self.screen.type("Cat", "")
		self.stays("timed out")

	def test_plex_tv_out_of_reach_halfway(self):
		self.plextv.answers[HOME] = EVERYBODY
		self.screen.greenKey()
		self.screen.type("Cat", "")
		self.stays("timed out")

	def test_an_answer_without_a_user(self):
		self.plextv.answers[HOME] = EVERYBODY
		self.plextv.answers[(SWITCH % ("3", "0000"), "owner")] = NO_USER
		self.screen.greenKey()
		self.screen.type("Cat", "0000")
		self.stays("Adding new user was not completed")

	def test_nobody_of_that_name(self):
		self.plextv.answers[HOME] = EVERYBODY
		self.screen.greenKey()
		self.screen.type("Dan", "")
		self.stays("The user was not found!")

	def test_an_edit_replaces_the_one_that_was_selected(self):
		self.knows("3", "")
		self.screen.yellowKey()
		self.assertEqual(self.session.keyboards[0][1], "Ann")
		self.screen.type("Cat", "")
		self.screen["content"].selected = 1  # up and down work while it waits
		self.answer()
		self.assertEqual(self.names(), ["Ben", "Cat"])

	def test_an_edit_that_came_to_nothing_is_over(self):
		self.knows("3", "")
		# EXIT in either keyboard, a name that is not there
		for texts, asks in (((None,), False), (("Ann", None), False), (("Dan", ""), True)):
			self.screen.yellowKey()
			self.screen.type(*texts)
			if asks:
				self.answer()
		self.screen.greenKey()
		self.screen.type("Cat", "")
		self.answer()
		self.assertEqual(self.names(), ["Ann", "Ben", "Cat"])

	def yellow_edits_nobody(self):
		"""Nothing opens, nothing is written, and green adds the first one."""
		with open(self.location, "rb") as handle:
			before = handle.read()
		self.assertEqual(self.names(), [])
		self.screen.yellowKey()
		with open(self.location, "rb") as handle:
			self.assertEqual(handle.read(), before)
		self.assertEqual((self.session.keyboards, self.session.messages), ([], []))
		self.assertFalse(self.screen.editMode)
		self.knows("3", "")
		self.screen.greenKey()
		self.screen.type("Cat", "")
		self.answer()
		self.assertEqual(self.screen["content"].stored(), [("3", "Cat", "", "token-3")])
		self.assertEqual(self.session.messages, ["Confirmed User from Plex was configured!"])

	def test_yellow_in_a_list_that_never_had_anybody(self):
		os.remove(self.location)
		users.checkXmlFile(self.location)
		self.yellow_edits_nobody()

	def test_yellow_after_the_last_one_was_deleted(self):
		for userId in ("1", "2"):
			self.screen["content"].deleteSelectedUser(userId)
		self.yellow_edits_nobody()

	def test_while_it_waits(self):
		self.screen.greenKey()
		self.screen.type("Cat", "")
		self.assertEqual((self.plextv.asked, len(self.threads), self.screen["btn_greenText"].text), ([], 1, "Loading..."))
		self.screen.greenKey()
		self.screen.yellowKey()
		self.assertEqual(self.session.keyboards, [])

	def test_a_screen_closed_meanwhile_is_left_alone(self):
		for reachable in (False, True):
			if reachable:
				self.knows("3", "")
			screen = _Users(self.screen.plexInstance, self.location)
			screen.greenKey()
			screen.type("Cat", "")
			messages = screen.session.messages
			screen.__dict__.clear()  # Screen.doClose() of the images, 6.4 to 8.0
			self.answer()
			self.assertEqual((self.names(), messages), (["Ann", "Ben"], []))


if __name__ == "__main__":
	unittest.main()
