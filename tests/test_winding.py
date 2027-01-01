# -*- coding: utf-8 -*-
"""PAUSE, OK and STOP in the middle of a fast forward or a rewind.

Seen on one receiver, OpenATV 7.6.0 and 6.4 (2026-12-30), at 2x: PAUSE without
PLAY before it, and then the title started all over again, at the second press
of the key that resumes. The first one did nothing. OK left the title without
sound, and STOP left the box without it outside the player.

Seen, found and fixed by the DreamFin fork, which shares this player, with its
own plugin; its fix and its tests are ported here. Not seen on a receiver with
this one.

The image and its service are modelled here from their code, read in 6.4, 7.6
and 8.0 (InfoBarGenerics, servicemp3): a model of what they do, not them.
"""
from __future__ import absolute_import

import ast
import os
import unittest

try:
	from tests import helpers
	from tests.test_main_menu_autostart import _class_node
	from tests.test_session_reports import PlayerCase, _InfoBarSeek
except ImportError:  # direct invocation from the tests directory
	import helpers
	from test_main_menu_autostart import _class_node
	from test_session_reports import PlayerCase, _InfoBarSeek


def _list_count():
	"""listCount as the player's own __init__ works it out: put by hand here,
	as a number of titles, it hid that it is the index of the last one."""
	path = os.path.join(helpers.REPO_ROOT, "src", "DP_Player.py")
	for node in ast.walk(_class_node(path, "DP_Player")):
		if isinstance(node, ast.Assign) and getattr(node.targets[0], "attr", None) == "listCount":
			value = compile(ast.Expression(body=node.value), path, "eval")
			return lambda player: eval(value, {"self": player, "len": len})
	raise AssertionError("no listCount in DP_Player")


LIST_COUNT = _list_count()


class _Service(object):
	"""Where the picture is, and where the service thinks it is: that is the
	answer it gave last, and paused it answers second zero (measured, 7.6.0,
	2026-12-12). Changing the speed is a jump to there; a pause at normal speed
	ends without one."""

	def __init__(self, at):
		self.at = self.known = at
		self.speed, self.paused = 1, False

	def play(self, seconds):
		if not self.paused:
			self.at += seconds * self.speed

	def position(self):
		self.known = 0 if self.paused else self.at
		return (0, self.known * 90000)

	def setSpeed(self, speed):
		if speed != self.speed:
			self.at, self.speed = self.known, speed
		self.paused = False

	def pause(self):
		self.paused = True
		self.position()  # the infobar asks all the time


class _InfoBarSeekThatWinds(_InfoBarSeek):
	"""With the settings of the image as they come: 2x and 4x by the service,
	8x and more, and every rewind, by jumps of a timer."""

	SPEEDS = [2, 4, 8, 16, 32, 64, 128]

	def __init__(self):
		_InfoBarSeek.__init__(self)
		self.seekAction, self.LastseekAction = 0, False
		self.muted, self.jumps = False, 0
		self.service = _Service(600)

	def setSeekState(self, state):
		if state[0]:
			self.service.pause()
		else:
			self.service.setSpeed(state[1] or 1)
		return _InfoBarSeek.setSeekState(self, state)

	def doPause(self, pause):
		self.muted = pause

	def seekFwd(self):
		self.LastseekAction = True
		self.doPause(True)
		self.seekAction = [speed for speed in self.SPEEDS if speed > self.seekAction][0]
		self.setSeekState((0, self.seekAction, 0, ">> %dx" % self.seekAction) if self.seekAction <= 4 else self.SEEK_STATE_PLAY)

	def seekBack(self):
		self.LastseekAction = True
		self.doPause(True)
		self.seekAction = -[speed for speed in self.SPEEDS if speed > -self.seekAction][0]

	def tick(self):
		"""The timer of the image. A pause stops it."""
		if self.LastseekAction and self.seekstate != self.SEEK_STATE_PAUSE:
			if self.seekAction > 4 or self.seekAction < 0:
				self.jumps += 1
				self.service.at = self.service.known = self.service.at + self.seekAction
			elif self.seekAction == 0:
				self.LastseekAction = False
				self.doPause(False)
				self.setSeekState(self.SEEK_STATE_PLAY)

	SEEK_STATE_EOF = (1, 0, 0, "END")

	def evEOF(self, seekable=True, first="image"):
		"""The title is over: the image and the plugin both hear of it."""
		for who in ("image", "plugin") if first == "image" else ("plugin", "image"):
			if who == "plugin":
				getattr(self, "__evEOF")()
			else:
				self.imageEOF(seekable)

	def imageEOF(self, seekable):
		seekstate = self.seekstate
		if seekstate != self.SEEK_STATE_PAUSE:
			self.seekstate = self.SEEK_STATE_EOF
		if seekstate not in (self.SEEK_STATE_PLAY, self.SEEK_STATE_PAUSE) and seekable:
			self.doEofInternal(True)
		self.doEofInternal(seekstate == self.SEEK_STATE_PLAY)

	def playpauseService(self):
		"""PLAY, and PLAY/PAUSE."""
		if self.seekAction != 0:
			self.seekAction = 0
			self.doPause(False)
		elif self.seekstate == self.SEEK_STATE_PLAY:
			self.pauseService()
		else:
			self.unPauseService()


class _WindingCase(PlayerCase):

	SEEK = _InfoBarSeekThatWinds

	def setUp(self):
		PlayerCase.setUp(self)
		self.player.playbackType = "0"
		type(self.player).getPlayPosition = lambda player: player.service.position()
		self.service = self.player.service

	def forward(self, presses):
		"""FFWD pressed so many times, and ten seconds of it. The service was
		asked where it is at the half."""
		for _ in range(presses):
			self.player.seekFwd()
		self.wind()

	def back(self, presses):
		for _ in range(presses):
			self.player.seekBack()
		self.wind()

	def wind(self):
		self.service.play(5)
		self.player.tick()
		self.player.getPlayPosition()
		self.service.play(5)

	def assertPlaysOn(self, message=None):
		self.assertEqual(self.player.seekstate, self.player.SEEK_STATE_PLAY, message)
		self.assertEqual((self.service.speed, self.service.paused), (1, False), message)
		self.assertFalse(self.player.muted, "without sound")
		jumps = self.player.jumps
		self.player.tick()
		self.assertEqual(self.player.jumps, jumps, "it goes on winding")


class TestTheModel(_WindingCase):
	"""What was seen on the receiver, with the keys going straight to the image."""

	def test_a_pause_at_2x_ends_at_the_beginning_at_the_second_press(self):
		self.forward(1)

		_InfoBarSeek.pauseService(self.player)
		self.assertEqual(self.service.at, 620)
		self.player.playpauseService()
		self.assertTrue(self.service.paused)
		self.player.playpauseService()

		self.assertFalse(self.service.paused)
		self.assertEqual(self.service.at, 0)

	def test_a_pause_at_normal_speed_does_not(self):
		self.service.play(30)

		_InfoBarSeek.pauseService(self.player)
		self.player.playpauseService()

		self.assertEqual((self.service.at, self.service.paused), (630, False))


class TestPauseWhileWinding(_WindingCase):

	def pause_and_resume(self, resume):
		self.player.pauseService()

		stopped = self.service.at
		self.assertTrue(self.service.paused)
		self.assertEqual(self.player.seekstate, self.player.SEEK_STATE_PAUSE)
		self.assertFalse(self.player.muted)

		self.later(60)
		self.player.updateTimeline()  # a paused playback goes on being reported
		resume()

		self.assertEqual(self.service.at, stopped, "it did not go on where it was")
		self.assertPlaysOn("not at the first press")
		return stopped

	def test_at_2x_it_goes_on_where_it_was(self):
		for resume in (self.player.playpauseService, self.player.unPauseService):
			self.setUp()
			self.forward(1)
			self.assertEqual(self.pause_and_resume(getattr(self.player, resume.__name__)), 620)

	def test_at_4x(self):
		self.forward(2)
		self.assertEqual(self.pause_and_resume(self.player.playpauseService), 640)

	def test_at_8x(self):
		self.forward(3)
		self.assertEqual(self.pause_and_resume(self.player.playpauseService), 618)

	def test_winding_back(self):
		self.back(1)
		self.assertEqual(self.pause_and_resume(self.player.playpauseService), 608)

	def test_the_server_hears_where_it_stopped(self):
		self.forward(1)
		self.player.pauseService()

		self.reports.deliver()
		self.assertEqual(self.said(), [("paused", "session-A", 620)])

	def test_resume_as_before_the_pause_plays(self):
		# that setting of the image: before the pause there is no winding left
		self.forward(1)
		self.player.pauseService()
		self.player.resumeAtLastSpeed()

		self.assertEqual(self.service.at, 620)
		self.assertPlaysOn()

	def test_a_speed_the_image_keeps_no_note_of(self):
		# "winding by jumps" off in its settings: no seekAction, no mute. And
		# the mute of the user stays the user's
		self.player.setSeekState((0, 2, 0, ">> 2x"))
		self.player.muted = True
		self.service.play(10)

		self.player.pauseService()
		self.player.unPauseService()

		self.assertEqual((self.service.at, self.service.speed), (620, 1))
		self.assertTrue(self.player.muted)

	def test_slow_motion(self):
		self.player.setSeekState((0, 0, 8, "/8"))
		self.service.speed = 0.125
		self.service.play(80)

		self.player.pauseService()
		self.player.unPauseService()

		self.assertEqual((self.service.at, self.service.speed), (610, 1))


class TestOkWhileWinding(_WindingCase):
	"""The image sends OK to unPauseService(), also in the middle of it."""

	def test_at_2x_and_4x_the_sound_comes_back(self):
		for presses in (1, 2):
			self.setUp()
			self.forward(presses)
			self.player.unPauseService()
			self.assertPlaysOn()

	def test_at_8x_it_ends(self):
		self.forward(3)
		self.player.unPauseService()
		self.assertPlaysOn()

	def test_winding_back_it_ends(self):
		self.back(2)
		self.player.unPauseService()
		self.assertPlaysOn()


class TestStopWhileWinding(_WindingCase):

	def test_the_box_is_not_left_without_sound(self):
		for presses in (1, 3):
			self.setUp()
			self.forward(presses)
			self.player.leavePlayerConfirmed(True)
			self.assertFalse(self.player.muted)


class TestTheEndOfTheTitle(_WindingCase):
	"""At normal speed, at 2x, at 4x, by jumps and in a pause."""

	WAYS = (lambda player: None, lambda player: player.seekFwd(), lambda player: [player.seekFwd() for _ in range(2)],
		lambda player: [player.seekFwd() for _ in range(3)], lambda player: player.pauseService())

	def ends(self, way, autoPlay, index, titles=5, **eof):
		self.setUp()
		self.player.autoPlayMode = autoPlay
		self.player.currentIndex, self.player.listViewList = index, [None] * titles
		self.player.listCount = LIST_COUNT(self.player)
		self.started, self.left = [], []

		def play_media():
			self.started.append(self.player.currentIndex)
			self.player.setSeekState(self.player.SEEK_STATE_PLAY)
		self.player.playMedia = play_media
		self.player.close = lambda *args: self.left.append(args)
		way(self.player)
		self.reports.handed = []
		self.player.evEOF(**eof)

	def test_the_next_one_of_the_list_not_the_one_after(self):
		for way in self.WAYS:
			self.ends(way, True, 0)
			self.assertEqual((self.started, self.left), ([1], []))

	def test_the_last_one_of_the_list_leaves_once(self):
		self.ends(self.WAYS[1], True, 4)
		self.assertEqual((self.started, len(self.left)), ([], 1))

	def test_the_last_one_of_the_list_is_reached(self):
		"""It was not: the index of the last title passed for how many there
		are, and in a list of two nothing followed the first. Found by the
		DreamFin fork, which shares this player (2026-12-31), reading the
		code; not seen on a receiver."""
		for titles in (2, 5):
			self.ends(self.WAYS[0], True, titles - 2, titles)
			self.assertEqual((titles, self.started, self.left), (titles, [titles - 1], []))

	def test_every_title_but_the_last_has_one_after_it(self):
		for titles in range(1, 6):
			self.player.listViewList = [None] * titles
			self.player.listCount = LIST_COUNT(self.player)
			follows = []
			for self.player.currentIndex in range(titles):
				follows.append(self.player.nextPlaylistEntryAvailable())
			self.assertEqual(follows, [True] * (titles - 1) + [False])

	def test_without_a_list_it_leaves_and_tells_the_server_once(self):
		for way in self.WAYS:
			self.ends(way, False, 0)
			self.assertEqual((self.started, len(self.left)), ([], 1))
			self.assertEqual(self.reports.kinds().count("close"), 1)

	def test_a_service_that_can_not_seek_any_more_ends_too(self):
		"""The image says it only once then, with playing False."""
		self.ends(self.WAYS[1], True, 0, seekable=False)
		self.assertEqual(self.started, [1])

	def test_at_normal_speed_it_never_depends_on_what_came_before(self):
		self.ends(self.WAYS[0], True, 0)
		for _ in range(2):
			self.player.imageEOF(True)
			self.player.setSeekState(self.player.SEEK_STATE_PLAY)
		self.assertEqual(self.started, [1, 2, 3])

	def test_the_next_one_does_not_begin_winding_nor_without_sound(self):
		for way in self.WAYS[:4]:
			self.ends(way, True, 0)
			self.assertPlaysOn()

	def test_nor_when_a_key_asks_for_another_title(self):
		for move, title in (("playNextEntry", 2), ("playPreviousEntry", 0)):
			for way in self.WAYS[:4]:
				self.ends(self.WAYS[0], True, 0)
				way(self.player)
				getattr(self.player, move)()
				self.assertEqual(self.started, [1, title])
				self.assertPlaysOn()

	def test_every_title_ends_by_itself(self):
		for first in ("image", "plugin"):
			for way in self.WAYS:
				self.ends(self.WAYS[1], True, 0, first=first)
				way(self.player)
				self.player.evEOF(first=first)
				self.assertEqual((self.started, self.left), ([1, 2], []))


class TestNotWinding(_WindingCase):
	"""The mute of the user is not ours to end."""

	def setUp(self):
		_WindingCase.setUp(self)
		self.player.muted = True

	def test_a_pause(self):
		self.player.pauseService()
		self.player.unPauseService()
		self.assertTrue(self.player.muted)

	def test_ok(self):
		self.player.unPauseService()
		self.assertTrue(self.player.muted)

	def test_paused_already_it_does_not_play_in_between(self):
		self.player.pauseService()
		states = []
		self.player.onPlayStateChanged.append(states.append)
		self.player.pauseService()
		self.assertEqual(states, [self.player.SEEK_STATE_PAUSE])

	def test_stop(self):
		self.player.leavePlayerConfirmed(True)
		self.assertTrue(self.player.muted)


class TestAnImageThatOnlyPlaysFaster(PlayerCase):
	"""One without seekAction, LastseekAction and doPause()."""

	def test_pause_ok_and_stop(self):
		self.player.setSeekState((0, 2, 0, ">> 2x"))
		self.player.pauseService()
		self.assertEqual((self.player.seekstate, self.player.lastseekstate), (self.player.SEEK_STATE_PAUSE, self.player.SEEK_STATE_PLAY))

		self.player.unPauseService()
		self.assertEqual(self.player.seekstate, self.player.SEEK_STATE_PLAY)
		self.player.leavePlayerConfirmed(True)
		self.assertFalse(hasattr(self.player, "seekAction"))


if __name__ == "__main__":
	unittest.main()
