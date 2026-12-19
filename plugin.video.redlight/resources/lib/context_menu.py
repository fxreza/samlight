# -*- coding: utf-8 -*-
"""Kodi-wide "Sam Light" context menu entry on movies and TV shows that are not Red Light's own items
(the skin's info screen, TMDb Helper widgets and lists, other add-ons). It opens the title's Red Light
menu, the same one Red Light's own lists show."""
import sys
from modules.item_menu import run_item_menu


def main():
	listitem = sys.listitem
	info_tag = listitem.getVideoInfoTag()
	media_type = info_tag.getMediaType()
	tmdb_id = info_tag.getUniqueID('tmdb') or listitem.getProperty('tmdb_id')
	run_item_menu(media_type, tmdb_id)


if __name__ == '__main__':
	main()
