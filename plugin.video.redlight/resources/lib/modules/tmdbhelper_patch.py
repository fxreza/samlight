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
RATINGS_FILE = ('resources', 'tmdbhelper', 'lib', 'items', 'database', 'baseview_factories',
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


# Voter counts also come short (24.5K, 170K, 1.2M) as short_<name>_votes, next to TMDb Helper's own
# comma_<name>_votes (24,506), for the skin's ratings line.
SHORT_VOTES_STOCK = re.compile(r"""^([ \t]*)mapped_data\[f(['"])comma_\{k\}\2\]\s*=\s*f(['"])\{v:,d\}\3[^\n]*$""", re.M)
SHORT_VOTES_LINE = ("mapped_data[f'short_{k}'] = (f'{v / 1e6:.1f}M' if v >= 999500 else f'{v / 1e3:.0f}K' if v >= 99950 "
	"else f'{v / 1e3:.1f}K' if v >= 1000 else f'{v}').replace('.0M', 'M').replace('.0K', 'K')  # Red Light: short voter counts")


def patch_short_votes_text(text):
	"""Return (new_text, status). status is 'patched', 'already' or 'not_found'."""
	if "mapped_data[f'short_{k}']" in text: return text, 'already'
	new_text, count = SHORT_VOTES_STOCK.subn(lambda m: m.group(0) + '\n' + m.group(1) + SHORT_VOTES_LINE, text, count=1)
	if not count: return text, 'not_found'
	return new_text, 'patched'


PATCHES = (
	('Letterboxd shown out of 10', RATINGS_FILE, patch_letterboxd_text),
	('short voter counts', RATINGS_FILE, patch_short_votes_text),
)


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


def apply_tmdbhelper_patches(addon_path=None, logger=None):
	"""Apply every patch to TMDb Helper at addon_path (found through Kodi when not given)."""
	if logger is None: from modules.kodi_utils import logger
	if addon_path is None:
		from modules.kodi_utils import translate_path
		addon_path = tmdbhelper_path()
		if not addon_path: return
		addon_path = translate_path(addon_path)
	for name, rel_path, patcher in PATCHES:
		status = patch_file(os.path.join(addon_path, *rel_path), patcher)
		if status == 'already': continue
		if status == 'patched': logger('Red Light', 'TMDb Helper patch: %s applied (TMDb Helper parts started after this use it)' % name)
		else: logger('Red Light', 'TMDb Helper patch: %s not applied (%s)' % (name, status))
