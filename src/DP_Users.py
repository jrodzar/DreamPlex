# -*- coding: utf-8 -*-
"""
DreamPlex Plugin by DonDavici, 2012
and jbleyel 2021

Original -> https://github.com/oe-alliance/DreamPlex
Fork -> https://github.com/oe-alliance/DreamPlex

Some of the code is from other plugins:
all credits to the coders :-)

DreamPlex Plugin is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 2 of the License, or
(at your option) any later version.

DreamPlex Plugin is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
"""
#=================================
#IMPORT
#=================================
from enigma import eListboxPythonMultiContent, gFont, RT_HALIGN_LEFT, RT_VALIGN_CENTER

from Components.ActionMap import ActionMap
from Components.MenuList import MenuList
from Components.config import config
from Components.Pixmap import Pixmap
from Components.Label import Label

from Screens.MessageBox import MessageBox
from Screens.Screen import Screen
from Screens.VirtualKeyBoard import VirtualKeyBoard

from .__common__ import printl2 as printl, runInThread, checkXmlFile, getXmlContent, writeXmlContent
from .__init__ import _  # _ is translation

from .DP_ViewFactory import getGuiElements

#===============================================================================
# import cProfile
#===============================================================================
try:
# Python 2.5
	import xml.etree.cElementTree as etree
	#printl2("running with cElementTree on Python 2.5+", __name__, "D")
except ImportError:
	try:
		# Python 2.5
		import xml.etree.ElementTree as etree
		#printl2("running with ElementTree on Python 2.5+", __name__, "D")
	except ImportError:
		etree = None
		raise Exception
		#printl2("something weng wrong during xml parsing" + str(e), self, "E")


#===============================================================================
#
#===============================================================================
class DPS_Users(Screen):

	editMode = False

	# the user that waits for plex.tv. In the class: a closed screen has no
	# attributes of its own any more, and that answer finds this one
	userRequest = None

	def __init__(self, session, serverID, plexInstance):
		printl("", self, "S")

		Screen.__init__(self, session)
		self["actions"] = ActionMap(["ColorActions", "SetupActions"],
		{
		"cancel": self.cancel,
		"red": self.redKey,
		"green": self.greenKey,
		"yellow": self.yellowKey,
		}, -1)

		self.guiElements = getGuiElements()
		self.plexInstance = plexInstance

		self.location = config.plugins.dreamplex.configfolderpath.value + "homeUsers"

		checkXmlFile(self.location)

		tree = getXmlContent(self.location)

		if tree is not None:
			self["content"] = DPS_UsersEntryList([], serverID, tree)
			self.updateList()
			self.error = False
		else:
			self.error = True

		self["Title"] = Label(_("Home Users"))

		self["btn_red"] = Pixmap()
		self["btn_redText"] = Label()

		self["btn_green"] = Pixmap()
		self["btn_greenText"] = Label()

		self["btn_yellow"] = Pixmap()
		self["btn_yellowText"] = Label()

		self.onShown.append(self.finishLayout)

		printl("", self, "C")

	#===========================================================================
	#
	#===========================================================================
	def finishLayout(self):
		printl("", self, "S")

		self["btn_red"].instance.setPixmapFromFile(self.guiElements["key_red"])
		self["btn_redText"].setText(_("Delete User"))

		self["btn_green"].instance.setPixmapFromFile(self.guiElements["key_green"])
		self["btn_greenText"].setText(_("Add User"))

		self["btn_yellow"].instance.setPixmapFromFile(self.guiElements["key_yellow"])
		self["btn_yellowText"].setText(_("Edit User"))

		if self.error:
			self.session.open(MessageBox, _("Something went wrong while opening users xml!"), MessageBox.TYPE_INFO)
			self.close()

		printl("", self, "C")

	#===========================================================================
	#
	#===========================================================================
	def updateList(self):
		printl("", self, "S")

		self["content"].buildList()

		printl("", self, "C")

	#===================================================================
	#
	#===================================================================
	def cancel(self):
		printl("", self, "S")

		self.close(False, self.session)

		printl("", self, "C")

	#===================================================================
	#
	#===================================================================
	def greenKey(self):
		printl("", self, "S")

		if self.userRequest is not None:
			printl("still asking for the last one, leaving ...", self, "D")
			printl("", self, "C")
			return

		# an edit that came to nothing leaves this on, and the user that is
		# selected would go when the new one comes
		self.editMode = False

		self.session.openWithCallback(self.setUsernameCallback, VirtualKeyBoard, title=(_("Enter the username here:")), text="")

		printl("", self, "C")

	#===================================================================
	#
	#===================================================================
	def yellowKey(self):
		printl("", self, "S")

		if self.userRequest is not None:
			printl("still asking for the last one, leaving ...", self, "D")
			printl("", self, "C")
			return

		content = self["content"].getCurrent()
		if content is None:
			# nobody in the list, and the selection of an empty one is None
			printl("nobody to edit, leaving ...", self, "D")
			printl("", self, "C")
			return

		currentName = content[2][7]
		self.editMode = True

		self.session.openWithCallback(self.setUsernameCallback, VirtualKeyBoard, title=(_("Enter the username here:")), text=currentName)

		printl("", self, "C")

	#===================================================================
	#
	#===================================================================

	def setUsernameCallback(self, callback=None, myType=None):
		printl("", self, "S")
		printl("myType: " + str(myType), self, "S")

		if callback is not None and len(callback):
			printl("username: " + str(callback), self, "D")
			self.username = str(callback)

			if self.editMode:
				content = self["content"].getCurrent()
				currentPin = content[3][7]
			else:
				currentPin = ""
			self.session.openWithCallback(self.setPinCallback, VirtualKeyBoard, title=(_("Enter the pin here:")), text=currentPin)
		else:
			self.abortUserConfiguration()

	#===================================================================
	#
	#===================================================================
	def setPinCallback(self, callback=None):
		printl("", self, "S")

		if callback is not None:
			self.pin = str(callback)
			printl("pin: " + str(self.pin), self, "D")

			plexInstance, username, pin = self.plexInstance, self.username, self.pin

			# the one to replace. The selection can move while we wait
			replacedId = self["content"].getCurrent()[1][7] if self.editMode else None
			self.userRequest = request = object()

			# two requests to plex.tv, which may be out of reach: off the main
			# loop
			def work():
				xmlResponse = plexInstance.getHomeUsersFromPlex()
				if xmlResponse is False:
					return None, plexInstance.getLastErrorMessage()

				for user in xmlResponse.findall('User'):
					if user.get("title") == username:
						xmlResponse = plexInstance.switchHomeUser(user.get("id"), pin)
						if xmlResponse is False:
							return None, plexInstance.getLastErrorMessage()

						entryData = (dict(xmlResponse.items()))
						return (entryData["authenticationToken"], entryData["id"]), None

				return None, _("The user was not found!")

			def onDone(result, error):
				self.onUserAsked(request, replacedId, result, error)

			self["btn_greenText"].setText(_("Loading..."))
			runInThread(work, onDone, screen=self)

		else:
			self.abortUserConfiguration()

		printl("", self, "C")

	#===================================================================
	#
	#===================================================================
	def onUserAsked(self, request, replacedId, result, error):
		printl("", self, "S")

		if request is not self.userRequest:
			printl("screen closed meanwhile, leaving ...", self, "D")
			printl("", self, "C")
			return

		self.userRequest = None
		self["btn_greenText"].setText(_("Add User"))

		if error is not None:
			# one of these: an answer of plex.tv without a user in it
			printl("error while asking for the user: " + repr(error), self, "E")
			self.abortUserConfiguration()
		else:
			user, message = result

			if user is None:
				self.session.open(MessageBox, message, MessageBox.TYPE_INFO)
			else:
				self.authenticationToken, self.myId = user
				self.finishUserEntry(replacedId)

		printl("", self, "C")

	#===================================================================
	#
	#===================================================================
	def abortUserConfiguration(self):
		printl("", self, "S")

		self.session.open(MessageBox, _("Adding new user was not completed"), MessageBox.TYPE_INFO)
		#self.close()

		printl("", self, "C")

	#===================================================================
	#
	#===================================================================
	def finishUserEntry(self, replacedId):
		printl("", self, "S")

		if replacedId is not None:
			self["content"].deleteSelectedUser(replacedId)

		# neither does a thing to a file that cannot be read
		if self["content"].addNewUser(self.username, self.pin, self.authenticationToken, self.myId):
			self.session.open(MessageBox, _("Confirmed User from Plex was configured!"), MessageBox.TYPE_INFO)
		else:
			self.session.open(MessageBox, _("Something went wrong while opening users xml!"), MessageBox.TYPE_INFO)

		# the rows on the screen are those of the file when it opened, and
		# the keys work on them
		self["content"].readAgain()

		self.editMode = False

		printl("", self, "C")
	#===================================================================
	#
	#===================================================================

	def redKey(self):
		printl("", self, "S")

		content = self["content"].getCurrent()
		if content is not None:
			currentId = content[1][7]
			printl("currentId: " + str(currentId), self, "D")

			if not self["content"].deleteSelectedUser(currentId):
				self.session.open(MessageBox, _("Something went wrong while opening users xml!"), MessageBox.TYPE_INFO)
		self.close()

		printl("", self, "C")

#===============================================================================
#
#===============================================================================


class DPS_UsersEntryList(MenuList):

	lastMappingId = 0  # we use this to find the next id if we add a new element
	location = None

	def __init__(self, menuList, serverID, tree, enableWrapAround=True):
		printl("", self, "S")
		self.serverID = serverID
		self.tree = tree

		MenuList.__init__(self, menuList, enableWrapAround, eListboxPythonMultiContent)
		self.l.setFont(0, gFont("Regular", 20))
		self.l.setFont(1, gFont("Regular", 18))

		self.location = config.plugins.dreamplex.configfolderpath.value + "homeUsers"

		printl("", self, "C")

	#===========================================================================
	#
	#===========================================================================
	def postWidgetCreate(self, instance):
		printl("", self, "S")

		MenuList.postWidgetCreate(self, instance)
		instance.setItemHeight(20)

		printl("", self, "C")

	#===========================================================================
	#
	#===========================================================================
	def buildList(self):
		printl("", self, "S")

		self.list = []

		homeUsersFromServer = self.getHomeUsersFromServer()
		if homeUsersFromServer is not None:
			for user in homeUsersFromServer.findall('user'):
				self.lastUserId = user.attrib.get("id")
				username = user.attrib.get("username")
				pin = user.attrib.get("pin")
				token = user.attrib.get("token")
				printl("self.lastUserId: " + str(self.lastUserId), self, "D")
				printl("username: " + str(username), self, "D")
				printl("pin: " + str(pin), self, "D")
				printl("token: " + str(token), self, "D")

				res = [user]
				res.append((eListboxPythonMultiContent.TYPE_TEXT, 5, 0, 200, 20, 1, RT_HALIGN_LEFT | RT_VALIGN_CENTER, str(self.lastUserId)))
				res.append((eListboxPythonMultiContent.TYPE_TEXT, 50, 0, 300, 20, 1, RT_HALIGN_LEFT | RT_VALIGN_CENTER, str(username)))
				res.append((eListboxPythonMultiContent.TYPE_TEXT, 355, 0, 300, 20, 1, RT_HALIGN_LEFT | RT_VALIGN_CENTER, str(pin)))
				res.append((eListboxPythonMultiContent.TYPE_TEXT, 655, 0, 300, 20, 1, RT_HALIGN_LEFT | RT_VALIGN_CENTER, str(token)))

				self.list.append(res)

			self.l.setList(self.list)
			self.moveToIndex(0)
		else:
			pass
		printl("", self, "C")

	#===========================================================================
	#
	#===========================================================================
	def readAgain(self):
		printl("", self, "S")

		# the list is built from the tree it was given, not from the file
		tree = getXmlContent(self.location)
		if tree is not None:
			self.tree = tree
			self.buildList()

		printl("", self, "C")

	#===========================================================================
	#
	#===========================================================================
	def getHomeUsersFromServer(self):
		printl("", self, "S")

		printl("serverID: " + str(self.serverID), self, "D")
		for server in self.tree.findall("server"):
			printl("servername: " + str(server.get('id')), self, "D")
			if str(server.get('id')) == str(self.serverID):
				printl("", self, "C")
				return server

		return None

	#===========================================================================
	#
	#===========================================================================
	def deleteSelectedUser(self, userId):
		printl("", self, "S")
		tree = getXmlContent(self.location)
		if tree is None:
			# a file that cannot be read is left as it is
			printl("the file of the users cannot be read, leaving ...", self, "E")
			printl("", self, "C")
			return False

		printl("serverID: " + str(self.serverID), self, "D")
		for server in tree.findall("server"):
			printl("servername: " + str(server.get('id')), self, "D")
			if str(server.get('id')) == str(self.serverID):

				for user in server.findall('user'):
					printl("user: " + str(user.get('id')), self, "D")
					if str(user.get('id')) == str(userId):
						server.remove(user)
						writeXmlContent(tree, self.location)
		printl("", self, "C")
		return True

	#===========================================================================
	#
	#===========================================================================
	def addNewUser(self, username, pin, authenticationToken, myId):
		printl("", self, "S")

		tree = getXmlContent(self.location)
		if tree is None:
			# a file that cannot be read is left as it is
			printl("the file of the users cannot be read, leaving ...", self, "E")
			printl("", self, "C")
			return False

		newId = myId  # int(self.lastMappingId) + 1

		printl("newId: " + str(newId), self, "D")
		printl("username: " + str(username), self, "D")
		printl("pin: " + str(pin), self, "D")
		printl("token: " + str(authenticationToken), self, "D")

		existingServer = False

		for server in tree.findall("server"):
			printl("servername: " + str(server.get('id')), self, "D")
			if str(server.get('id')) == str(self.serverID):
				existingServer = True

				# as values. They were part of the name of the tag, which is
				# written as it is: a name with & " or < in it left a file that
				# could not be read any more
				user = etree.SubElement(server, "user")
				user.set("id", str(newId))
				user.set("username", username)
				user.set("pin", pin)
				user.set("token", authenticationToken)
				writeXmlContent(tree, self.location)

		if not existingServer:  # this server has no node in the xml
			printl("expanding server list", self, "D")
			etree.SubElement(tree, "server").set("id", str(self.serverID))
			writeXmlContent(tree, self.location)

			# now lets go through the xml again to add the mapping to the server
			printl("", self, "C")
			return self.addNewUser(username, pin, authenticationToken, newId)

		printl("", self, "C")
		return True
