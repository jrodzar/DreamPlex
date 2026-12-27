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

And the list on the screen: it is built from what was read when the screen
opened, and it was not built again. A user that was added was not in it, one
that was edited was there with the old name, and the keys went on working on
those rows: a second edit took the place of nobody.

Read in the code on 2026-12-26, the listbox in the source of the images (6.4
and master); not seen on a receiver.

And the file: a user was written to it as a tag made of text, name and all,
and a tag is written as it is. A name with & " or < left a file that could not
be read any more, by this screen or by the server menu, and the message said
the user was configured. Now the name is a value, written as one.

A file that cannot be read is left as it is: nothing is written over it, and a
message says so. Whoever has one must delete it by hand.

Run here on 2026-12-27, in both Pythons; not seen on a receiver.
"""
from __future__ import absolute_import

import os
import shutil
import sys
import tempfile
import unittest
from xml.sax.saxutils import quoteattr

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
UNREADABLE = "Something went wrong while opening users xml!"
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


class _Listbox(object):
	"""That of the images: it shows the rows it was last given."""
	rows = ()

	def setList(self, rows):
		self.rows = rows


class _List(users.DPS_UsersEntryList):
	"""The real list, without the widget: its rows, and what it does to the file."""

	def __init__(self, location, tree):
		self.location, self.serverID, self.tree = location, 0, tree
		self.l, self.selected = _Listbox(), 0

	def moveToIndex(self, index):
		self.selected = index

	def stored(self):
		return [tuple(user.get(key) for key in ("id", "username", "pin", "token"))
			for user in users.getXmlContent(self.location).iter("user")]

	def shown(self):
		return [tuple(cell[7] for cell in row[1:]) for row in self.l.rows]

	def getCurrent(self):
		"""The selection: None with nobody in the list, as that of the images."""
		rows = self.l.rows
		return rows[self.selected] if self.selected < len(rows) else None


class _Users(users.DPS_Users):
	"""The real screen, without the __init__ of the image's one."""

	def __init__(self, plex, location):
		self.session, self.plexInstance = _Session(), plex
		# as that one: the file is read here, and the list is built from it
		self.widgets = {"content": _List(location, users.getXmlContent(location)), "btn_greenText": _Label()}
		self.updateList()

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

		self.plex = helpers.make_plex_instance(myplexToken="owner")
		self.open()

	def open(self):
		"""The screen opens: the red key closes it, and so does EXIT."""
		self.screen = _Users(self.plex, self.location)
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

	def on_screen(self):
		return [user[1] for user in self.screen["content"].shown()]

	def offered(self):
		"""The name in the keyboard that the yellow key opens."""
		self.assertEqual(self.session.keyboards, [])
		self.screen.yellowKey()
		self.assertEqual(len(self.session.keyboards), 1)
		return self.session.keyboards[0][1]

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
		self.open()
		self.yellow_edits_nobody()

	def test_yellow_after_the_last_one_was_deleted(self):
		for userId in ("1", "2"):
			self.screen["content"].deleteSelectedUser(userId)
		self.open()
		self.yellow_edits_nobody()

	def test_the_list_is_that_of_the_file_when_it_opens(self):
		self.assertEqual(self.screen["content"].shown(), self.screen["content"].stored())
		self.assertEqual(self.on_screen(), ["Ann", "Ben"])

	def test_a_new_user_is_on_the_screen(self):
		self.knows("3", "4321")
		self.screen["content"].selected = 1
		self.screen.greenKey()
		self.screen.type("Cat", "4321")
		self.answer()
		self.assertEqual(self.screen["content"].shown(), self.screen["content"].stored())
		self.assertEqual(self.on_screen(), ["Ann", "Ben", "Cat"])
		# the list was built again, and that goes to its first row
		self.assertEqual(self.offered(), "Ann")

	def test_the_first_user_is_on_the_screen_and_can_be_edited(self):
		os.remove(self.location)
		users.checkXmlFile(self.location)
		self.open()
		self.assertEqual(self.on_screen(), [])
		self.knows("3", "")
		self.knows("1", "1111")
		self.screen.greenKey()
		self.screen.type("Cat", "")
		self.answer()
		self.assertEqual(self.screen["content"].shown(), [("3", "Cat", "", "token-3")])
		self.assertEqual(self.offered(), "Cat")
		self.screen.type("Ann", "1111")
		self.answer()
		self.assertEqual(self.screen["content"].shown(), [("1", "Ann", "1111", "token-1")])
		self.assertEqual(self.screen["content"].stored(), [("1", "Ann", "1111", "token-1")])

	def test_an_edit_is_on_the_screen(self):
		self.knows("3", "")
		self.assertEqual(self.offered(), "Ann")
		self.screen.type("Cat", "")
		self.answer()
		self.assertEqual(self.screen["content"].shown(), self.screen["content"].stored())
		self.assertEqual(self.on_screen(), ["Ben", "Cat"])

	def test_a_second_edit_replaces_the_one_that_is_selected_now(self):
		self.knows("3", "")
		self.knows("1", "1111")
		self.assertEqual(self.offered(), "Ann")
		self.screen.type("Cat", "")
		self.answer()
		self.assertEqual(self.offered(), "Ben")
		self.screen.type("Ann", "1111")
		self.answer()
		self.assertEqual(self.names(), ["Cat", "Ann"])
		self.assertEqual(self.on_screen(), ["Cat", "Ann"])

	def stores(self, name):
		"""The user is stored and shown with the name that was typed, and so is the next one."""
		self.plextv.answers[HOME] = '<home><User id="9" title=%s/><User id="3" title="Cat"/></home>' % quoteattr(name)
		for userId in ("9", "3"):
			self.plextv.answers[(SWITCH % (userId, "4321"), "owner")] = TOKEN % (userId, userId)
		self.screen.greenKey()
		self.screen.type(name, "4321")
		self.answer()
		self.assertEqual(self.screen["content"].stored()[-1], ("9", name, "4321", "token-9"))
		self.screen.greenKey()
		self.screen.type("Cat", "4321")
		self.answer()
		self.assertEqual(self.names()[-2:], [name, "Cat"])
		self.assertEqual(self.screen["content"].shown(), self.screen["content"].stored())
		self.assertEqual(self.session.messages, ["Confirmed User from Plex was configured!"] * 2)

	def test_a_name_with_an_ampersand(self):
		self.stores("Mom & Dad")

	def test_a_name_with_a_quote(self):
		self.stores('Tom "T" Jones')

	def test_a_name_with_a_less_than(self):
		self.stores("a<b")

	def test_a_name_with_the_signs_that_did_no_harm(self):
		self.stores("Dad's > mine")

	def test_such_a_name_for_the_first_user(self):
		os.remove(self.location)
		users.checkXmlFile(self.location)
		self.open()
		self.stores("Mom & Dad")
		self.assertEqual(self.names(), ["Mom & Dad", "Cat"])

	def test_every_value_is_stored_as_it_was_given(self):
		user = ("7", 'N & "M" <', '1 & "2" <', 't & "u" <')
		self.screen["content"].addNewUser(user[1], user[2], user[3], user[0])
		self.assertEqual(self.screen["content"].stored(), [("1", "Ann", "1111", "token-1"), ("2", "Ben", "", "token-2"), user])

	def test_a_name_with_an_accent_leaves_a_file_that_can_be_read(self):
		# Python 3 stores it. Python 2 has it in bytes, and with ASCII as its
		# default encoding, as here, those are not written: known, not looked
		# into. Nothing is lost by it. That of a 6.4 image was not measured
		name = "N\xc3\xbaria" if sys.version_info[0] == 2 else u"N\u00faria"
		try:
			self.screen["content"].addNewUser(name, "", "token-9", "9")
		except UnicodeDecodeError:
			self.assertEqual(sys.version_info[0], 2)
			self.assertEqual(self.names(), ["Ann", "Ben"])
		else:
			self.assertEqual(self.names(), ["Ann", "Ben", name])

	def damage(self):
		"""The file stops being one that can be read, while the screen is open."""
		with open(self.location, "wb") as handle:
			handle.write(b"<xml><server")

	def left_as_it_is(self, before):
		"""Nothing is written over it, the list stays, and one message says so."""
		with open(self.location, "rb") as handle:
			self.assertEqual(handle.read(), b"<xml><server")
		self.assertEqual(self.screen["content"].shown(), before)
		self.assertEqual(self.session.messages, [UNREADABLE])

	def test_a_new_user_and_a_file_that_cannot_be_read(self):
		self.knows("3", "")
		before = self.screen["content"].shown()
		self.damage()
		self.screen.greenKey()
		self.screen.type("Cat", "")
		self.answer()
		self.left_as_it_is(before)

	def test_an_edit_and_a_file_that_cannot_be_read(self):
		self.knows("3", "")
		before = self.screen["content"].shown()
		self.damage()
		self.screen.yellowKey()
		self.screen.type("Cat", "")
		self.answer()
		self.left_as_it_is(before)

	def test_the_red_key_and_a_file_that_cannot_be_read(self):
		before = self.screen["content"].shown()
		self.damage()
		self.screen.redKey()
		self.left_as_it_is(before)

	def test_a_file_that_cannot_be_read_again_leaves_the_list_as_it_was(self):
		# it was stored, and then the file cannot be read: the rows stay
		self.knows("3", "")
		before = self.screen["content"].shown()
		self.screen["content"].addNewUser = lambda *user: True
		self.damage()
		self.screen.greenKey()
		self.screen.type("Cat", "")
		self.answer()
		self.assertEqual(self.screen["content"].shown(), before)
		self.assertEqual(self.session.messages, ["Confirmed User from Plex was configured!"])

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
