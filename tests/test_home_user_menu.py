# -*- coding: utf-8 -*-
"""The users that the green key of the server menu offers.

It builds the screen of the Home Users to read the file through its list. With
a file that cannot be read that screen has no list, and the menu took it for
granted: an exception in the key, at every press. Such a file was what a name
with & " or < left behind (see test_home_user_add).

Now the owner of the account is offered alone then. The file is left as it
is: whoever has one must delete it by hand.

The screen here is the real one with its real __init__, which is where the
list is made or not. A screen of the images is a dict of its widgets, and one
that is not there is a KeyError: read in their source (Screens/Screen.py, 6.4
and master).

Run here on 2026-12-27, in both Pythons; not seen on a receiver.
"""
from __future__ import absolute_import

import os
import shutil
import tempfile
import unittest

try:
	from tests import helpers
except ImportError:  # direct invocation from the tests directory
	import helpers

helpers.setup_environment()

import src.DP_ServerMenu as server_menu
import src.DP_Users as users

STORED = '<xml><server id="%s"><user id="1" username="Ann" pin="1111" token="token-1"/><user id="9" username="Mom &amp; Dad" pin="" token="token-9"/></server></xml>'
# what the name of the second one left behind, when it was written as a tag
BROKEN = '<xml>\n  <server id="%s">\n    <user id="1" pin="1111" token="token-1" username="Ann" />\n    <user id="9" username="Mom & Dad" pin="" token="token-9" />\n  </server>\n</xml>'


class _Screen(users.DPS_Users, dict):
	"""The real screen and its real __init__, on the dict that one of the images is."""


class _Listbox(object):

	def setList(self, rows):
		pass


class _List(users.DPS_UsersEntryList):
	"""The real list, without the widget."""

	def __init__(self, menuList, serverID, tree):
		self.serverID, self.tree, self.l = serverID, tree, _Listbox()

	def moveToIndex(self, index):
		pass


class _Session(object):

	def __init__(self):
		self.offered = []

	def openWithCallback(self, callback, screen, title, list):
		assert screen is server_menu.ChoiceBox, screen
		self.offered.append(list)


class _Menu(server_menu.DPS_ServerMenu):
	"""The real server menu, without the __init__ of the image's screen."""

	def __init__(self, plex):
		self.session, self.plexInstance, self.g_serverConfig = _Session(), plex, plex.g_serverConfig


class TestTheGreenKey(unittest.TestCase):

	def setUp(self):
		folder = tempfile.mkdtemp()
		self.addCleanup(shutil.rmtree, folder)
		where = users.config.plugins.dreamplex.configfolderpath
		self.addCleanup(setattr, where, "value", where.value)
		where.value = folder + os.sep
		self.location = os.path.join(folder, "homeUsers")

		for module, name, ours in ((server_menu, "DPS_Users", _Screen), (users, "DPS_UsersEntryList", _List), (users, "getGuiElements", dict)):
			self.addCleanup(setattr, module, name, getattr(module, name))
			setattr(module, name, ours)

		plex = helpers.make_plex_instance(myplexToken="owner", myplexHomeUsers=True, myplexTokenUsername="Owner", myplexPin="0000", myplexId="7")
		self.menu, self.server = _Menu(plex), plex.g_serverConfig.id.value
		self.owner = ("Owner", "0000", "owner", False, "7")

	def write(self, content):
		with open(self.location, "wb") as handle:
			handle.write((content % self.server).encode("utf-8"))

	def raw(self):
		with open(self.location, "rb") as handle:
			return handle.read().decode("utf-8")

	def offered(self):
		"""The green key: one list to choose from."""
		self.menu.onKeyGreen()
		self.assertEqual(len(self.menu.session.offered), 1)
		return self.menu.session.offered[0]

	def test_the_owner_and_those_of_the_file(self):
		self.write(STORED)
		self.assertEqual(self.offered(), [self.owner, ("Ann", "1111", "token-1", True, "1"), ("Mom & Dad", "", "token-9", True, "9")])

	def test_a_file_that_cannot_be_read_offers_the_owner(self):
		self.write(BROKEN)
		self.assertEqual(self.offered(), [self.owner])
		self.assertEqual(self.raw(), BROKEN % self.server)

	def test_a_file_without_this_server_offers_the_owner(self):
		self.write('<xml><server id="%s9"><user id="1" username="Ann" pin="" token="token-1"/></server></xml>')
		self.assertEqual(self.offered(), [self.owner])


if __name__ == "__main__":
	unittest.main()
