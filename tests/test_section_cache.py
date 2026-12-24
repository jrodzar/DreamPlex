# -*- coding: utf-8 -*-
"""The file of a section holds the whole section, and no other list of it.

With "Use Cache for Sections" on, as it comes, "All Movies" is read from a file
while the section has not changed. The file was written by whichever list of
the section was opened first, or refreshed: open the search or the unwatched
first and the next visit to the server showed that list as "All Movies". The
search never found a thing, so what it left there was an empty list.

The file is of the section as it was when it was asked for. The server stamps
a section when it changes, and the plugin saves the new stamp on entering the
server, before any list is asked for: the file of the stamp before has to go
then, or it is read as if it were of the new one.

An update of the plugin has to get rid of such a file by itself: an empty "All
Movies" closes its screen, so there is no refreshing it. For the same reason an
empty answer is not saved: it is also what a server that fails looks like.
"""
from __future__ import absolute_import

import os
import pickle
import shutil
import tempfile
import unittest

try:
	from tests import helpers
	from tests.plexmock import MockPMS
	from tests.test_main_menu_autostart import _class_node, _compile_methods
except ImportError:  # direct invocation from the tests directory
	import helpers
	from plexmock import MockPMS
	from test_main_menu_autostart import _class_node, _compile_methods

helpers.setup_environment()

from src.DPH_Singleton import Singleton

LIB_MAIN = os.path.join(helpers.REPO_ROOT, "src", "DP_LibMain.py")
FILMS = "/library/sections/1"
EVERYTHING = ["Alien", "Brazil", "Casablanca"]


def _films(titles):
	return '<MediaContainer size="%d">%s</MediaContainer>' % (len(titles), "".join(
		'<Video ratingKey="%d" key="/library/metadata/%d" type="movie" title="%s"><Media/></Video>' % (key, key, title)
		for key, title in enumerate(titles)))


def _library():
	"""The methods of DP_LibMain: the module cannot be imported here, it pulls
	in the player and InfoBarGenerics."""
	namespace = {"os": os, "pickle": pickle, "Singleton": Singleton, "config": helpers.get_config(), "printl": lambda *args: None}
	methods = _compile_methods(LIB_MAIN, _class_node(LIB_MAIN, "DP_LibMain"), namespace)
	del methods["__init__"]
	return type("_Library", (object,), methods)()


class TestTheFileOfASection(unittest.TestCase):

	def setUp(self):
		self.mock = MockPMS().start()
		self.addCleanup(self.mock.stop)
		self.stamp = 5
		self.changes(0)
		self.mock.add_xml(FILMS, '<MediaContainer size="0"/>')

		self.folder = tempfile.mkdtemp()
		self.addCleanup(shutil.rmtree, self.folder)
		options = helpers.get_config().plugins.dreamplex
		for option in (options.useCache, options.cachefolderpath):
			self.addCleanup(setattr, option, "value", option.value)
		options.cachefolderpath.value = self.folder + "/"

	def changes(self, by=1):
		"""The section changes on the server."""
		self.stamp += by
		self.mock.add_xml("/library/sections", '<MediaContainer size="1"><Directory key="1" type="movie" title="Films" uuid="films" updatedAt="%d"/></MediaContainer>' % self.stamp)

	def enter(self):
		"""The server is entered: the lists of its section, by their key."""
		plex = helpers.make_plex_instance(self.mock, useCache=True)
		Singleton().getPlexInstance(plex)
		section = [row[3] for row in plex.getAllSections() if row[3].get("isSectionRoot")][0]
		return dict((row[3]["key"], row[3]) for row in plex.getSectionFilter(section))

	def open(self, entry, titles, forceUpdate=False):
		"""A list is opened, and these are the films the server has for it."""
		return self.titles(self.load(entry, titles, forceUpdate))

	def load(self, entry, titles, forceUpdate=False):
		"""titles is None: the server fails."""
		for path in (FILMS + "/all", FILMS + "/search"):
			if titles is None:
				self.mock.add_error(path, 500)
			else:
				self.mock.add_xml(path, _films(titles))
		self.mock.reset_requests()
		return _library().loadLibraryData(entry, forceUpdate)

	def titles(self, library):
		return [str(row[0]) for row in library[0]]

	def parts(self):
		"""The lists that are not the whole section, and what they show."""
		for key, query in (("search?type=1", "&query=brazil"), ("all?unwatched=1", "")):
			for titles in (["Brazil"], []):
				yield key, query, titles

	def test_another_list_opened_first_does_not_become_it(self):
		for key, query, titles in self.parts():
			for forceUpdate in (False, True):
				entry = self.enter()[key]
				entry["contentUrl"] += query
				self.assertEqual(self.open(entry, titles, forceUpdate), titles)
				self.assertEqual(self.open(self.enter()["all"], EVERYTHING), EVERYTHING, (key, titles, forceUpdate))
				self.forget()

	def test_another_list_refreshed_does_not_become_it(self):
		for key, query, titles in self.parts():
			self.open(self.enter()["all"], EVERYTHING)
			entry = self.enter()[key]
			entry["contentUrl"] += query
			self.assertEqual(self.open(entry, titles, forceUpdate=True), titles)
			self.assertEqual(self.open(self.enter()["all"], EVERYTHING), EVERYTHING, (key, titles))
			self.forget()

	def test_the_whole_section_still_comes_from_it(self):
		self.assertEqual(self.open(self.enter()["all"], EVERYTHING), EVERYTHING)
		self.assertEqual(self.open(self.enter()["all"], ["not asked for"]), EVERYTHING)
		self.assertEqual(self.mock.requests, [])

	def test_a_refresh_of_the_whole_section_still_writes_it(self):
		self.open(self.enter()["all"], EVERYTHING[:1])
		self.assertEqual(self.open(self.enter()["all"], EVERYTHING, forceUpdate=True), EVERYTHING)
		self.assertEqual(self.open(self.enter()["all"], ["not asked for"]), EVERYTHING)

	def test_a_section_that_changed_is_asked_for_and_saved_again(self):
		self.open(self.enter()["all"], EVERYTHING[:2])
		self.changes()
		self.assertEqual(self.open(self.enter()["all"], EVERYTHING), EVERYTHING)
		self.assertEqual(self.open(self.enter()["all"], ["not asked for"]), EVERYTHING)
		self.assertEqual(self.mock.requests, [])

	def test_a_section_that_changed_is_asked_for_whenever_it_is_opened(self):
		"""The server is entered and "All" is not opened: the new stamp is saved."""
		self.open(self.enter()["all"], EVERYTHING[:2])
		self.changes()
		entry = self.enter()["all?unwatched=1"]
		self.assertEqual([name for name in os.listdir(self.folder) if name.startswith("films")], [])
		self.assertEqual(self.open(entry, EVERYTHING[2:]), EVERYTHING[2:])
		self.assertEqual(self.open(self.enter()["all"], EVERYTHING), EVERYTHING)
		self.assertEqual(self.open(self.enter()["all"], ["not asked for"]), EVERYTHING)

	def test_a_section_that_has_not_changed_keeps_its_file(self):
		self.open(self.enter()["all"], EVERYTHING)
		self.enter()
		self.enter()
		self.assertEqual(self.open(self.enter()["all"], ["not asked for"]), EVERYTHING)
		self.assertEqual(self.mock.requests, [])

	def test_a_file_of_an_earlier_version_is_not_read(self):
		self.enter()
		for titles in ([], EVERYTHING[:1]):
			saved = self.load(self.enter()["all"], titles)
			self.forget("films")
			with open(os.path.join(self.folder, "films_movie.cache"), "wb") as old:
				pickle.dump(saved, old, 2)

			entry = self.enter()["all"]
			self.assertEqual(entry["source"], "cache")
			self.assertEqual(self.open(entry, EVERYTHING), EVERYTHING, titles)
			self.assertFalse(os.path.exists(old.name))
			self.assertEqual(self.open(self.enter()["all"], ["not asked for"]), EVERYTHING, titles)
			self.assertEqual(self.mock.requests, [])
			self.forget("films")

	def test_a_server_that_fails_does_not_leave_an_empty_section(self):
		for forceUpdate in (False, True):
			if forceUpdate:
				self.open(self.enter()["all"], EVERYTHING[:1])
			self.assertEqual(self.open(self.enter()["all"], None, forceUpdate), [])
			self.assertEqual(self.open(self.enter()["all"], EVERYTHING), EVERYTHING, forceUpdate)
			self.assertEqual(self.open(self.enter()["all"], ["not asked for"]), EVERYTHING, forceUpdate)
			self.forget()

	def test_an_empty_section_is_asked_for_each_time(self):
		self.assertEqual(self.open(self.enter()["all"], []), [])
		self.assertEqual(self.open(self.enter()["all"], []), [])
		self.assertEqual(len(self.mock.requests), 1)

	def forget(self, start=""):
		for name in os.listdir(self.folder):
			if name.startswith(start):
				os.remove(os.path.join(self.folder, name))


if __name__ == "__main__":
	unittest.main()
