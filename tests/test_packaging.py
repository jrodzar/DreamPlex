# -*- coding: utf-8 -*-
"""What the package asks opkg to install along with it: nothing.

Playback through GStreamer needs its video sink (the package
gstreamer1.0-plugin-dvbmediasink), and the OpenATV 8.0.1 images for Zgemma
HiSilicon receivers built after 31 October 2026 do not ship it. The package
neither DEPENDS on the sink nor RECOMMENDS it: the player says which package
is missing instead (test_plugin_error.py).

Measured on a freshly flashed Zgemma H8.2H Plus (OpenATV 8.0.1 of 2026-12-04,
opkg 0.10.0), whose image has no sink, with a build of this package that
recommended it:

- no package lists - a box has none until "opkg update": the plugin installs
  and upgrades, without the sink;
- lists loaded and the feed answering: opkg installs the sink along with the
  plugin;
- lists loaded and the sink not downloadable - the feed does not answer, or
  the lists are old and name an .ipk the feed no longer has: "opkg install"
  returns 255 and the plugin is neither installed nor upgraded. Whoever
  installs it automatically sees a failed installation, every time, until the
  feed is back;
- on a box that already has the sink, opkg downloads nothing, whatever the
  lists say.

So a recommendation helps only where the download works, and where it does
not it takes the plugin down with it. A hard dependency is worse - measured
by the DreamFin fork on the same box: without package lists opkg refuses the
plugin at all ("nothing provides gstreamer1.0-plugin-dvbmediasink").
"""
from __future__ import absolute_import

import io
import os
import re
import unittest

CONTROL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "CONTROL", "control")
SINK = "gstreamer1.0-plugin-dvbmediasink"


def _packages(field):
	"""The package names a field of the control file lists, without their
	version constraints."""
	with io.open(CONTROL, "r", encoding="utf-8") as handle:
		lines = handle.read().splitlines()
	names = []
	for line in lines:
		if line.lower().startswith(field.lower() + ":"):
			for item in line.split(":", 1)[1].split(","):
				name = re.sub(r"\(.*?\)", "", item).strip()
				if name:
					names.append(name)
	return names


class TestWhatThePackageAsksFor(unittest.TestCase):

	def test_the_control_file_is_read(self):
		"""The two tests below pass on a file that cannot be read as a control
		file at all: this one makes sure it can."""
		self.assertEqual(_packages("Package"), ["enigma2-plugin-extensions-dreamplex"])

	def test_it_does_not_recommend_the_gstreamer_video_sink(self):
		self.assertNotIn(SINK, _packages("Recommends"),
			"with the feed's lists loaded and the sink not downloadable, opkg refuses the whole installation")

	def test_it_does_not_depend_on_it(self):
		for field in ("Depends", "Pre-Depends"):
			self.assertNotIn(SINK, _packages(field),
				"a hard dependency makes opkg refuse DreamPlex on a box without the feed's package lists")


if __name__ == "__main__":
	unittest.main()
