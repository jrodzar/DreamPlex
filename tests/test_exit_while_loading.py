# -*- coding: utf-8 -*-
"""EXIT or OK in the server menu while the answer to an OK is on its way.

The request runs in a thread and the keys keep working meanwhile. EXIT went
back at once to the list OK had been pressed on, as it should, but the answer
still came and put the next list on the screen with the level count one
short: the next EXIT left the whole menu instead of going back to the kinds.
When the filters of a section did not come, their answer stepped the count
back a second time. And an OK pressed again before the answer sent a second
request and counted a second level, so one more EXIT was needed to leave.

Now EXIT drops the answer it did not wait for, and OK waits for the one on
its way. The title says "Loading..." while the filters of a section load too:
no skin draws the busy widget on this screen.

Found and fixed first in DreamFin, which shares this menu.
"""
from __future__ import absolute_import

import unittest

try:
	from tests import helpers
	from tests import test_section_list_fails as section_list
	from tests.plexmock import MockPMS
except ImportError:  # direct invocation from the tests directory
	import helpers
	import test_section_list_fails as section_list
	from plexmock import MockPMS

helpers.setup_environment()

import src.DP_ServerMenu as server_menu
from src.__init__ import _

LOADING, SERVER_MENU = _("Loading..."), _("Server Menu")
SECTIONS = "/library/sections"

ROWS = [("Late", server_menu.Plugin.MENU_FILTER, "movieEntry", {})]
SHOWS = [("Series", server_menu.Plugin.MENU_FILTER, "showEntry", {})]
FILTERS = [("All", server_menu.Plugin.MENU_FILTER, "showFilter", {}), ("Unwatched", server_menu.Plugin.MENU_FILTER, "showFilter", {})]
FAILED = RuntimeError("no answer")
# what a request can bring: rows, nothing, or an error in the thread
ANSWERS = ((ROWS, None), ([], None), (None, FAILED))


class _Menu(section_list._Menu):
	"""The real server menu, which says what its title and its spinner show."""

	def __init__(self, plex, horizontal):
		self.titles, self.busy = [], False
		section_list._Menu.__init__(self, plex, horizontal)

	def startBusy(self):
		self.busy = True

	def stopBusy(self):
		self.busy = False

	def setTitle(self, title):
		self.titles.append(title)


class _Case(unittest.TestCase):

	def setUp(self):
		self.mock = MockPMS().start()
		self.addCleanup(self.mock.stop)
		self.mock.add_xml(SECTIONS, helpers.fixture("sections.xml"))
		option = helpers.get_config().plugins.dreamplex.summerizeSections
		self.addCleanup(setattr, option, "value", option.value)
		self.addCleanup(setattr, server_menu, "runInThread", server_menu.runInThread)
		self.pending = []
		server_menu.runInThread = lambda work, onDone, screen=None: self.pending.append((work, onDone))

	def new_menu(self, horizontal):
		"""A menu whose first list is on its way."""
		del self.pending[:]
		plex = helpers.make_plex_instance(self.mock)
		helpers.get_config().plugins.dreamplex.summerizeSections.value = True  # the helper puts it off
		menu = _Menu(plex, horizontal)
		self.assertEqual(len(self.pending), 1)
		return menu

	def menus(self):
		"""Both kinds of menu, open on the kinds of section."""
		for horizontal in (False, True):
			menu = self.new_menu(horizontal)
			self.run_oldest()
			self.assertEqual(menu.rows[:3], [_("Movies"), _("Tv Shows"), _("Music")])
			self.assertEqual((menu.menuStep, menu.titles[-1], menu.busy), (0, SERVER_MENU, False))
			yield menu

	def run_oldest(self):
		"""The oldest request still out is made, against the fake server."""
		work, onDone = self.pending.pop(0)
		try:
			result, error = work(), None
		except Exception as e:
			result, error = None, e
		onDone(result, error)

	def answer(self, result, error=None):
		"""The oldest request still out gets this answer."""
		self.pending.pop(0)[1](result, error)

	def sections(self, menu):
		"""OK on the films: the list of their sections, each with its filters."""
		menu.press("ok")
		self.run_oldest()
		self.assertEqual(menu.menuStep, 1)
		kinds = [row[1] for row in menu["menu"].list]
		menu["menu"].setIndex(kinds.index(server_menu.Plugin.MENU_FILTER))  # not On Deck or New
		return menu.rows

	def exits_to_leave(self, menu):
		"""The lists EXIT goes back to, one by one, until the menu is closed."""
		lists = []
		while not menu.closed and len(lists) < 9:
			menu.press("exit")
			lists.append(menu.rows)
		return lists


class TestExitBeforeTheAnswer(_Case):

	def test_while_a_kind_loads_it_stays_on_the_kinds(self):
		for result, error in ANSWERS:
			for menu in self.menus():
				kinds = menu.rows
				menu["menu"].setIndex(1)
				menu.press("ok", "exit")
				self.assertEqual((menu.rows, menu["menu"].getIndex(), menu.menuStep, menu.closed), (kinds, 1, 0, False))
				self.answer(result, error)
				self.assertEqual((menu.rows, menu.menuStep, menu.session.messages), (kinds, 0, []))
				self.assertEqual(self.exits_to_leave(menu), [kinds])

	def test_while_the_filters_load_it_stays_on_the_sections(self):
		for result, error in ANSWERS:
			for menu in self.menus():
				kinds = menu.rows
				sections = self.sections(menu)
				menu.press("ok")
				self.assertEqual(len(self.pending), 1)
				menu.press("exit")
				self.assertEqual((menu.rows, menu.menuStep), (sections, 1))
				self.answer(result, error)
				self.assertEqual((menu.rows, menu.menuStep, menu.session.messages), (sections, 1, []))
				self.assertEqual(self.exits_to_leave(menu), [kinds, kinds])

	def test_while_the_first_list_loads_it_leaves(self):
		for horizontal in (False, True):
			menu = self.new_menu(horizontal)
			menu.press("exit")
			self.assertTrue(menu.closed)
			self.run_oldest()
			self.assertEqual((menu.rows, menu.session.messages), ([], []))

	def test_and_the_answer_finds_the_screen_emptied_by_the_image(self):
		for horizontal in (False, True):
			menu = self.new_menu(horizontal)
			menu.press("exit")
			self.assertTrue(menu.closed)
			menu.__dict__.clear()
			self.run_oldest()
			self.assertEqual(menu.__dict__, {})

	def test_the_title_and_the_spinner_say_it_is_over(self):
		for menu in self.menus():
			menu.press("ok")
			self.assertEqual((menu.titles[-1], menu.busy), (LOADING, True))
			menu.press("exit")
			self.assertEqual((menu.titles[-1], menu.busy), (SERVER_MENU, False))
			titles = list(menu.titles)
			self.run_oldest()
			self.assertEqual(menu.titles, titles)

	def test_ok_after_it_asks_again_and_only_that_answer_counts(self):
		for menu in self.menus():
			kinds = menu.rows
			menu.press("ok", "exit")
			menu["menu"].setIndex(1)
			menu.press("ok")
			self.assertEqual(len(self.pending), 2)
			self.answer(ROWS)
			self.assertEqual((menu.rows, menu.titles[-1], menu.busy), (kinds, LOADING, True))
			self.answer(SHOWS)
			self.assertEqual((menu.rows, menu.titles[-1], menu.busy), (["Series"], SERVER_MENU, False))
			self.assertEqual(self.exits_to_leave(menu), [kinds, kinds])


class TestOkBeforeTheAnswer(_Case):

	def test_a_second_ok_sends_nothing_and_counts_no_level(self):
		for menu in self.menus():
			kinds = menu.rows
			menu.press("ok", "ok")
			self.assertEqual((len(self.pending), menu.menuStep), (1, 1))
			self.run_oldest()
			self.assertEqual(self.exits_to_leave(menu), [kinds, kinds])

	def test_also_on_the_filters(self):
		for menu in self.menus():
			kinds = menu.rows
			sections = self.sections(menu)
			menu.press("ok", "ok")
			self.assertEqual((len(self.pending), menu.menuStep), (1, 2))
			self.answer(FILTERS)
			self.assertEqual(menu.rows, ["All", "Unwatched"])
			self.assertEqual(self.exits_to_leave(menu), [sections, kinds, kinds])

	def test_once_the_answer_came_ok_works_again(self):
		for result, error in ANSWERS:
			for menu in self.menus():
				kinds = menu.rows
				menu.press("ok")
				self.answer(result, error)
				menu["menu"].setIndex(0 if result else 1)
				menu.press("ok")
				self.assertEqual(len(self.pending), 1)
				self.answer(SHOWS)
				self.assertEqual(menu.rows, ["Series"])
				levels = [kinds, kinds] if not result else [["Late"], kinds, kinds]
				self.assertEqual(self.exits_to_leave(menu), levels)

	def test_and_after_the_filters_came_or_not(self):
		for result, error in ANSWERS:
			for menu in self.menus():
				sections = self.sections(menu)
				menu.press("ok")
				self.answer(result, error)
				self.assertEqual(menu.rows, ["Late"] if result else sections)
				menu.press("ok")
				self.assertEqual(len(self.pending), 1)

	def test_the_entry_picked_beforehand_is_still_opened(self):
		for horizontal in (False, True):
			menu = self.new_menu(horizontal)
			menu.selectionOverride = (_("Movies"), server_menu.Plugin.MENU_MOVIES, "movieEntry", {})
			self.run_oldest()
			self.assertEqual((len(self.pending), menu.menuStep), (1, 1))


class TestTheTitle(_Case):

	def test_the_filters_say_they_are_loading_too(self):
		for result, error in ANSWERS:
			for menu in self.menus():
				self.sections(menu)
				menu.press("ok")
				self.assertEqual((menu.titles[-1], menu.busy), (LOADING, True))
				self.answer(result, error)
				self.assertEqual((menu.titles[-1], menu.busy), (SERVER_MENU, False))


if __name__ == "__main__":
	unittest.main()
