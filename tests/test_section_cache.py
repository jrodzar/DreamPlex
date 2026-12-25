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

The stamp was "updatedAt" alone, and a server does not move that one when a
title is added: one read in 2026-12 had sections with an "updatedAt" of the
year before and titles added that same morning. What it had moved was
"scannedAt", with each scan, and "contentChangedAt". The three are compared
now, so a scan that finds nothing new asks for "All Movies" once more.

Through plex.tv a section comes with one "updatedAt", plex.tv's own, which had
not moved with those titles either. There the three are asked of the server of
the section, in the list the plugin already asks it for. plex.tv's is not
compared: read again the day after, it was the "scannedAt" of the server, come
some hours after the scan. Beside the three it asked for "All Movies" a second
time, for a scan that had been asked for already.

The stamps were read on a real server. The rest is reproduced offline: it has
not been seen against one.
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
	from tests.plextvmock import PlexTv
	from tests.test_main_menu_autostart import _class_node, _compile_methods
except ImportError:  # direct invocation from the tests directory
	import helpers
	from plexmock import MockPMS
	from plextvmock import PlexTv
	from test_main_menu_autostart import _class_node, _compile_methods

helpers.setup_environment()

import src.DP_PlexLibrary as plex_library
from src.DPH_Singleton import Singleton

LIB_MAIN = os.path.join(helpers.REPO_ROOT, "src", "DP_LibMain.py")
FILMS = "/library/sections/1"
AT_PLEX_TV = "/pms/system/library/sections"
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
	"""A server that stamps a section with "updatedAt" and nothing else."""

	# what the server says of when its section changed, and what of it moves
	# when the section does
	STAMPS = {"updatedAt": 5}
	MOVING = ("updatedAt",)

	def setUp(self):
		self.mock = MockPMS().start()
		self.addCleanup(self.mock.stop)
		self.stamps = dict(self.STAMPS)
		self.moves()
		self.mock.add_xml(FILMS, '<MediaContainer size="0"/>')

		self.folder = tempfile.mkdtemp()
		self.addCleanup(shutil.rmtree, self.folder)
		options = helpers.get_config().plugins.dreamplex
		for option in (options.useCache, options.cachefolderpath):
			self.addCleanup(setattr, option, "value", option.value)
		options.cachefolderpath.value = self.folder + "/"

	def changes(self):
		"""The section changes on the server."""
		self.moves(*self.MOVING)

	def moves(self, *names):
		for name in names:
			self.stamps[name] += 1
		stamps = "".join(' %s="%d"' % stamp for stamp in sorted(self.stamps.items()))
		self.mock.add_xml("/library/sections", '<MediaContainer size="1"><Directory key="1" type="movie" title="Films" uuid="films"%s/></MediaContainer>' % stamps)

	def library(self, useCache=True):
		return helpers.make_plex_instance(self.mock, useCache=useCache)

	def enter(self, plex=None):
		"""The server is entered: the lists of its section, by their key."""
		plex = plex or self.library()
		Singleton().getPlexInstance(plex)
		section = [row[3] for row in plex.getAllSections() if row[3].get("isSectionRoot")][0]
		return dict((row[3]["key"], row[3]) for row in plex.getSectionFilter(section))

	def saved(self):
		return [name for name in os.listdir(self.folder) if name.startswith("films")]

	def stamp_file(self):
		return os.path.join(self.folder, "sections.cache")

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
		self.assertEqual(self.saved(), [])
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

	def test_each_stamp_counts_by_itself(self):
		for name in sorted(self.stamps):
			self.open(self.enter()["all"], EVERYTHING[:2])
			self.moves(name)
			self.assertEqual(self.open(self.enter()["all"], EVERYTHING), EVERYTHING, name)
			self.assertEqual(self.open(self.enter()["all"], ["not asked for"]), EVERYTHING, name)
			self.assertEqual(self.mock.requests, [], name)
			self.forget()

	def test_a_change_during_the_visit_is_seen(self):
		"""The lists of the server are asked for again without leaving it."""
		plex = self.library()
		self.open(self.enter(plex)["all"], EVERYTHING[:2])
		self.changes()
		self.assertEqual(self.open(self.enter(plex)["all"], EVERYTHING), EVERYTHING)
		self.assertEqual(self.open(self.enter(plex)["all"], ["not asked for"]), EVERYTHING)
		self.assertEqual(self.mock.requests, [])

	def test_a_section_that_changed_and_is_not_listed_loses_its_file_too(self):
		"""The menu asks for the sections of one kind: the others are stamped as well."""
		self.open(self.enter()["all"], EVERYTHING[:2])
		self.changes()
		plex = self.library()
		Singleton().getPlexInstance(plex)
		self.assertEqual([row for row in plex.getAllSections(myFilter="tvshow") if row[3].get("isSectionRoot")], [])
		self.assertEqual(self.saved(), [])
		self.assertEqual(self.open(self.enter()["all"], EVERYTHING), EVERYTHING)

	def test_the_stamps_of_an_earlier_version_are_not_trusted(self):
		"""Up to 2.3.28 "updatedAt" was all that was saved, and the file of the
		section can be of long before: it is asked for once after the update."""
		self.open(self.enter()["all"], EVERYTHING[:2])
		with open(self.stamp_file(), "rb") as saved:
			stamps = pickle.load(saved)
		self.assertEqual(list(stamps), ["films"])
		for section in stamps.values():
			del section["stamp"]
		with open(self.stamp_file(), "wb") as saved:
			pickle.dump(stamps, saved, 2)

		self.assertEqual(self.open(self.enter()["all"], EVERYTHING), EVERYTHING)
		self.assertEqual(self.open(self.enter()["all"], ["not asked for"]), EVERYTHING)
		self.assertEqual(self.mock.requests, [])

	def test_an_earlier_version_can_still_read_the_stamps(self):
		"""It does int() on "updatedAt": going back to it must not break it."""
		self.enter()
		with open(self.stamp_file(), "rb") as saved:
			stamps = pickle.load(saved)
		int(stamps["films"]["updatedAt"])

	def forget(self, start=""):
		for name in os.listdir(self.folder):
			if name.startswith(start):
				os.remove(os.path.join(self.folder, name))


class TestAServerThatStampsItsScans(TestTheFileOfASection):
	"""What a server did when it was read: "updatedAt" stays where it was."""

	STAMPS = {"updatedAt": 5, "scannedAt": 50, "contentChangedAt": 500}
	MOVING = ("scannedAt", "contentChangedAt")


class TestThroughPlexTv(TestAServerThatStampsItsScans):
	"""plex.tv lists the sections; the stamps of one are those of its server."""

	# the path of a section as plex.tv gives it: a name the server does not know
	PATH = "0123abcd"

	def setUp(self):
		super(TestThroughPlexTv, self).setUp()
		self.addCleanup(setattr, plex_library, "HTTPSConnection", plex_library.HTTPSConnection)
		plex_library.HTTPSConnection = self.plextv = PlexTv()
		option = helpers.get_config().plugins.dreamplex.summerizeServers
		self.addCleanup(setattr, option, "value", option.value)
		option.value = False
		self.announces(100)

	def announces(self, stamp):
		"""What plex.tv says of the section."""
		self.plextv.answers[(AT_PLEX_TV, "token")] = (
			'<MediaContainer size="1"><Directory serverName="Home" address="%s" port="%d" accessToken="of-the-server" serverVersion="1.40.0.1" '
			'title="Films" type="movie" key="%s" path="%s" uuid="films" updatedAt="%d"/></MediaContainer>') % (self.mock.host, self.mock.port, self.PATH, self.PATH, stamp)

	def library(self, useCache=True):
		return helpers.make_plex_instance(self.mock, useCache=useCache, connectionType="2", myplexUsername="someone", myplexPassword="made up", myplexToken="token")

	def lists_asked_of_the_server(self):
		return len(self.mock.requests_for("/library/sections"))

	def test_the_stamp_of_plex_tv_does_not_count(self):
		"""It moves by itself, hours after the scan it is of: the list stays."""
		self.open(self.enter()["all"], EVERYTHING)
		self.announces(101)
		entry = self.enter()["all"]
		self.assertEqual(self.saved(), ["films_movie_all.cache"])
		self.assertEqual(self.open(entry, ["not asked for"]), EVERYTHING)
		self.assertEqual(self.mock.requests, [])

	def test_a_scan_is_asked_for_once_and_not_again_when_plex_tv_tells_of_it(self):
		self.open(self.enter()["all"], EVERYTHING[:2])
		self.changes()
		self.assertEqual(self.open(self.enter()["all"], EVERYTHING), EVERYTHING)
		self.announces(101)
		self.assertEqual(self.open(self.enter()["all"], ["not asked for"]), EVERYTHING)
		self.assertEqual(self.mock.requests, [])

	def test_the_server_is_asked_for_its_stamps_each_time(self):
		plex = self.library()
		self.mock.reset_requests()
		plex.getAllSections()
		plex.getAllSections()
		self.assertEqual(self.lists_asked_of_the_server(), 2)

	def test_with_the_cache_off_the_server_is_asked_as_before(self):
		"""Once for the paths of its sections, and that is all."""
		plex = self.library(useCache=False)
		self.mock.reset_requests()
		plex.getAllSections()
		plex.getAllSections()
		self.assertEqual(self.lists_asked_of_the_server(), 0 if self.PATH.startswith("/") else 1)
		self.assertEqual(os.listdir(self.folder), [])


class TestThroughPlexTvAsItAnsweredOnce(TestThroughPlexTv):
	"""plex.tv gave the path the server knows: it was not asked for its sections."""

	PATH = FILMS

	def test_a_server_that_does_not_say_is_asked_and_keeps_its_file(self):
		"""Whether the section changed cannot be told: its list is asked for,
		and the one that was saved is still the one of the stamp that was."""
		self.open(self.enter()["all"], EVERYTHING[:2])
		listing = self.mock.httpd.routes["/library/sections"]
		self.mock.add_error("/library/sections", 500)
		entry = self.enter()["all"]
		self.assertEqual(entry["source"], "plex")
		self.assertEqual(self.open(entry, EVERYTHING), EVERYTHING)
		self.assertEqual(self.saved(), ["films_movie_all.cache"])

		self.mock.httpd.routes["/library/sections"] = listing
		self.assertEqual(self.open(self.enter()["all"], ["not asked for"]), EVERYTHING[:2])
		self.assertEqual(self.mock.requests, [])


if __name__ == "__main__":
	unittest.main()
