# -*- coding: utf-8 -*-
"""The picture files of a library: deleting them.

"delete Medias" (key 3 and then YELLOW, in any library) removed the poster and
the backdrop of the row without a look at whether they were there: a second
press, or a title without a backdrop, raised. On a folder row the poster is the
picture of the skin, and that is what it went for.

Found and fixed by the DreamFin fork, which shares this view; its fix and its
tests are ported here. Not seen on a receiver with this plugin.

DP_View cannot be imported offline (it is an enigma2 screen), so its real
method is compiled out of the source and run on a stand-in.
"""
from __future__ import absolute_import

import ast
import os
import shutil
import tempfile
import unittest

try:
	from tests import helpers
except ImportError:  # direct invocation from the tests directory
	import helpers

helpers.setup_environment()

VIEW = os.path.join(helpers.REPO_ROOT, "src", "DP_View.py")


def _method(path, className, name, scope):
	with open(path, "rb") as handle:
		tree = ast.parse(handle.read())
	owner = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == className][0]
	module = ast.parse("")
	module.body = [node for node in owner.body if isinstance(node, ast.FunctionDef) and node.name == name]
	assert len(module.body) == 1, "%s.%s" % (className, name)
	exec(compile(module, path, "exec"), scope)
	return scope[name]


class _MessageBox(object):
	TYPE_INFO, TYPE_ERROR = "info", "error"


class _Session(object):
	def __init__(self):
		self.shown = []

	def open(self, screen, text, kind):
		self.shown.append((kind, text))


class TestDeleteMedias(unittest.TestCase):

	def setUp(self):
		self.folder = tempfile.mkdtemp() + "/"
		self.addCleanup(shutil.rmtree, self.folder)
		self.asked = []

		def translate(text):
			self.asked.append(text)
			return "<" + text + ">"

		scope = {"printl": lambda *args, **kwargs: None, "_": translate, "MessageBox": _MessageBox, "os": os}
		view = type("DP_View", (object,), {"deleteMedias": _method(VIEW, "DP_View", "deleteMedias", scope)})()
		view.session = _Session()
		view.mediaPath, view.image_prefix = self.folder, "home"
		view.whatPoster = view.whatBackdrop = None
		self.view = view

	def file(self, name):
		with open(self.folder + name, "wb") as handle:
			handle.write(b"picture")
		return self.folder + name

	def row(self):
		self.view.whatPoster = self.file("home_7_poster.jpg")
		self.view.whatBackdrop = self.file("home_7_backdrop.jpg")

	def test_the_two_pictures_of_the_row_go_and_no_other(self):
		self.row()
		self.file("home_8_poster.jpg")

		self.view.deleteMedias()

		self.assertEqual(os.listdir(self.folder), ["home_8_poster.jpg"])
		self.assertEqual(self.view.session.shown, [("info", "\n<Successfully removed images!>")])

	def test_the_text_is_one_the_catalogue_can_have(self):
		self.row()
		self.view.deleteMedias()
		self.assertEqual(self.asked, ["Successfully removed images!"])

	def test_a_title_without_a_backdrop(self):
		self.row()
		os.remove(self.view.whatBackdrop)

		self.view.deleteMedias()

		self.assertEqual(os.listdir(self.folder), [])
		self.assertEqual(self.view.session.shown, [("info", "\n<Successfully removed images!>")])

	def test_a_second_press_has_nothing_to_remove(self):
		self.row()
		self.view.deleteMedias()
		self.view.deleteMedias()
		self.assertEqual(self.view.session.shown[1:], [("info", "\n<There are no images to remove.>")])

	def test_before_any_row_has_named_its_pictures(self):
		self.view.deleteMedias()
		self.assertEqual(self.view.session.shown, [("info", "\n<There are no images to remove.>")])

	def test_a_folder_row_keeps_the_picture_of_the_skin_and_the_backdrop_of_the_row_before(self):
		self.row()
		self.view.whatPoster = self.file("folder-fs8.png")

		self.view.deleteMedias()

		self.assertEqual(sorted(os.listdir(self.folder)), ["folder-fs8.png", "home_7_backdrop.jpg", "home_7_poster.jpg"])
		self.assertEqual(self.view.session.shown, [("info", "\n<There are no images to remove.>")])

	def test_a_file_that_cannot_be_removed_is_said_and_the_other_one_goes(self):
		self.row()
		os.remove(self.view.whatPoster)
		os.mkdir(self.view.whatPoster)  # os.remove() refuses a folder on every system

		self.view.deleteMedias()

		self.assertEqual(os.listdir(self.folder), ["home_7_poster.jpg"])
		(kind, text), = self.view.session.shown
		self.assertEqual(kind, "error")
		self.assertIn("Could not remove the images:", text)
		self.assertIn("home_7_poster.jpg", text)


if __name__ == "__main__":
	unittest.main()
