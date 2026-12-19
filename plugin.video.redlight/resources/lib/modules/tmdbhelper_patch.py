# -*- coding: utf-8 -*-
"""Small fixes Red Light keeps applied inside TMDb Helper.

TMDb Helper updates replace its files, so each fix is checked at every Kodi start and
after every TMDb Helper install or update, and written again when it is missing. A fix
only replaces the exact upstream line it expects: if TMDb Helper changes that code, the
fix is skipped and logged, and TMDb Helper keeps working as shipped.
"""
import os
import re

TMDBHELPER_ID = 'plugin.video.themoviedb.helper'

# Letterboxd scores show out of 10, like IMDb, Trakt and TMDb, instead of out of 5 stars.
# TMDb Helper keeps Letterboxd as a percentage (3.9 stars = 78), so /10 shows 7.8.
LETTERBOXD_FILE = ('resources', 'tmdbhelper', 'lib', 'items', 'database', 'baseview_factories',
	'concrete_classes', 'ratings.py')
LETTERBOXD_STOCK = re.compile(r"""(['"]letterboxd_rating['"]\s*:\s*lambda\s+v\s*:\s*f['"]\{\(v\s*/\s*)20(\):\.1f\}['"]\s*,)[^\n]*""")
LETTERBOXD_PATCHED = re.compile(r"""['"]letterboxd_rating['"]\s*:\s*lambda\s+v\s*:\s*f['"]\{\(v\s*/\s*10\):\.1f\}['"]""")
LETTERBOXD_COMMENT = '  # Red Light: shown out of 10 (was 5 stars)'


def patch_letterboxd_text(text):
	"""Return (new_text, status). status is 'patched', 'already' or 'not_found'."""
	if LETTERBOXD_PATCHED.search(text): return text, 'already'
	new_text, count = LETTERBOXD_STOCK.subn(lambda m: m.group(1) + '10' + m.group(2) + LETTERBOXD_COMMENT, text, count=1)
	if not count: return text, 'not_found'
	return new_text, 'patched'


def patch_file(path, patcher):
	"""Apply patcher to the file at path. Returns the status, or 'missing' / 'error: ...'."""
	if not os.path.isfile(path): return 'missing'
	try:
		with open(path, 'r', encoding='utf-8') as fh: text = fh.read()
		new_text, status = patcher(text)
		if status != 'patched': return status
		temp_path = path + '.redlight-tmp'
		with open(temp_path, 'w', encoding='utf-8', newline='') as fh: fh.write(new_text)
		os.replace(temp_path, path)
		return status
	except Exception as e:
		return 'error: %s' % e


def tmdbhelper_path():
	import xbmc, xbmcaddon
	if not xbmc.getCondVisibility('System.HasAddon(%s)' % TMDBHELPER_ID): return None
	try: return xbmcaddon.Addon(TMDBHELPER_ID).getAddonInfo('path')
	except Exception: return None


def apply_tmdbhelper_patches():
	from modules.kodi_utils import logger, translate_path
	addon_path = tmdbhelper_path()
	if not addon_path: return
	path = os.path.join(translate_path(addon_path), *LETTERBOXD_FILE)
	status = patch_file(path, patch_letterboxd_text)
	if status == 'already': return
	if status == 'patched': return logger('Red Light', 'TMDb Helper patch: Letterboxd now shown out of 10 (applies to TMDb Helper parts started after this)')
	logger('Red Light', 'TMDb Helper patch: Letterboxd out of 10 not applied (%s)' % status)
