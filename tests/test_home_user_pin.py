# -*- coding: utf-8 -*-
"""The pin of a Plex Home user: an answer that is no number is a wrong pin.

The server menu lists the users of the Plex Home on the green key, and asks for
the pin of the one picked before it switches to them. OK with nothing typed
ended in an exception (int("")), as it did on the pin of the settings, where a
receiver showed it on 2026-12-17. Here it was read in the code; it was not seen
on a receiver.

The pin of a user is typed on the keyboard of the image when the user is added,
so what is saved may not be a number either.
"""
from __future__ import absolute_import

import unittest

try:
	from tests import helpers
except ImportError:  # direct invocation from the tests directory
	import helpers

helpers.setup_environment()

import src.DP_ServerMenu as server_menu


class _Session(object):

	def __init__(self):
		self.pin_callback, self.messages = None, []

	def openWithCallback(self, callback, screen, **kwargs):
		assert screen is server_menu.InputBox, screen
		self.pin_callback = callback

	def open(self, screen, text, *args):
		assert screen is server_menu.MessageBox, screen
		self.messages.append(text)


class _Menu(server_menu.DPS_ServerMenu):
	"""The real server menu, without the __init__ of the image's screen."""

	def __init__(self, **values):
		self.session, self.switched_to = _Session(), []
		self.g_serverConfig = helpers.make_server_config(**values)

	def switchUser(self):  # the real one asks plex.tv
		self.switched_to.append(self.currentHomeUserId)


def _pick_home_user(pin):
	"""What the menu does once a user of the list is picked. The last one that
	was listed has another pin."""
	menu = _Menu()
	menu.currentPin = "9999"
	menu.displayOptionsMenuCallback(("Somebody", pin, "token", True, "42"))
	return menu


def _pick_account(pin, protected=True):
	"""The same for the plex.tv account itself, the first of the list."""
	menu = _Menu(myplexPinProtect=protected, myplexPin=pin)
	menu.displayOptionsMenuCallback(("Owner", pin, "token", False, 7))
	return menu


class TestPinOfAHomeUser(unittest.TestCase):

	def refused(self, menu, answer):
		menu.session.pin_callback(answer)
		self.assertEqual(menu.switched_to, [], repr(answer))
		return menu.session.messages

	def test_exit_stays_with_the_user_and_says_nothing(self):
		for menu in (_pick_home_user("1234"), _pick_account(1234)):
			self.assertEqual(self.refused(menu, None), [])

	def test_a_wrong_pin_says_so(self):
		for answer in ("4321", "9999"):
			for menu in (_pick_home_user("1234"), _pick_account(1234)):
				self.assertEqual(["wrong" in text for text in self.refused(menu, answer)], [True])

	def test_nothing_typed_or_letters_are_a_wrong_pin(self):
		for answer in ("", " ", "abcd", "12a4"):
			for menu in (_pick_home_user("1234"), _pick_account(1234)):
				self.assertEqual(["wrong" in text for text in self.refused(menu, answer)], [True])

	def test_a_saved_pin_that_is_no_number_lets_nobody_in(self):
		for answer in ("", "1234"):
			self.assertEqual(["wrong" in text for text in self.refused(_pick_home_user("abcd"), answer)], [True])

	def test_the_right_one_switches(self):
		for pin, answer in (("1234", "1234"), ("0012", "0012"), ("0000", "0000")):
			menu = _pick_home_user(pin)
			menu.session.pin_callback(answer)
			self.assertEqual(menu.switched_to, ["42"])
			self.assertEqual(["correct" in text for text in menu.session.messages], [True])

		# the pin of the account is kept as a number, so one that begins with 0 loses it
		for pin, answer in ((1234, "1234"), (12, "0012"), (0, "0000")):
			menu = _pick_account(pin)
			menu.session.pin_callback(answer)
			self.assertEqual(menu.switched_to, [7])

	def test_without_a_pin_it_does_not_ask(self):
		for menu, user in ((_pick_home_user(""), "42"), (_pick_account(1234, protected=False), 7)):
			self.assertIsNone(menu.session.pin_callback)
			self.assertEqual(menu.switched_to, [user])


if __name__ == "__main__":
	unittest.main()
