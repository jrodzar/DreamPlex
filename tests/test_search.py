# -*- coding: utf-8 -*-
"""The search of a section asks for what was typed, and EXIT leaves it.

The search never found a thing. The input box of the images writes over the
text it is opened with, so it is opened with 55 blanks and hands them back
behind the word. They went into the address as they were, and http.client
does not send an address with a blank in it: no request left the box and the
list said "No data in this section!". A blank between two words or an accent
did the same.

EXIT in the box opened the list all the same, with no text or with that of the
search before. And every visit to the box counted one level more than there
was, so leaving the menu took one EXIT more (seen on an SF8008 with OpenATV
6.4, 7.6.0 and 8.0.1 on 2026-12-23).
"""
from __future__ import absolute_import

import sys
import unittest

try:
	from tests import helpers
	from tests import test_section_list_fails as section_list
except ImportError:  # direct invocation from the tests directory
	import helpers
	import test_section_list_fails as section_list

helpers.setup_environment()

import src.DP_HelperScreens as helper_screens
import src.DP_ServerMenu as server_menu
import src.__plugin__ as plugins
from src.__init__ import _

Plugin = server_menu.Plugin
MOVIES, SHOWS, MUSIC = "/library/sections/1", "/library/sections/2", "/library/sections/3"
SECTIONS = """<MediaContainer size="3">
	<Directory key="1" type="movie" title="Films"/>
	<Directory key="2" type="show" title="Series"/>
	<Directory key="3" type="artist" title="Songs"/>
</MediaContainer>"""
MODERN = '<MediaContainer size="0"/>'  # the menu of the section is made here
EMPTY = '<MediaContainer size="0" totalSize="0"/>'

# what is typed -> what has to be in the address
TEXTS = (
	(u"matrix", "matrix"),
	(u"la vida", "la%20vida"),
	(u"am\u00e9lie", "am%C3%A9lie"),
	(u"Q&A #1 50%+?", "Q%26A%20%231%2050%25%2B%3F"),
)


class _Input(object):
	"""The input field of the images: what is typed goes over the text it was
	opened with, which is how long it can get. On Python 2 it gives bytes."""

	def __init__(self, text="", maxSize=False, **kwargs):
		assert maxSize and len(text) > 20, "there is no room to type in it"
		self.text = u"%s" % text

	def type(self, text):
		assert len(text) <= len(self.text)
		self.text = text + self.text[len(text):]

	def getText(self):
		return self.text.encode("utf-8") if sys.version_info[0] < 3 else self.text


class _Box(helper_screens.DPS_InputBox):
	"""The real box, without the __init__ of the image's screen."""

	def __init__(self, callback, *args, **kwargs):
		self.callback, self.entryData, self.input = callback, args, _Input(**kwargs)

	def __getitem__(self, name):
		return {"input": self.input}[name]

	def close(self, *answer):
		self.callback(*answer)


class _Session(section_list._Session):
	"""Opens the box, and keeps what the lists are opened with."""

	def __init__(self):
		section_list._Session.__init__(self)
		self.box, self.lists = None, []

	def openWithCallback(self, callback, screen, *args, **kwargs):
		if screen is server_menu.DPS_InputBox:
			self.box = _Box(callback, *args, **kwargs)
		else:
			self.lists.append((screen, args[0]))


class _Case(section_list._Case):

	def setUp(self):
		section_list._Case.setUp(self)
		self.mock.add_xml("/library/sections", SECTIONS)
		for root in (MOVIES, SHOWS, MUSIC):
			self.mock.add_xml(root, MODERN)
			self.mock.add_xml(root + "/search", EMPTY)

		registered = list(plugins.gPlugins)
		self.addCleanup(plugins.gPlugins.__setitem__, slice(None), registered)
		plugins.gPlugins[:] = [
			Plugin("movies", start="movies", where=Plugin.MENU_MOVIES),
			Plugin("tvshows", start="shows", where=Plugin.MENU_TVSHOWS),
			Plugin("music", start="music", where=Plugin.MENU_MUSIC),
		]

	def menus(self, title="Films"):
		"""Both kinds of menu, on the filters of a section, on its search."""
		for horizontal in (False, True):
			menu = section_list._Menu(self.plex(), horizontal)
			menu.session = _Session()
			self.sections = menu.rows
			menu["menu"].setIndex(menu.rows.index(title))
			menu.press("ok")
			self.assertEqual((menu.menuStep, menu.session.messages), (1, []))
			menu["menu"].setIndex(menu.rows.index(_("Search...")))
			yield menu

	def search(self, menu, text):
		menu.press("ok")
		menu.session.box.input.type(text)
		menu.session.box.go()
		return menu.session.lists[-1]

	def asked(self, menu, entry, root):
		"""The address the server got for this list."""
		load = {MOVIES: menu.plexInstance.getMoviesFromSection, SHOWS: menu.plexInstance.getShowsFromSection,
			MUSIC: menu.plexInstance.getMusicByArtist}[root]
		self.mock.reset_requests()
		load(entry["contentUrl"])
		return [request["raw"] for request in self.mock.requests]


class TestWhatIsTypedIsAskedFor(_Case):

	def test_in_every_kind_of_section(self):
		for title, screen, root, kind in (("Films", "movies", MOVIES, 1), ("Series", "shows", SHOWS, 2), ("Songs", "music", MUSIC, 8)):
			for text, sent in TEXTS:
				for menu in self.menus(title):
					opened, entry = self.search(menu, text)
					self.assertEqual(opened, screen)
					self.assertEqual(self.asked(menu, entry, root), ["%s/search?type=%d&query=%s" % (root, kind, sent)])

	def test_with_the_menu_an_older_server_gives(self):
		self.mock.add_xml(MOVIES, helpers.fixture("section_root_legacy.xml"))
		for menu in self.menus():
			for text, sent in TEXTS:
				entry = self.search(menu, text)[1]
				self.assertEqual(self.asked(menu, entry, MOVIES), [MOVIES + "/search?type=1&query=" + sent])

	def test_blanks_in_front_are_not_part_of_it(self):
		for menu in self.menus():
			entry = self.search(menu, u"  la vida ")[1]
			self.assertEqual(self.asked(menu, entry, MOVIES), [MOVIES + "/search?type=1&query=la%20vida"])

	def test_the_next_search_starts_from_nothing(self):
		for menu in self.menus():
			first = self.search(menu, u"one")[1]
			second = self.search(menu, u"two")[1]
			self.assertEqual(self.asked(menu, second, MOVIES), [MOVIES + "/search?type=1&query=two"])
			# the first list may still be asked for again: its own refresh does
			self.assertEqual(self.asked(menu, first, MOVIES), [MOVIES + "/search?type=1&query=one"])


class TestLeavingTheBox(_Case):

	def leave(self, menu, how):
		menu.press("ok")
		how(menu.session.box)

	def ways(self):
		def blanks(box):
			box.input.type(u"   ")
			box.go()
		return (lambda box: box.cancel()), (lambda box: box.go()), blanks

	def test_without_a_text_no_list_is_opened(self):
		for way in self.ways():
			for menu in self.menus():
				filters, index = menu.rows, menu["menu"].getIndex()
				self.mock.reset_requests()
				self.leave(menu, way)
				self.assertEqual((menu.session.lists, self.mock.requests), ([], []))
				self.assertEqual((menu.rows, menu["menu"].getIndex(), menu.closed), (filters, index, False))

	def test_not_after_a_search_either(self):
		for way in self.ways():
			for menu in self.menus():
				self.search(menu, u"matrix")
				self.leave(menu, way)
				self.assertEqual(len(menu.session.lists), 1)

	def test_exit_leaves_the_menu_as_if_there_had_been_no_box(self):
		for way in self.ways():
			for menu in self.menus():
				self.leave(menu, way)
				self.leave(menu, way)
				self.check_exits(menu)

	def test_exit_leaves_the_menu_the_same_after_a_search(self):
		for menu in self.menus():
			self.search(menu, u"one")
			self.search(menu, u"two")
			self.check_exits(menu)

	def check_exits(self, menu):
		self.assertEqual(menu.menuStep, 1)
		menu.press("exit")
		self.assertEqual((menu.rows, menu["menu"].getIndex(), menu.closed), (self.sections, self.sections.index("Films"), False))
		menu.press("exit")
		self.assertTrue(menu.closed)


if __name__ == "__main__":
	unittest.main()
