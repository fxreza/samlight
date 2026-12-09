# -*- coding: utf-8 -*-
"""Widget snapshots: replay a finished listing instead of rebuilding it.

Kodi asks for every plugin widget on Home again whenever Home opens, playback
starts or playback stops. Each of those requests is a fresh Python interpreter
(reuse of the language invoker crashes Kodi on the Fire TV), and each rebuild
loads the metadata and watched modules and assembles every item from scratch.
On a Fire TV that is 5 to 12 seconds per widget, several at once.

A snapshot records what a listing sent to Kodi (the list items, the content
type, the category and the end-of-directory call) the first time it is built
for a widget, and replays it on the next identical request. A replay needs
only xbmcgui / xbmcplugin and this module, so it costs the interpreter start
and little else.

Snapshots are keyed by the full plugin URL. Every snapshot carries the widget
generation; `invalidate()` bumps it, which makes every snapshot stale at once. It
is kept for changes that touch every list (settings, cache clearing, the periodic
widget refresh).

Changes to one title (a watched mark, a resume point, a drop, a watched sync that
brought another device's marks) only make stale the widgets that are affected:
`invalidate_items()` marks Next Episodes / In Progress / Recently Watched and every
widget that lists one of those titles, and leaves the rest to replay. Each snapshot
keeps the titles it lists in a small `<key>.ids` file beside it for that.
"""
import json
import os
import sys
import time
import pickle
import binascii

import xbmc
import xbmcgui
import xbmcplugin

GENERATION_PROP = 'redlight.widget_generation'
# When the last playback ended (player callback). Widget requests in the seconds after a stop
# replay their last snapshot even if stale, so Home appears at once; one refresh follows.
PLAYBACK_END_AT_PROP = 'redlight.playback_end_at'
# A stale snapshot was replayed: a '<key>.stale' marker per widget in the cache folder, so one
# widget's rebuild cannot clear another's. playback_widget_check then refreshes Home once.
_STALE_MARK = '.stale'
# The progress save after a stop lands before the player callback; either one opens the grace.
PLAYBACK_SAVED_AT_PROP = 'redlight.playback_widget_refresh_at'
# Set by an explicit refresh (kodi_refresh): grace timestamps older than this no longer count,
# otherwise the refresh's own widget requests would replay the stale snapshot again.
GRACE_CLOSED_AT_PROP = 'redlight.widget_grace_closed_at'
_STALE_GRACE_SEC = 15
_STALE_MAX_AGE_SEC = 6 * 3600
# Widget rebuilds run one at a time (a lock file in the cache folder): five at once starved
# the user's own navigation on a Fire TV. A rebuild that outlives the stale limit is presumed dead.
_REBUILD_LOCK = 'rebuild.lock'
_LOCK_STALE_SEC = 40
_LOCK_WAIT_MAX_SEC = 90
# A widget that already has a snapshot stops waiting for its turn after this and replays it.
_STALE_FALLBACK_WAIT_SEC = 30
_GENERATION_FILE = 'widget_generation'
_CACHE_DIR = 'widget_cache'
_FORMAT = 2
# Listings that are safe to replay: their contents only change through things
# the addon knows about (watched status, list membership, settings) or with time.
SNAPSHOT_MODES = frozenset((
	'build_movie_list', 'build_tvshow_list', 'build_season_list', 'build_episode_list',
	'build_in_progress_episode', 'build_recently_watched_episode', 'build_next_episode',
	'build_my_calendar', 'build_mdbl_calendar', 'build_punchplay_calendar', 'build_simkl_calendar',
	'build_simkl_public_calendar', 'build_mdbl_next_up',
	'trakt.list.build_trakt_list', 'tmdblist.build_tmdb_list', 'personal_lists.build_personal_list',
	'mdblist.build_mdbl_list', 'simkl.list.build_simkl_list', 'punchplay.list.build_punchplay_list',
))
# Lists that change with what was just watched. After a playback they rebuild as soon as Home
# asks again instead of replaying a stale snapshot, so the next episode shows right away.
WATCH_MODES = frozenset(('build_next_episode', 'build_in_progress_episode', 'build_recently_watched_episode'))
# Widgets whose contents are a list's membership: a list sync or an auto-remove changes them.
LIST_MODES = ('tmdblist.build_tmdb_list', 'personal_lists.build_personal_list', 'trakt.list.build_trakt_list',
			'mdblist.build_mdbl_list', 'simkl.list.build_simkl_list', 'punchplay.list.build_punchplay_list')
_NO_SNAPSHOT_PARAMS = ('random', 'shuffle', 'random_support', 'random_continual')
_TAG_GETTERS = ('getVideoInfoTag', 'getMusicInfoTag')

# A rebuild lock taken by the player at a stop, for widget_prebuild: waiting widgets treat
# it as dead sooner than an ordinary rebuild's, in case the player never gets to the build.
_PREBUILD_LOCK_MARK = 'prebuild'
_PREBUILD_LOCK_STALE_SEC = 15
# The widget generation the watch widgets were last brought up to date for by widget_prebuild.
PREBUILT_PROP = 'redlight.widget_prebuilt_generation'

_state = {'key': None, 'ops': [], 'items': 0, 'failed': False, 'locked': False, 'hold': False, 'argv': None, 'mode': None,
		'ids': None, 'started': 0.0}
# Per widget: '<key>.ids' lists the titles it shows ('m:<tmdb>' movies, 't:<tmdb>' shows),
# '<key>.dirty' holds the time a change to one of them made it stale.
_IDS_SUFFIX = '.ids'
_DIRTY_SUFFIX = '.dirty'
_MOVIE_TYPES = ('movie', 'movies')

def movie_id(tmdb_id): return 'm:%s' % tmdb_id
def tv_id(tmdb_id): return 't:%s' % tmdb_id

def item_id(media_type, tmdb_id):
	"""'m:<id>' for a movie, 't:<id>' for a show, season or episode (keyed on the show)."""
	if not tmdb_id or str(tmdb_id) in ('None', '0'): return None
	return movie_id(tmdb_id) if str(media_type) in _MOVIE_TYPES else tv_id(tmdb_id)

def _url_item_id(url):
	try:
		query = url.split('?', 1)[1]
	except Exception:
		return None
	from urllib.parse import parse_qsl
	params = dict(parse_qsl(query))
	tmdb_id = params.get('tmdb_id')
	if not tmdb_id: return None
	return item_id(params.get('media_type', ''), tmdb_id)

def _window():
	return xbmcgui.Window(10000)

def _profile():
	try:
		import xbmcaddon
		import xbmcvfs
		return xbmcvfs.translatePath(xbmcaddon.Addon('plugin.video.redlight').getAddonInfo('profile'))
	except Exception:
		return _window().getProperty('redlight.addon_profile') or ''

def _cache_dir():
	path = os.path.join(_profile(), _CACHE_DIR)
	if not os.path.isdir(path):
		try: os.makedirs(path)
		except Exception: pass
	return path

def _generation_file():
	return os.path.join(_profile(), _GENERATION_FILE)

def _log(message):
	try: xbmc.log('###Red Light###: Widget snapshot: %s' % message, xbmc.LOGINFO)
	except Exception: pass

# Lists that change with the clock (a new episode airs, a day passes): they follow the
# Widget Snapshot setting. Every other list only changes when its data does, which the addon
# sees (watched marks, list syncs) or the periodic widget refresh catches.
_TIME_MODES = WATCH_MODES | frozenset(('build_my_calendar', 'build_mdbl_calendar', 'build_punchplay_calendar',
			'build_simkl_calendar', 'build_simkl_public_calendar', 'build_mdbl_next_up'))
_LONG_TTL_SEC = 3 * 3600

def ttl_seconds(mode=None):
	"""How long a replayed widget may lag behind data the addon does not see change (new airings).
	Without this split, a 45-minute episode left every widget older than 20 minutes, so all of them
	rebuilt after the stop however little the stop changed."""
	try:
		from caches.settings_cache import get_setting
		minutes = int(get_setting('redlight.widget_snapshot_minutes', '20') or 20)
	except Exception:
		minutes = 20
	ttl = max(60, minutes * 60)
	if mode is not None and mode not in _TIME_MODES: ttl = max(ttl, _LONG_TTL_SEC)
	return ttl

def current_generation():
	"""The generation lives in a window property while Kodi runs and in a file across restarts."""
	window = _window()
	value = window.getProperty(GENERATION_PROP)
	if value: return value
	try:
		with open(_generation_file(), 'r') as handle: value = handle.read().strip()
	except Exception:
		value = ''
	if not value: value = '1'
	try: window.setProperty(GENERATION_PROP, value)
	except Exception: pass
	return value

def invalidate(reason=''):
	"""Make every snapshot stale. Cheap: one property write and one tiny file write."""
	try:
		new_value = str(int(current_generation()) + 1)
	except Exception:
		new_value = str(int(time.time()))
	try: _window().setProperty(GENERATION_PROP, new_value)
	except Exception: pass
	try:
		with open(_generation_file(), 'w') as handle: handle.write(new_value)
	except Exception: pass
	if reason: _log('invalidated (%s)' % reason)

# ---------------------------------------------------------------- targeted invalidation

def _ids_path(key):
	return os.path.join(_cache_dir(), key + _IDS_SUFFIX)

def _dirty_path(key):
	return os.path.join(_cache_dir(), key + _DIRTY_SUFFIX)

def _write_ids(key, mode, ids):
	try:
		path = _ids_path(key)
		tmp = '%s.%s.tmp' % (path, os.getpid())
		with open(tmp, 'w') as handle: json.dump({'mode': mode, 'ids': list(ids)}, handle)
		os.replace(tmp, path)
	except Exception: pass

def _dirty_time(key):
	try:
		with open(_dirty_path(key), 'r') as handle: return float(handle.read().strip() or 0)
	except Exception: return 0.0

def _clear_dirty(key, built):
	"""A build stored after the change: the mark has done its job. One that started before
	the change keeps it, so the next request rebuilds again."""
	try:
		if _dirty_time(key) < float(built): os.remove(_dirty_path(key))
	except Exception: pass

def invalidate_items(ids=(), watch=True, modes=(), reason=''):
	"""Make stale only the widgets a change touches: with watch, Next Episodes, In Progress
	and Recently Watched; every widget that lists one of ids ('m:<tmdb>' / 't:<tmdb>');
	every widget built by one of modes. The others keep replaying. Returns how many."""
	wanted, modes = set(i for i in (ids or ()) if i), set(modes or ())
	now, marked, total = time.time(), 0, 0
	try: names = os.listdir(_cache_dir())
	except Exception: names = []
	keys = set(name[:-4] for name in names if name.endswith('.pkl'))
	# Marks left by a snapshot that is gone.
	for name in names:
		for suffix in (_IDS_SUFFIX, _DIRTY_SUFFIX):
			if name.endswith(suffix) and name[:-len(suffix)] not in keys:
				try: os.remove(os.path.join(_cache_dir(), name))
				except Exception: pass
	for key in keys:
		total += 1
		try:
			with open(_ids_path(key), 'r') as handle: info = json.load(handle)
			mode, listed = info.get('mode'), info.get('ids') or ()
			hit = (watch and mode in WATCH_MODES) or mode in modes or bool(wanted.intersection(listed))
		except Exception:
			# Stored before titles were recorded. One that can no longer be replayed (an older
			# add-on version) goes; a usable one has no way to tell, so it rebuilds.
			if _load(key)[0] is None:
				total -= 1
				try: os.remove(_path(key))
				except Exception: pass
				continue
			hit = True
		if not hit: continue
		try:
			with open(_dirty_path(key), 'w') as handle: handle.write(repr(now))
			marked += 1
		except Exception: pass
	if reason: _log('invalidated %s of %s (%s)' % (marked, total, reason))
	return marked

def note_playback_end():
	try: _window().setProperty(PLAYBACK_END_AT_PROP, str(time.time()))
	except Exception: pass

def clear_playback_end_grace():
	try:
		_window().clearProperty(PLAYBACK_END_AT_PROP)
		_window().setProperty(GRACE_CLOSED_AT_PROP, str(time.time()))
	except Exception: pass

def _stale_marks():
	try: return [name for name in os.listdir(_cache_dir()) if name.endswith(_STALE_MARK)]
	except Exception: return []

def _mark_stale(key):
	try: open(os.path.join(_cache_dir(), key + _STALE_MARK), 'w').close()
	except Exception: pass

def _clear_stale(key):
	try: os.remove(os.path.join(_cache_dir(), key + _STALE_MARK))
	except Exception: pass

def refresh_needed():
	return bool(_stale_marks())

def clear_refresh_needed():
	for name in _stale_marks():
		try: os.remove(os.path.join(_cache_dir(), name))
		except Exception: pass

def schedule_refresh_check(delay='00:00:04'):
	"""(Re)arm the one playback_widget_check: each call pushes it back, so it runs once,
	a few seconds after the last stop or stale replay."""
	try:
		xbmc.executebuiltin('CancelAlarm(redlight_playback_widget_check,silent)')
		xbmc.executebuiltin('AlarmClock(redlight_playback_widget_check,RunPlugin(plugin://plugin.video.redlight/?mode=playback_widget_check),%s,silent)' % delay)
	except Exception: pass

def _stale_replay_allowed():
	"""A stale snapshot may stand in while a video plays (Home is not visible, and a rebuild
	would steal the CPU from the video) and in the first seconds after a playback end (Home
	is being drawn; the refresh scheduled by the progress save rebuilds it right after)."""
	try:
		if xbmc.Player().isPlayingVideo(): return True
	except Exception:
		pass
	window, now = _window(), time.time()
	try: closed = float(window.getProperty(GRACE_CLOSED_AT_PROP) or 0)
	except Exception: closed = 0
	for prop in (PLAYBACK_END_AT_PROP, PLAYBACK_SAVED_AT_PROP):
		try:
			at = float(window.getProperty(prop) or 0)
			if at > closed and 0 <= now - at < _STALE_GRACE_SEC: return True
		except Exception:
			pass
	return False

def _playback_busy():
	"""A video plays, or the next one is resolving or opening: a rebuild now would compete with it."""
	try:
		if xbmc.Player().isPlayingVideo(): return True
	except Exception:
		pass
	window = _window()
	return window.getProperty('redlight.play_opening') == 'true' or window.getProperty('redlight.resolve_busy') == 'true'

def user_inside_addon():
	"""The user is browsing a Red Light list: background widget rebuilds must not compete."""
	try: return 'plugin.video.redlight' in xbmc.getInfoLabel('Container.PluginName')
	except Exception: return False

def _lock_path():
	return os.path.join(_cache_dir(), _REBUILD_LOCK)

def _lock_is_stale(path):
	age = time.time() - os.path.getmtime(path)
	if age > _LOCK_STALE_SEC: return True
	if age > _PREBUILD_LOCK_STALE_SEC:
		try:
			with open(path, 'r') as handle: return handle.read().startswith(_PREBUILD_LOCK_MARK)
		except Exception: return False
	return False

def _try_lock(mark=''):
	path = _lock_path()
	for _ in range(2):
		try:
			fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
			os.write(fd, ('%s%s' % (mark, time.time())).encode('utf-8'))
			os.close(fd)
			_state['locked'] = True
			return True
		except FileExistsError:
			try:
				if _lock_is_stale(path):
					os.remove(path)
					continue
			except Exception:
				pass
			return False
		except Exception:
			# Cannot lock at all (read-only profile?): never block a build on it.
			return True
	return False

def _release_lock():
	if not _state.get('locked'): return
	_state['locked'] = False
	try: os.remove(_lock_path())
	except Exception: pass

# ---------------------------------------------------------------- lock held across builds (widget_prebuild)

def rebuild_running():
	"""A widget rebuild (or the player's widget_prebuild) is in progress right now."""
	path = _lock_path()
	try:
		if not os.path.exists(path): return False
		return not _lock_is_stale(path)
	except Exception:
		return False

def hold_lock(wait_seconds=0):
	"""Take the rebuild lock and keep it across several recorded builds. True when held."""
	if _state.get('locked'):
		_state['hold'] = True
		return True
	started = time.time()
	while True:
		if _try_lock(_PREBUILD_LOCK_MARK):
			_state['hold'] = True
			return True
		if time.time() - started >= wait_seconds: return False
		xbmc.sleep(250)

def touch_lock():
	"""Keep a held lock from looking dead to waiting widgets during a longer build."""
	if not _state.get('locked'): return
	try: os.utime(_lock_path(), None)
	except Exception: pass

def release_hold():
	_state['hold'] = False
	_release_lock()

def watch_targets():
	"""Stored watch-widget snapshots that know their own request: [(key, argv0, query, mode)]."""
	targets = []
	try: names = os.listdir(_cache_dir())
	except Exception: return targets
	for name in names:
		if not name.endswith('.pkl'): continue
		key = name[:-4]
		try:
			with open(os.path.join(_cache_dir(), name), 'rb') as handle: data = pickle.load(handle)
		except Exception: continue
		if not isinstance(data, dict) or data.get('key') != key: continue
		mode, argv = data.get('mode'), data.get('argv')
		if mode not in WATCH_MODES or not argv or len(argv) != 2: continue
		if time.time() - float(data.get('time', 0)) > _STALE_MAX_AGE_SEC: continue
		targets.append((key, argv[0], argv[1], mode))
	return targets

def mark_prebuilt():
	try: _window().setProperty(PREBUILT_PROP, current_generation())
	except Exception: pass

def prebuilt_current():
	"""The watch widgets were brought up to date for the current generation (widget_prebuild)."""
	try:
		value = _window().getProperty(PREBUILT_PROP)
		return bool(value) and value == current_generation()
	except Exception: return False

def _navigating():
	"""The request opens a list the user asked for (Browse Seasons from a Home widget, a
	widget item clicked): the Videos window is already up. It must never queue behind the
	Home widgets' rebuilds, which can take a minute on a Fire TV after a stop."""
	try: return xbmc.getCondVisibility('Window.IsActive(videos)')
	except Exception: return False

def _wait_for_rebuild_turn(key, have_snapshot):
	"""Returns 'locked' (build now), 'fresh' (a sibling just built this widget: replay it),
	'stale' (replay the old snapshot, the rebuild waits for a later Home visit) or 'nolock'."""
	if have_snapshot and user_inside_addon(): return 'stale'
	if _navigating():
		_log('opened from Home: building at once, not waiting for the widget rebuilds')
		return 'nolock'
	started, waited_any = time.time(), False
	while True:
		if _try_lock():
			# The lock holder may have just stored this widget (a sibling, or the player's
			# prebuild) and released: replay that instead of building it again.
			if waited_any:
				data, fresh = _load(key)
				if data and fresh:
					_release_lock()
					return 'fresh'
			return 'locked'
		waited_any = True
		data, fresh = _load(key)
		if data and fresh: return 'fresh'
		waited = time.time() - started
		if have_snapshot and (user_inside_addon() or waited > _STALE_FALLBACK_WAIT_SEC): return 'stale'
		if waited > _LOCK_WAIT_MAX_SEC: return 'nolock'
		xbmc.sleep(250)

def is_widget_request(argv):
	"""A directory request from outside the addon: a Home widget, or the first step in from Home."""
	try:
		if int(argv[1]) < 0: return False
	except Exception:
		return False
	return 'plugin.video.redlight' not in xbmc.getInfoLabel('Container.PluginName')

def eligible(mode, params):
	if mode not in SNAPSHOT_MODES: return False
	for name in _NO_SNAPSHOT_PARAMS:
		if str(params.get(name, 'false')).lower() == 'true': return False
	return True

def make_key(argv):
	# crc32 plus length: cheap (no hashlib / OpenSSL import) and ample for a handful of widget URLs.
	raw = ('%s%s|%s' % (argv[0], argv[2], _profile())).encode('utf-8')
	return '%08x%x' % (binascii.crc32(raw) & 0xffffffff, len(raw))

def _path(key):
	return os.path.join(_cache_dir(), '%s.pkl' % key)

def _addon_version():
	try:
		import xbmcaddon
		return xbmcaddon.Addon('plugin.video.redlight').getAddonInfo('version')
	except Exception:
		return _window().getProperty('redlight.addon_version') or ''

# ---------------------------------------------------------------- recording

def recording():
	return _state['key'] is not None and not _state['failed']

def begin(key, argv=None, mode=None):
	_state['key'], _state['ops'], _state['items'], _state['failed'] = key, [], 0, False
	# The request itself is stored with the snapshot, so widget_prebuild can rebuild it.
	try: _state['argv'] = [str(argv[0]), str(argv[2])] if argv else None
	except Exception: _state['argv'] = None
	_state['mode'] = mode
	_state['ids'], _state['started'] = set(), time.time()

def abandon():
	_state['key'], _state['ops'], _state['items'], _state['failed'] = None, [], 0, False
	_state['argv'], _state['mode'], _state['ids'] = None, None, None
	if not _state.get('hold'): _release_lock()

def _plain(value):
	"""Make call arguments picklable. xbmc.Actor objects become tagged tuples."""
	if isinstance(value, (str, int, float, bool)) or value is None: return value
	if isinstance(value, list): return [_plain(v) for v in value]
	if isinstance(value, tuple): return tuple(_plain(v) for v in value)
	if isinstance(value, dict): return {str(k): _plain(v) for k, v in value.items()}
	if type(value).__name__ == 'Actor':
		return ('__actor__', value.getName(), value.getRole(), value.getOrder(), value.getThumbnail())
	raise TypeError('not snapshot safe: %r' % type(value))

def _restore(value):
	if isinstance(value, tuple):
		if len(value) == 5 and value[0] == '__actor__':
			return xbmc.Actor(name=value[1], role=value[2], order=value[3], thumbnail=value[4])
		return tuple(_restore(v) for v in value)
	if isinstance(value, list): return [_restore(v) for v in value]
	if isinstance(value, dict): return {k: _restore(v) for k, v in value.items()}
	return value

class Recorder(object):
	"""Wraps a ListItem (or its info tag) and notes every setter call it forwards."""
	__slots__ = ('_real', '_ops')

	def __init__(self, real, ops):
		object.__setattr__(self, '_real', real)
		object.__setattr__(self, '_ops', ops)

	def __getattr__(self, name):
		attr = getattr(self._real, name)
		if not callable(attr): return attr
		if name in _TAG_GETTERS:
			def tag_getter(*args, **kwargs):
				tag = attr(*args, **kwargs)
				sub = []
				try: self._ops.append((name, _plain(args), _plain(kwargs), sub))
				except Exception: _state['failed'] = True
				return Recorder(tag, sub)
			return tag_getter
		if name.startswith('set') or name.startswith('add'):
			def setter(*args, **kwargs):
				result = attr(*args, **kwargs)
				try: self._ops.append((name, _plain(args), _plain(kwargs)))
				except Exception: _state['failed'] = True
				return result
			return setter
		return attr

def unwrap(listitem):
	return listitem._real if isinstance(listitem, Recorder) else listitem

def new_listitem(offscreen=True):
	real = xbmcgui.ListItem(offscreen=offscreen)
	if not recording(): return real
	ops = [('__new__', offscreen)]
	return Recorder(real, ops)

def record_items(item_list):
	if not recording(): return
	recorded = []
	for url, listitem, is_folder in item_list:
		if not isinstance(listitem, Recorder):
			_state['failed'] = True
			return
		recorded.append((url, listitem._ops, bool(is_folder)))
		try:
			ident = _url_item_id(url)
			if ident and _state['ids'] is not None: _state['ids'].add(ident)
		except Exception: pass
	_state['ops'].append(('items', recorded))
	_state['items'] += len(recorded)

def record_content(content):
	if recording(): _state['ops'].append(('content', content))

def record_category(label):
	if recording(): _state['ops'].append(('category', label))

def record_sort_method(method, label_mask):
	if recording(): _state['ops'].append(('sort', method, label_mask))

def record_end(update_listing, cache_to_disc):
	if not recording(): return
	_state['ops'].append(('end', bool(update_listing), bool(cache_to_disc)))
	key, ops, count = _state['key'], _state['ops'], _state['items']
	if count > 0:
		ids = sorted(_state.get('ids') or ())
		data = {'format': _FORMAT, 'key': key, 'generation': current_generation(), 'time': time.time(),
				'built': _state.get('started') or time.time(), 'version': _addon_version(), 'ops': ops,
				'argv': _state.get('argv'), 'mode': _state.get('mode'), 'ids': ids}
		try:
			payload = pickle.dumps(data, protocol=2)
			path = _path(key)
			tmp = '%s.%s.tmp' % (path, os.getpid())
			with open(tmp, 'wb') as handle: handle.write(payload)
			os.replace(tmp, path)
			_write_ids(key, _state.get('mode'), ids)
			_clear_dirty(key, data['built'])
			_clear_stale(key)
		except Exception as error:
			_log('store failed: %s' % error)
	else:
		# Now empty (the last next episode watched): the old list must not be replayed again.
		for path in (_path(key), _ids_path(key)):
			try: os.remove(path)
			except Exception: pass
		_clear_dirty(key, _state.get('started') or time.time())
		_clear_stale(key)
	# Stored first, released second: a sibling waiting for its turn then replays this snapshot.
	abandon()

# ------------------------------------------------------------------ replay

def _load(key):
	"""Returns (data, fresh). data is None when there is nothing usable at all."""
	path = _path(key)
	try:
		if not os.path.isfile(path): return None, False
		with open(path, 'rb') as handle: data = pickle.load(handle)
	except Exception:
		try: os.remove(path)
		except Exception: pass
		return None, False
	if not isinstance(data, dict) or data.get('format') != _FORMAT or data.get('key') != key: return None, False
	if data.get('version') != _addon_version(): return None, False
	age = time.time() - float(data.get('time', 0))
	if age > _STALE_MAX_AGE_SEC: return None, False
	fresh = data.get('generation') == current_generation() and age <= ttl_seconds(data.get('mode'))
	if fresh:
		dirty_at = _dirty_time(key)
		# A change that landed after this build started (a build that began before the change
		# and finished after it carries the old data).
		if dirty_at and dirty_at >= float(data.get('built') or data.get('time') or 0): fresh = False
	return data, fresh

def _build(ops):
	offscreen = True
	if ops and ops[0][0] == '__new__': offscreen = bool(ops[0][1])
	listitem = xbmcgui.ListItem(offscreen=offscreen)
	_apply(listitem, ops)
	return listitem

def _apply(target, ops):
	for op in ops:
		name = op[0]
		if name == '__new__': continue
		if name in _TAG_GETTERS:
			tag = getattr(target, name)(*_restore(op[1]), **_restore(op[2]))
			_apply(tag, op[3])
			continue
		try: getattr(target, name)(*_restore(op[1]), **_restore(op[2]))
		except Exception: pass

def replay(handle, key, allow_stale=False):
	"""Send a stored listing to Kodi. Returns 'fresh', 'stale' or False (nothing to replay)."""
	data, fresh = _load(key)
	if not data: return False
	if not fresh:
		if not allow_stale: return False
		_mark_stale(key)
	sort_methods = {'episodes': 24, 'files': 5, 'label': 2, 'none': 0}
	try:
		for op in data['ops']:
			kind = op[0]
			if kind == 'items':
				xbmcplugin.addDirectoryItems(handle, [(url, _build(ops), folder) for url, ops, folder in op[1]])
			elif kind == 'content': xbmcplugin.setContent(handle, op[1])
			elif kind == 'category': xbmcplugin.setPluginCategory(handle, op[1])
			elif kind == 'sort': xbmcplugin.addSortMethod(handle, sort_methods.get(op[1], 0), labelMask=op[2])
			elif kind == 'end': xbmcplugin.endOfDirectory(handle, updateListing=op[1], cacheToDisc=op[2])
	except Exception as error:
		_log('replay failed, rebuilding: %s' % error)
		try: os.remove(_path(key))
		except Exception: pass
		return False
	return 'fresh' if fresh else 'stale'

def try_replay(argv, mode, params):
	"""Entry point for the router: True when the request was answered from a snapshot."""
	try:
		if not is_widget_request(argv) or not eligible(mode, params): return False
		key = make_key(argv)
		handle = int(argv[1])
		if mode in WATCH_MODES and not _playback_busy(): allow_stale = user_inside_addon()
		else: allow_stale = _stale_replay_allowed() or user_inside_addon()
		outcome = replay(handle, key, allow_stale=allow_stale)
		if outcome == 'stale':
			# The flag alone refreshes nothing: a watched mark made in the credits ran its only
			# check while the video still played. Outside playback, this replay arms the check.
			try: playing = xbmc.Player().isPlayingVideo()
			except Exception: playing = False
			if not playing: schedule_refresh_check()
		if outcome:
			_log('replayed %s%s' % (mode, '' if outcome == 'fresh' else ' (stale, refresh follows)'))
			return True
		data, fresh = _load(key)
		turn = _wait_for_rebuild_turn(key, data is not None)
		if turn in ('fresh', 'stale'):
			outcome = replay(handle, key, allow_stale=True)
			if outcome:
				_log('replayed %s after waiting (%s)' % (mode, 'a sibling rebuilt it' if outcome == 'fresh' else 'stale, refresh follows'))
				return True
		begin(key, argv, mode)
		if turn == 'locked': _state['locked'] = True
	except Exception as error:
		_log('skipped: %s' % error)
		abandon()
	return False

def clear_all():
	"""Remove stored snapshots (cache clearing)."""
	try:
		folder = _cache_dir()
		for name in os.listdir(folder):
			if name.endswith('.pkl') or name.endswith(_STALE_MARK) or name.endswith(_IDS_SUFFIX) \
					or name.endswith(_DIRTY_SUFFIX) or name == _REBUILD_LOCK:
				try: os.remove(os.path.join(folder, name))
				except Exception: pass
	except Exception: pass
	invalidate('cleared')
