# -*- coding: utf-8 -*-
"""plex.tv for the offline tests, as far as the library's HTTPSConnection goes.

Put an instance in the place of ``src.DP_PlexLibrary.HTTPSConnection``. It
answers what it was told to, records what it was asked, and whatever it has no
answer for cannot be reached.
"""

import socket


class PlexTv(object):

	def __init__(self):
		# (path, token of the request or None) -> text of the answer
		self.answers = {}
		# (method, path, token of the request or None)
		self.asked = []

	def __call__(self, *args, **kwargs):
		return _Connection(self)


class _Connection(object):

	def __init__(self, plextv):
		self.plextv = plextv

	def request(self, url, method, headers):
		token = headers.get("X-Plex-Token")
		self.answer = self.plextv.answers.get((url, token))
		self.plextv.asked.append((method, url, token))
		if self.answer is None:
			raise socket.error("timed out")

	def getresponse(self):
		return self

	def read(self):
		return self.answer.encode("utf-8")

	def close(self):
		pass
