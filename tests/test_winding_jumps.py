# -*- coding: utf-8 -*-
"""The remote during a winding by jumps: 8x and more, and every rewind.

Seen by the DreamFin fork, which shares this player, on one receiver with its
own plugin, OpenATV 7.6.0 and 6.4 (2026-12-31), at 8x over HTTP, where a jump
takes about half a second: a key pressed after 45 s waited for 28 s, and with
the fix for 0.1 s. Its fix and its tests are ported here. Not seen on a
receiver with this plugin.

Modelled here from the code of the image, read in 6.4, 7.6 and 8.0 (ebase.cpp,
InfoBarGenerics): a model of what it does, not the image. It says what the
arithmetic of the timers gives, not how a receiver behaves.
"""
from __future__ import absolute_import

import unittest

try:
	from tests.test_session_reports import _Anything
	from tests.test_winding import _InfoBarSeekThatWinds, _WindingCase
except ImportError:  # direct invocation from the tests directory
	from test_session_reports import _Anything
	from test_winding import _InfoBarSeekThatWinds, _WindingCase

REPEAT = 200  # ms between two jumps, as the image comes
JUMP = 500  # ms one takes over HTTP
STEP = 0.7  # seconds a jump moves, for each x of the speed


class _Loop(object):
	"""eMainloop: every pass runs the timers that are due and only then looks
	at the remote. What is due is measured against the time the pass began."""

	def __init__(self):
		self.now = 0
		self.timers = []
		self.keys = []  # (pressed at, what it does)
		self.waited = []  # ms each key waited for
		self.blind = []  # ms each pass took to look at the remote

	def press(self, at, key=lambda: None):
		self.keys.append((at, key))

	def run(self, until):
		while self.now < until:
			began = self.now
			while self.timers and self.timers[0].due <= began:
				self.timers.pop(0).activate()

			self.blind.append(self.now - began)
			pressed = [key for key in self.keys if key[0] <= self.now]
			if pressed:
				self.keys.remove(pressed[0])
				self.waited.append(self.now - pressed[0][0])
				pressed[0][1]()
			else:
				self.now = max(self.now, min([until] + [timer.due for timer in self.timers] + [key[0] for key in self.keys]))


class _LoopTimer(object):
	"""eTimer: a repeating one is due an interval after it was due, not after
	it ran. Started again, it counts from now."""

	def __init__(self, loop, callback):
		self.loop, self.callback = loop, callback
		self.active = False

	def start(self, ms, singleShot=False):
		if self.active:
			self.stop()
		self.active, self.interval, self.singleShot = True, ms, singleShot
		self.due = self.loop.now + ms
		self._add()

	def stop(self):
		self.active = False
		if self in self.loop.timers:
			self.loop.timers.remove(self)

	def isActive(self):
		return self.active

	def activate(self):
		if self.singleShot:
			self.active = False
		else:
			self.due += self.interval
			self._add()
		self.callback()

	def _add(self):
		self.loop.timers.append(self)
		self.loop.timers.sort(key=lambda timer: timer.due)


class _InfoBarSeekWithItsTimer(_InfoBarSeekThatWinds):

	def __init__(self):
		_InfoBarSeekThatWinds.__init__(self)
		self.loop = _Loop()
		self.activityTimer = _LoopTimer(self.loop, self.doActivityTimer)
		self.whileJumping = lambda: None
		self.length, self.duration, self.sought = (0, 10 ** 6 * 90000), 0, []
		self.setSeekState(self.SEEK_STATE_PLAY)

	def setSeekState(self, state):
		result = _InfoBarSeekThatWinds.setSeekState(self, state)
		if self.seekstate == self.SEEK_STATE_PAUSE:
			self.activityTimer.stop()
		elif self.seekstate == self.SEEK_STATE_PLAY:
			self.activityTimer.start(REPEAT, False)
		return result

	def getSeek(self):
		"""The service, as one that can seek."""
		seek = _Anything()
		seek.getPlayPosition, seek.getLength = self.service.position, lambda: self.length
		return seek

	def doSeek(self, pts):
		self.sought.append(pts)
		self.service.at = self.service.known = pts / 90000.0

	def doActivityTimer(self):
		if self.LastseekAction:
			self.DoSeekAction()

	def DoSeekAction(self):
		if self.seekAction > 4 or self.seekAction < 0:
			self.jumps += 1
			self.loop.now += JUMP
			self.service.at += self.seekAction * STEP
			self.whileJumping()
		if self.seekAction == 0:
			self.LastseekAction = False
			self.doPause(False)
			self.setSeekState(self.SEEK_STATE_PLAY)


class _JumpsCase(_WindingCase):

	SEEK = _InfoBarSeekWithItsTimer

	def setUp(self):
		_WindingCase.setUp(self)
		settings = _Anything()
		settings.seek = _Anything()
		settings.seek.withjumps_repeat_ms = _Anything()
		settings.seek.withjumps_repeat_ms.value = str(REPEAT)  # a selection: text
		settings.seek.withjumps_forwards_ms = _Anything()
		settings.seek.withjumps_forwards_ms.value = str(int(STEP * 1000))
		settings.seek.withjumps_after_ff_speed = _Anything()
		settings.seek.withjumps_after_ff_speed.value = "4"
		self.namespace["config"] = settings
		self.loop = self.player.loop
		type(self.player).getMediaDuration = lambda player: player.duration

	def as_the_image_does_it(self):
		del type(self.player).DoSeekAction

	def longest_wait(self, seconds):
		"""A key every second and a bit, for so long."""
		for at in range(300, seconds * 1000, 1100):
			self.loop.press(at)
		self.loop.run(seconds * 1000)
		return max(self.loop.waited)


class TestTheModel(_JumpsCase):
	"""What was seen on the receiver, without the player's own DoSeekAction()."""

	def setUp(self):
		_JumpsCase.setUp(self)
		self.as_the_image_does_it()

	def test_the_remote_is_looked_at_less_and_less(self):
		for _ in range(3):
			self.player.seekFwd()
		self.loop.run(120 * 1000)

		# seen (7.6.0, 2026-12-30): attended at first, then every 13 s, then not
		# for 80 s. The same shape, not the same numbers
		self.assertEqual([ms / 1000.0 for ms in self.loop.blind if ms], [0.5, 1, 2.5, 6.5, 16, 40, 100])

	def test_at_2x_it_does_not(self):
		self.player.seekFwd()
		self.assertEqual(self.longest_wait(60), 0)


class TestTheRemoteIsAttended(_JumpsCase):

	def test_from_8x_to_128x(self):
		for presses in (3, 7):
			self.setUp()
			for _ in range(presses):
				self.player.seekFwd()
			self.assertLessEqual(self.longest_wait(300), JUMP, "%dx" % self.player.seekAction)
			self.assertGreater(self.player.jumps, 300)

	def test_winding_back(self):
		for presses in (1, 7):
			self.setUp()
			for _ in range(presses):
				self.player.seekBack()
			self.assertLessEqual(self.longest_wait(300), JUMP, "%dx" % self.player.seekAction)
			self.assertGreater(self.player.jumps, 300)

	def test_a_jump_and_the_pause_of_the_image_after_it(self):
		# so the speed on the screen is not exact, and never was: it depends on
		# what a jump takes
		for _ in range(3):
			self.player.seekFwd()
		self.loop.run(70 * 1000)
		self.assertEqual(self.player.jumps, 70 * 1000 // (REPEAT + JUMP))

	def test_play_ends_it_at_once(self):
		for _ in range(3):
			self.player.seekFwd()
		self.loop.press(120 * 1000, self.player.playpauseService)
		self.loop.run(121 * 1000)

		self.assertPlaysOn()
		stopped = self.player.jumps
		self.loop.run(180 * 1000)
		self.assertEqual(self.player.jumps, stopped)


class TestTheTimerIsTheOneOfTheImage(_JumpsCase):

	def test_it_goes_on_at_its_own_pace(self):
		# it runs in normal playback too, for the display of the receiver
		for _ in range(3):
			self.player.seekFwd()
		self.loop.run(5 * 1000)
		timer = self.player.activityTimer
		self.assertEqual((timer.active, timer.interval, timer.singleShot), (True, REPEAT, False))

	def test_stopped_during_a_jump_it_stays_stopped(self):
		for _ in range(3):
			self.player.seekFwd()
		self.player.whileJumping = self.player.activityTimer.stop
		self.loop.run(5 * 1000)

		self.assertFalse(self.player.activityTimer.isActive())
		self.assertEqual(self.player.jumps, 1)


class TestTheEndIsNotPassed(_JumpsCase):
	"""Of a title of 900 s that is wound from 600 on."""

	LENGTH = 900

	def setUp(self):
		_JumpsCase.setUp(self)
		self.player.length = (0, self.LENGTH * 90000)
		self.furthest = 600

		def look():
			self.furthest = max(self.furthest, self.service.at)
		self.player.whileJumping = look

	def forward_for(self, presses, seconds):
		for _ in range(presses):
			self.player.seekFwd()
		self.loop.run(seconds * 1000)

	def test_from_8x_to_128x_it_plays_on_just_before_it(self):
		for presses in (3, 4, 5, 6, 7):
			self.setUp()
			self.forward_for(presses, 120)
			self.assertEqual(self.player.sought, [(self.LENGTH - 1) * 90000])
			self.assertLess(self.furthest, self.LENGTH - 1)
			self.assertPlaysOn()

			jumps = self.player.jumps
			self.loop.run(240 * 1000)
			self.assertEqual((self.player.jumps, len(self.player.sought)), (jumps, 1))

	def test_the_infobar_is_told(self):
		for _ in range(3):
			self.player.seekFwd()
		told = []
		self.player.onPlayStateChanged.append(told.append)
		self.loop.run(120 * 1000)
		self.assertEqual(told, [self.player.SEEK_STATE_PLAY])

	def test_past_it_already_it_comes_back(self):
		self.service.at = self.service.known = self.LENGTH + 30
		self.forward_for(3, 10)
		self.assertEqual((self.player.sought, self.player.jumps), ([(self.LENGTH - 1) * 90000], 0))
		self.assertPlaysOn()

	def test_a_guess_of_the_player_that_is_short_stops_it_once(self):
		# what it does of a .ts file. The second time it is past the guess
		self.player.length, self.player.duration = (0, 700 * 90000), self.LENGTH
		self.forward_for(3, 60)
		self.assertEqual(self.player.sought, [699 * 90000])
		self.assertPlaysOn()

		for _ in range(3):
			self.player.seekFwd()
		self.loop.run(180 * 1000)
		self.assertEqual(self.player.sought, [699 * 90000, (self.LENGTH - 1) * 90000])
		self.assertPlaysOn()

	def test_past_that_guess_nobody_is_sent_back(self):
		self.service.at = self.service.known = 800
		self.player.length, self.player.duration = (0, 700 * 90000), self.LENGTH
		self.forward_for(3, 5)
		self.assertEqual(self.player.sought, [])
		self.assertGreater(self.service.at, 800)

	def test_a_list_of_segments_is_longer_than_the_title(self):
		# 603 s for a title of 600, and nothing to play in the last three: a jump
		# to 602 left a still picture (DreamFin, Emby, OpenATV 8.0.1, 2026-12-31)
		for at in (600, self.LENGTH - 4, self.LENGTH - 0.5):
			self.setUp()
			self.service.at = self.service.known = at
			self.player.length, self.player.duration = (0, (self.LENGTH + 3) * 90000), self.LENGTH
			self.forward_for(3, 120)
			self.assertEqual(self.player.sought, [(self.LENGTH - 1) * 90000])
			self.assertLess(self.furthest, self.LENGTH)
			self.assertPlaysOn()

	def test_a_server_that_says_too_little_stops_it_once(self):
		self.player.duration = 700
		self.forward_for(3, 60)
		self.assertEqual(self.player.sought, [699 * 90000])
		self.assertPlaysOn()

		# it plays on, so there is more of it than the server said
		self.service.at = self.service.known = 700

		for _ in range(3):
			self.player.seekFwd()
		self.loop.run(180 * 1000)
		self.assertEqual(self.player.sought, [699 * 90000, (self.LENGTH - 1) * 90000])
		self.assertPlaysOn()

	def test_past_both(self):
		# to the end of the title, not to the guess: of one of 151 s, a jump that
		# landed at 150.1 was sent back to 101.6 (DreamFin, 6.4, 2026-12-31)
		for at in (self.LENGTH - 1, self.LENGTH - 0.9, self.LENGTH, 3630):
			self.setUp()
			self.service.at = self.service.known = at
			self.player.length, self.player.duration = (0, 700 * 90000), self.LENGTH
			self.forward_for(3, 1)
			self.assertEqual(self.player.sought, [(self.LENGTH - 1) * 90000])

		# and never further back than the guess, whatever the server says
		for duration in (0, 1, 600):
			self.setUp()
			self.service.at = self.service.known = 750
			self.player.length, self.player.duration = (0, 700 * 90000), duration
			self.forward_for(3, 1)
			self.assertEqual(self.player.sought, [699 * 90000])

	def test_without_a_length_it_goes_on(self):
		for length in ((1, 601 * 90000), (0, 0), (0, 90000)):
			self.setUp()
			self.player.length = length
			self.forward_for(3, 120)
			self.assertEqual(self.player.sought, [])
			self.assertGreater(self.player.jumps, 100)

	def test_without_a_position_or_a_service_it_goes_on(self):
		for broken in ("position", "seek"):
			self.setUp()
			if broken == "seek":
				self.player.getSeek = lambda: None
			else:
				self.service.position = lambda: (1, self.LENGTH * 90000)
			self.forward_for(3, 120)
			self.assertEqual(self.player.sought, [])
			self.assertGreater(self.player.jumps, 100)

	def test_not_at_4x_and_not_winding_back(self):
		self.service.at = self.service.known = self.LENGTH - 2
		self.forward_for(2, 10)
		self.assertEqual((self.player.sought, self.player.seekAction), ([], 4))

		self.setUp()
		self.service.at = self.service.known = self.LENGTH - 2
		self.player.seekBack()
		self.loop.run(10 * 1000)
		self.assertEqual((self.player.sought, self.player.seekAction), ([], -2))


if __name__ == "__main__":
	unittest.main()
