# -*- coding: utf-8 -*-
"""Every key of a library view while a list is on its way.

A list is asked of the server in a thread, and the keys keep working
meanwhile. Some of them took for granted that the list was there:

- while the first list loads, OK, YELLOW and key 1 raised (whether the
  selected title was watched is only worked out once there is one), and so
  did VIDEO, AUDIO and TEXT, which read the selected row, and a letter of the
  filter, which had no list to filter;
- a second OK before the answer sent a second request and counted a second
  level, and the EXIT after it looked for a level that was never saved;
- EXIT before the answer went back one level, as it should, and then the
  answer came and was shown, and saved, as the list of that level.

An exception in a key is a crash of enigma2, or its "Error" dialog from
OpenATV 7.6 on. So these tests do not press the keys someone thought of: they
take every key out of the view's own key tables, press it on each of the four
levels of the color buttons, and press it both while the first list loads and
while a list below it does.

DP_View cannot be imported offline, so the real methods are compiled out of
the source and run on a stand-in for the screen, as test_letter_filter does.

Found, fixed and tested by the DreamFin fork, which shares these screens
(2026-12-31), on a PC; its fix and its tests are ported here.
"""
from __future__ import absolute_import

import ast
import os
import unittest

try:
	from tests import helpers
	from tests.test_main_menu_autostart import _class_node, _compile_methods
except ImportError:  # direct invocation from the tests directory
	import helpers
	from test_main_menu_autostart import _class_node, _compile_methods

SRC = os.path.join(helpers.REPO_ROOT, "src")

PENDING = []  # (work, onDone) handed to runInThread and not answered yet
LOGGED = []  # warnings and errors the code under test logged


def _printl(string, parent=None, dmode="U", *args, **kwargs):
	if dmode in ("W", "E"):
		LOGGED.append(str(string))


def _later(work, onDone, screen=None):
	"""runInThread(): the answer comes when the test hands it over, and not to
	a screen that was closed meanwhile."""
	PENDING.append((work, onDone, screen))


class _Off(object):
	"""A configuration where every switch is off."""
	value = False

	def __getattr__(self, name):
		return _Off()


class _Anything(object):
	"""A dialog or a screen class, as far as opening one goes."""
	TYPE_INFO = TYPE_ERROR = TYPE_YESNO = 0

	def __init__(self, *args, **kwargs):
		pass


class _NumericalTextInput(object):

	@staticmethod
	def timeout(screen):
		pass


class _Timer(object):

	def __init__(self):
		self.callback = []

	def start(self, *args):
		pass

	stop = start


class _Backend(object):
	http = "http"

	def getMediaOptionsToPlay(self, *args, **kwargs):
		return (0, [], "server")

	def getAudioById(self, server, media_id):
		return []

	getSubtitlesById = getAudioById

	def doRequest(self, url):
		pass


class _Singleton(object):

	def getPlexInstance(self, instance=None):
		return _Backend()


NAMESPACE = {"printl": _printl, "_": lambda text: text, "PY2": False, "os": os, "config": _Off(),
	"runInThread": _later, "fireAndForget": lambda job: job(), "Singleton": _Singleton, "eTimer": _Timer,
	"MessageBox": _Anything, "ChoiceBox": _Anything, "Plugin": _Anything, "DP_Player": _Anything,
	"DPS_Server": _Anything, "DPS_Settings": _Anything, "NumericalTextInput": _NumericalTextInput,
	"encodeThat": str, "loadPicture": lambda path: path, "fileExists": os.path.exists,
	"defaultSkinsFolderPath": "", "durationToTime": str, "getLiveTv": lambda: None}


class _ViewCauses(object):
	ON_CLOSED_CAUSE_CHANGE_VIEW = 1


NAMESPACE["DP_View"] = _ViewCauses


def _keys(node):
	"""{key: name of the method} out of the ActionMaps a class sets up."""
	keys = {}
	for item in ast.walk(node):
		if not isinstance(item, ast.Dict):
			continue
		for key, value in zip(item.keys, item.values):
			name = getattr(key, "value", None) or getattr(key, "s", None)
			if isinstance(value, ast.Tuple) and value.elts and isinstance(value.elts[0], ast.Attribute):
				keys[name] = value.elts[0].attr
	return keys


def _defaults(node):
	"""The plain values a class starts with."""
	values = {}
	for statement in node.body:
		if isinstance(statement, ast.Assign):
			try:
				value = ast.literal_eval(statement.value)
			except ValueError:
				continue
			for target in statement.targets:
				values[target.id] = value
	return values


KEYS = {}
_body = {}
for _file, _name in (("DPH_ScreenHelper.py", "DPH_ScreenHelper"), ("DPH_ScreenHelper.py", "DPH_MultiColorFunctions"),
		("DPH_ScreenHelper.py", "DPH_Filter"), ("DP_View.py", "DP_View")):
	_node = _class_node(os.path.join(SRC, _file), _name)
	_body.update(_defaults(_node))
	_body.update((name, method) for name, method in _compile_methods(os.path.join(SRC, _file), _node, NAMESPACE).items() if name != "__init__")
	if _name in ("DPH_Filter", "DP_View"):
		KEYS.update(_keys(_node))

# what the view does to the pictures and the texts of the selected row, the
# parts each kind of library has of its own, and "use for Mapping", which has
# its own tests (test_mappings_xml): not what is looked at here
for _name in ("useForMappingHelper", "handlePictures", "resetBackdropImage", "resetCurrentImages", "loadFullDetailIfNeeded", "processSubViewElements"):
	_body[_name] = lambda self, *args, **kwargs: None
# ... of which this one is common to all of them
_body["_refresh"] = lambda self: self.setMediaFunctions()


class _Widget(object):
	text = None

	def setText(self, text):
		self.text = text

	def getText(self):
		return self.text or ""

	def getVisible(self):
		return 1

	def __getattr__(self, name):
		return lambda *args, **kwargs: None


class _Listbox(_Widget):
	"""enigma2's: a new list keeps the cursor's index, cut to its length."""

	def __init__(self):
		self.list, self.index = [], 0

	def setList(self, entries):
		self.list, self.index = entries, min(self.index, max(len(entries) - 1, 0))

	def setIndex(self, index):
		self.index = index

	def getIndex(self):
		return self.index

	def count(self):
		return len(self.list)

	def getCurrent(self):
		return self.list[self.index] if 0 <= self.index < len(self.list) else None


class _Session(object):

	def __init__(self):
		self.opened = 0

	def open(self, *args, **kwargs):
		self.opened += 1

	def openWithCallback(self, callback, *args, **kwargs):
		self.opened += 1


class _Setting(object):

	def __init__(self, value):
		self.value = value


class _ServerConfig(object):
	loadExtraData, playbackType, useForcedSubtitles = _Setting("1"), _Setting("0"), _Setting(False)


class _Screen(object):
	"""What __init__ and the skin leave behind, before the first list."""

	def __init__(self, spinner=True):
		self.widgets = {"listview": _Listbox()}
		self.session = _Session()
		self.serverConfig = _ServerConfig()
		self.plexInstance = _Backend()
		self.colorFunctionContainer = {"red": {}, "green": {}, "yellow": {}, "blue": {}}
		self.levels = "4"
		self.currentViewName, self.itemsPerPage, self.mediaPath = "List", 5, "/tmp/"
		self.seenPic, self.unseenPic, self.startedPic = "seen", "unseen", "started"
		self.viewParams = {"settings": {}}
		self.noneDirectoryElementsList = self.directoryElementsList = ()
		self.liveTvInViews = self.startWithFilterMode = self.miniTv = False
		self.themeMusicIsRunning, self.libraryName = False, "movies"
		self.closed, self.asked, self.spinner = [], [], spinner
		self.initPlaybackMode()
		self.initColorFunctions()
		self.getViewListData()

	def __getitem__(self, name):
		return self.widgets.setdefault(name, _Widget())

	def loadLibrary(self, entryData, forceUpdate):
		"""The list below entryData; the first one for None."""
		self.asked.append(entryData)
		if entryData is None:
			return _rows("Show", "one", "two"), {}
		return _rows("Video", entryData["title"] + " 1", entryData["title"] + " 2", entryData["title"] + " 3"), {}

	def getBusyWidget(self):
		return self["busy"] if self.spinner else None

	def getBusyTextWidget(self):
		return self["busyText"] if self.spinner else None

	def getKey(self, number):
		return str(number)

	def close(self, *args):
		self.closed.append(args)


View = type("DP_View", (_Screen,), dict((name, value) for name, value in _body.items() if name not in _Screen.__dict__))


def _view_of(kind):
	"""The view of one kind of library: what it does of its own on OK and EXIT."""
	name = "DPS_View" + kind
	path = os.path.join(SRC, "DP_View%s.py" % kind)
	view = NAMESPACE[name] = type(name, (View,), {})  # first: its methods name it, in super()
	for key, method in _compile_methods(path, _class_node(path, name), NAMESPACE).items():
		if key in ("onEnter", "onLeave"):
			setattr(view, key, method)
	return view


KINDS = dict((kind, _view_of(kind)) for kind in ("Movies", "Shows", "Music", "Mixed"))


def _rows(tagType, *titles):
	return [(title, {"title": title, "ratingKey": title, "server": "server", "tagType": tagType, "type": tagType.lower(),
		"currentViewMode": "x", "nextViewMode": "x", "played": "0"}, {"itemId": title}, "unseen", "url:" + title) for title in titles]


def answer(count=None):
	"""The requests still out get their answers, the oldest first."""
	while PENDING and count != 0:
		work, onDone, screen = PENDING.pop(0)
		result = work()
		if screen is None or not screen.closed:
			onDone(result, None)
		count = None if count is None else count - 1


def requests():
	"""How many of the requests still out are for a list."""
	count = 0
	for work, _onDone, screen in PENDING:
		before = len(screen.asked)
		work()
		count += len(screen.asked) - before
		del screen.asked[before:]
	return count


def press(screen, *keys):
	for key in keys:
		getattr(screen, KEYS[key])()
		if key.isdigit() and screen.filterMode:
			screen.timeout()  # a second later the letter counts


def titles(screen):
	return [entry[0] for entry in screen["listview"].list]


def exits(screen):
	"""The lists EXIT goes back through until the view is left."""
	lists = []
	while not screen.closed and len(lists) < 9:
		press(screen, "cancel")
		if not screen.closed:
			lists.append(titles(screen))
	return lists


FIRST = ["one", "two"]
BELOW_ONE = ["one 1", "one 2", "one 3"]
BELOW_TWO = ["two 1", "two 2", "two 3"]
# the four levels of the color buttons; on the fourth the digits are letters
LEVELS = ((), ("1",), ("2",), ("3",), ("4",))
OTHER_VIEW, REFRESH = ("2", "red"), ("2", "yellow")


class _Base(unittest.TestCase):

	VIEW = View

	def setUp(self):
		del PENDING[:]
		del LOGGED[:]

	def tearDown(self):
		self.assertEqual(LOGGED, [], "the code under test swallowed an exception")

	def view(self, **kwargs):
		"""The first list still on its way."""
		self.setUp()
		return self.VIEW(**kwargs)

	def below(self, **kwargs):
		"""The first list on screen, and the one below its second row asked for."""
		screen = self.view(**kwargs)
		answer()
		screen["listview"].setIndex(1)
		screen.refresh()
		press(screen, "ok")
		return screen

	def everyKey(self):
		for level in LEVELS:
			for key in sorted(KEYS):
				yield level + (key,)

	def attempt(self, screen, keys):
		try:
			press(screen, *keys)
		except Exception as e:
			return "%s: %s: %s" % ("+".join(keys), type(e).__name__, e)
		return None


class TestEveryKey(_Base):

	def test_the_tables_are_read(self):
		"""No key can be left out of what follows by a table read wrong."""
		self.assertTrue(set("0123456789") < set(KEYS), sorted(KEYS))
		self.assertTrue({"ok", "cancel", "yellow", "video", "audio", "text", "info", "bouquet_up"} < set(KEYS), sorted(KEYS))

	def test_while_the_first_list_loads_none_raises(self):
		raised = [self.attempt(self.view(), keys) for keys in self.everyKey()]
		self.assertEqual([one for one in raised if one], [])

	def test_while_a_list_below_loads_none_raises(self):
		raised = [self.attempt(self.below(), keys) for keys in self.everyKey()]
		self.assertEqual([one for one in raised if one], [])

	def test_none_sends_a_second_request_for_a_list(self):
		"""But the one that asks for the whole library again, once there is
		one (see TestTheLibraryAskedAgain)."""
		for start in (self.view, self.below):
			for keys in self.everyKey():
				screen = start()
				press(screen, *keys)
				if keys != REFRESH or start == self.view:
					self.assertEqual((keys, requests()), (keys, 1))

	def test_and_the_first_list_comes_all_the_same(self):
		for keys in self.everyKey():
			screen = self.view()
			press(screen, *keys)
			self.assertEqual((keys, len(screen.closed)), (keys, 1 if keys[-1] == "cancel" or keys == OTHER_VIEW else 0))
			if screen.closed:
				continue
			answer()
			self.assertEqual((keys, titles(screen)), (keys, FIRST))
			self.assertEqual((keys, exits(screen)), (keys, []))

	def test_and_so_does_the_list_below(self):
		for keys in self.everyKey():
			if keys[-1] == "cancel" or keys in (OTHER_VIEW, REFRESH):
				continue
			screen = self.below()
			press(screen, *keys)
			answer()
			self.assertEqual((keys, titles(screen)), (keys, BELOW_TWO))
			self.assertEqual((keys, exits(screen)), (keys, [FIRST]))


class TestOkBeforeTheAnswer(_Base):

	def test_a_second_ok_sends_nothing_and_counts_no_level(self):
		screen = self.below()
		press(screen, "ok", "ok")
		self.assertEqual((requests(), screen.viewStep), (1, 1))
		answer()
		self.assertEqual(titles(screen), BELOW_TWO)
		self.assertEqual(exits(screen), [FIRST])

	def test_nor_does_it_play_the_title_under_the_cursor(self):
		"""OK on another row meanwhile: it waits like any other OK."""
		screen = self.below()
		screen["listview"].setIndex(0)
		press(screen, "ok")
		self.assertEqual((requests(), screen.session.opened), (1, 0))

	def test_and_once_it_came_ok_works_again(self):
		screen = self.below()
		answer()
		press(screen, "ok")
		self.assertEqual((screen.session.opened, requests()), (1, 0))


class TestExitBeforeTheAnswer(_Base):

	def test_while_the_first_list_loads_it_leaves(self):
		screen = self.view()
		press(screen, "cancel")
		answer()
		self.assertEqual((len(screen.closed), titles(screen), screen.session.opened), (1, [], 0))

	def test_while_a_list_below_loads_it_stays_on_this_one(self):
		screen = self.below()
		press(screen, "cancel")
		self.assertEqual((titles(screen), screen["listview"].index, screen.viewStep), (FIRST, 1, 0))
		answer()
		self.assertEqual((titles(screen), screen["listview"].index, screen.viewStep), (FIRST, 1, 0))
		self.assertEqual((len(screen.closed), exits(screen)), (0, []))

	def test_the_late_answer_is_not_what_ok_acts_on(self):
		"""It used to stay as the list of the level: OK opened, or played, an
		entry that was not the one on screen."""
		screen = self.below()
		press(screen, "cancel")
		answer()
		screen["listview"].setIndex(0)
		press(screen, "ok")
		answer()
		self.assertEqual(titles(screen), BELOW_ONE)
		self.assertEqual(exits(screen), [FIRST])

	def test_ok_on_another_row_only_that_answer_counts(self):
		screen = self.below()
		press(screen, "cancel")
		screen["listview"].setIndex(0)
		press(screen, "ok")
		answer(1)  # the one EXIT dropped
		self.assertEqual((titles(screen), requests()), (FIRST, 1))
		answer()
		self.assertEqual(titles(screen), BELOW_ONE)
		self.assertEqual(exits(screen), [FIRST])

	def test_a_late_no_data_neither_says_so_nor_leaves(self):
		for result, error in (((), None), (None, RuntimeError("no answer"))):
			screen = self.below()
			press(screen, "cancel")
			for _work, onDone, _screen in PENDING:
				onDone(result, error)
			self.assertEqual((len(screen.closed), screen.session.opened, titles(screen)), (0, 0, FIRST))
			del LOGGED[:]

	def test_nothing_says_loading_after_it(self):
		"""With a spinner, and on a skin without one, where the counter of the
		list is what says it."""
		for spinner in (True, False):
			screen = self.below(spinner=spinner)
			stopped = []
			screen.stopBusy = lambda: stopped.append(True)
			self.assertEqual(screen["busyText" if spinner else "total"].text, "Loading...")
			press(screen, "cancel")
			self.assertEqual((screen["total"].text, screen["pagination"].text, stopped), ("2", "1/1", [True]))


class TestTheLibraryAskedAgain(_Base):

	def test_it_drops_the_list_that_was_loading(self):
		"""YELLOW on level 2 starts over from the first list."""
		screen = self.below()
		press(screen, "2", "yellow")
		answer(1)
		self.assertEqual(titles(screen), FIRST)
		self.assertEqual(requests(), 1)
		answer()
		self.assertEqual((titles(screen), screen.viewStep), (FIRST, 0))
		self.assertEqual(exits(screen), [])


# ... and all of it again in the view of each kind of library
for _kind in sorted(KINDS):
	for _case in (TestEveryKey, TestOkBeforeTheAnswer, TestExitBeforeTheAnswer, TestTheLibraryAskedAgain):
		_name = "%sIn%s" % (_case.__name__, _kind)
		globals()[_name] = type(_name, (_case,), {"VIEW": KINDS[_kind], "__module__": __name__})
del _case


if __name__ == "__main__":
	unittest.main()
