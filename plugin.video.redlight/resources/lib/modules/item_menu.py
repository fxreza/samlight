# -*- coding: utf-8 -*-
"""Red Light's movie and TV show context menu for one title, outside Red Light's own lists.

Used where Kodi's context menu is not Red Light's: the Extras window (a custom window, so Kodi's
menu never opens there) and Kodi-wide through the "Red Light" context menu entry (the skin's info
screen, TMDb Helper widgets and other add-ons' lists). The entries, their labels and their order
come from the same code that builds the menu in Red Light's lists, so the two never differ.
"""
from modules import kodi_utils

MEDIA_TYPES = ('movie', 'tvshow')


def _indexer_class(media_type):
	if media_type == 'movie':
		from indexers.movies import Movies
		return Movies
	from indexers.tvshows import TVShows
	return TVShows


def item_menu_entries(media_type, tmdb_id):
	"""[(label, builtin command)] of Red Light's context menu for this title, or [] when it cannot be built."""
	if media_type not in MEDIA_TYPES or not tmdb_id: return []
	base = _indexer_class(media_type)
	captured = []

	class SingleItem(base):
		def context_menu(self, context_menu_items):
			entries = base.context_menu(self, context_menu_items)
			captured.extend(entries)
			return entries

	indexer = SingleItem({'list': [str(tmdb_id)], 'id_type': 'tmdb_id', 'action': 'item_menu'})
	# Shown over another window, so it behaves as in a widget (Browse opens a new window),
	# and a watched title keeps its menu even where widgets hide watched titles.
	indexer.is_external, indexer.widget_hide_watched = True, False
	try: indexer.worker()
	except Exception as e: kodi_utils.logger('Red Light', 'Item menu for %s %s failed: %s' % (media_type, tmdb_id, e))
	return captured


def choose_item_menu_entry(media_type, tmdb_id):
	"""Show the menu with Kodi's own context menu dialog. Returns the chosen builtin command or None."""
	import xbmcgui
	kodi_utils.show_busy_dialog()
	try: entries = item_menu_entries(media_type, tmdb_id)
	finally: kodi_utils.hide_busy_dialog()
	if not entries:
		kodi_utils.notification('No menu for this item')
		return None
	choice = xbmcgui.Dialog().contextmenu([label for label, command in entries])
	if choice < 0: return None
	return entries[choice][1]


def opens_new_view(command):
	"""Commands that open a list: over the Extras window they would open behind it."""
	return command.startswith(('ActivateWindow', 'Container.Update'))


def run_item_menu(media_type, tmdb_id):
	command = choose_item_menu_entry(media_type, tmdb_id)
	if command: kodi_utils.execute_builtin(command)
