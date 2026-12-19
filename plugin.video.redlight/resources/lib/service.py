# -*- coding: utf-8 -*-
from xbmc import Monitor
import os
import json
from time import time
from threading import Thread
from caches.settings_cache import get_setting, sync_settings
from modules import kodi_utils

pause_services_prop = 'redlight.pause_services'
watched_sync_wake_prop = 'redlight.watched_sync_wake'
current_skin_prop = 'redlight.current_skin'

def _start_daemon(target):
	Thread(target=target, daemon=True).start()

class SetAddonConstants:
	def run(self):
		kodi_utils.logger('Red Light', 'SetAddonConstants Service Starting')
		import random
		new_version = kodi_utils.addon_info('version')
		prev_version = kodi_utils.get_property('redlight.addon_version')
		if prev_version and prev_version != new_version:
			try:
				from caches.settings_cache import clear_settings_boot_state
				clear_settings_boot_state(clear_deferred=True)
			except: pass
			kodi_utils.clear_addon_xml_sync_version()
			kodi_utils.logger('Red Light', 'SetAddonConstants - version %s -> %s' % (prev_version, new_version))
		icon_choice = get_setting('addon_icon_choice', 'resources/media/addon_icons/icon.png')
		addon_path = kodi_utils.addon_info('path')
		icon_path = kodi_utils.translate_path(os.path.join(addon_path, icon_choice))
		icon_mini = os.path.join(addon_path, 'resources', 'media', 'addon_icons', 'minis', os.path.basename(icon_path))
		addon_items = [
			('redlight.playback_key', str(random.randint(1000, 10000))),
			('redlight.addon_version', new_version),
			('redlight.addon_path', addon_path),
			('redlight.addon_profile', kodi_utils.translate_path(kodi_utils.addon_info('profile'))),
			('redlight.addon_icon', icon_path),
			('redlight.addon_icon_mini', icon_mini),
			('redlight.addon_fanart', kodi_utils.addon_fanart())
					]
		for item in addon_items: kodi_utils.set_property(*item)
		kodi_utils.clear_property('redlight.widgets_refresh_scheduled')
		kodi_utils.clear_property('redlight.language_invoker_ready')
		kodi_utils.clear_property('redlight.addon_xml_applied')
		kodi_utils.clear_property(kodi_utils.SHUTTING_DOWN_PROP)
		kodi_utils.reset_boot_sync_gate()
		try:
			from modules.utils import _prune_qr_cache
			_prune_qr_cache(kodi_utils.translate_path(kodi_utils.addon_info('profile')))
		except: pass
		return kodi_utils.logger('Red Light', 'SetAddonConstants Service Finished')

class DatabaseMaintenance:
	def run(self):
		kodi_utils.logger('Red Light', 'DatabaseMaintenance Service Starting')
		from caches.base_cache import check_databases_integrity
		check_databases_integrity(silent=True)
		return kodi_utils.logger('Red Light', 'DatabaseMaintenance Service Finished')

class SyncSettings:
	def run(self):
		kodi_utils.logger('Red Light', 'SyncSettings Service Starting')
		from caches.settings_cache import sync_settings, settings_sync_needed
		if not settings_sync_needed():
			return kodi_utils.logger('Red Light', 'SyncSettings Service Skipped')
		sync_settings({'load_properties': False})
		return kodi_utils.logger('Red Light', 'SyncSettings Service Finished')

class BootstrapSettings:
	def run(self, monitor):
		from caches.settings_cache import (
			bootstrap_settings_needed, bootstrap_settings_properties,
			refresh_widgets_after_db_migration, run_deferred_setup_background_if_needed,
			service_bootstrap_needed, widgets_refresh_after_migration_needed, _properties_loaded,
		)
		if not service_bootstrap_needed():
			return
		kodi_utils.logger('Red Light', 'BootstrapSettings Service Starting')
		try:
			from modules.sources import clear_orphan_nextep_play_stash
			clear_orphan_nextep_play_stash()
		except:
			pass
		if bootstrap_settings_needed() and not _properties_loaded():
			monitor.waitForAbort(2)
		if kodi_utils.service_shutting_down(monitor): return
		try:
			if bootstrap_settings_needed():
				bootstrap_settings_properties()
			if not kodi_utils.service_shutting_down(monitor) and widgets_refresh_after_migration_needed():
				refresh_widgets_after_db_migration()
			run_deferred_setup_background_if_needed()
		except Exception as e:
			kodi_utils.logger('BootstrapSettings', str(e))
		return kodi_utils.logger('Red Light', 'BootstrapSettings Service Finished')

_custom_windows_thread_started = False

def start_custom_windows_prepare(monitor):
	global _custom_windows_thread_started
	if _custom_windows_thread_started: return
	_custom_windows_thread_started = True
	_start_daemon(lambda: CustomWindowsPrepare().run(monitor))

def run_deferred_service_setup():
	global _custom_windows_thread_started
	kodi_utils.logger('Red Light', 'Deferred Service Setup Starting')
	try:
		from windows.base_window import ExtrasUtils
		ExtrasUtils().run()
	except Exception as e: kodi_utils.logger('DeferredServiceSetup', 'ExtrasUtils: %s' % e)
	return kodi_utils.logger('Red Light', 'Deferred Service Setup Finished')

class CustomWindowsPrepare:
	def run(self, monitor):
		kodi_utils.logger('Red Light', 'CustomWindowsPrepare Service Starting')
		from windows.base_window import FontUtils
		player = kodi_utils.kodi_player()
		wait_for_abort, is_playing = monitor.waitForAbort, player.isPlayingVideo
		kodi_utils.clear_property(current_skin_prop)
		font_utils = FontUtils()
		while not monitor.abortRequested():
			font_utils.execute_custom_fonts()
			wait_for_abort(20)
		try: del player
		except: pass
		return kodi_utils.logger('Red Light', 'CustomWindowsPrepare Service Finished')

class WidgetRefresher:
	def run(self, monitor):
		kodi_utils.logger('Red Light', 'WidgetRefresher Service Starting')
		from time import time
		player = kodi_utils.kodi_player()
		wait_for_abort, self.is_playing = monitor.waitForAbort, player.isPlayingVideo
		wait_for_abort(10)
		self.set_next_refresh(time())
		while not monitor.abortRequested():
			try:
				wait_for_abort(10)
				if kodi_utils.service_shutting_down(monitor): continue
				offset = int(get_setting('redlight.widget_refresh_timer', '60'))
				if offset != self.offset:
					self.set_next_refresh(time())
					continue
				if self.condition_check(): continue
				if self.next_refresh < time():
					kodi_utils.logger('Red Light', 'WidgetRefresher Service - Widgets Refreshed')
					kodi_utils.refresh_widgets()
					self.set_next_refresh(time())
			except: pass
		try: del player
		except: pass
		return kodi_utils.logger('Red Light', 'WidgetRefresher Service Finished')

	# The periodic refresh rebuilds every widget: never while someone is using the remote, nor in
	# the minutes after a playback (it used to fire ten seconds after every long video stopped,
	# rebuilding all of Home right when the user came back to it).
	idle_needed = 90
	after_playback = 300

	def condition_check(self):
		if not self.external(): return True
		from time import time
		if self.is_playing():
			self.last_playing = time()
			return True
		if time() - getattr(self, 'last_playing', 0) < self.after_playback: return True
		try:
			from xbmc import getGlobalIdleTime
			if getGlobalIdleTime() < self.idle_needed: return True
		except Exception: pass
		if self.next_refresh == None or kodi_utils.get_property(pause_services_prop) == 'true': return True
		if kodi_utils.get_property('redlight.window_loaded') == 'true': return True 
		try:
			window_stack = json.loads(kodi_utils.get_property('redlight.window_stack'))
			if window_stack or window_stack == []: return True
		except: pass
		return False

	def set_next_refresh(self, _time):
		self.offset = int(get_setting('redlight.widget_refresh_timer', '60'))
		if self.offset: self.next_refresh = _time + (self.offset*60)
		else: self.next_refresh = None

	def external(self):
		return 'plugin' not in kodi_utils.get_infolabel('Container.PluginName')

class AutoStart:
	def run(self, monitor):
		kodi_utils.logger('Red Light', 'AutoStart Service Starting')
		from modules.settings import auto_start_redlight
		if auto_start_redlight() and not kodi_utils.service_shutting_down(monitor):
			try:
				from caches.settings_cache import ensure_settings_properties_loaded
				ensure_settings_properties_loaded()
			except Exception as e:
				kodi_utils.logger('AutoStart', 'bootstrap: %s' % e)
			kodi_utils.run_addon()
		return kodi_utils.logger('Red Light', 'AutoStart Service Finished')

class ServiceExpiryAlerts:
	def run(self, monitor):
		kodi_utils.logger('Red Light', 'ServiceExpiryAlerts Service Starting')
		from modules.service_expiry import run_expiry_alerts
		monitor.waitForAbort(60)
		if not monitor.abortRequested() and not kodi_utils.service_shutting_down(monitor):
			try: run_expiry_alerts()
			except Exception as e: kodi_utils.logger('ServiceExpiryAlerts', str(e))
		return kodi_utils.logger('Red Light', 'ServiceExpiryAlerts Service Finished')

class TMDbListSyncMonitor:
	def run(self, monitor):
		kodi_utils.logger('Red Light', 'TMDbListSyncMonitor Service Starting')
		from modules.settings import tmdb_list_sync_enabled, tmdb_list_sync_hours, tmdb_list_poll_minutes, tmdblist_user_active
		player = kodi_utils.kodi_player()
		wait_for_abort, is_playing = monitor.waitForAbort, player.isPlayingVideo
		# Well clear of the boot storm: this one talks to TMDb and writes to local lists.
		wait_for_abort(240)
		while not monitor.abortRequested():
			while is_playing() or kodi_utils.get_property(pause_services_prop) == 'true': wait_for_abort(10)
			wait_time = max(60, tmdb_list_poll_minutes() * 60)
			try:
				if tmdb_list_sync_enabled() and tmdblist_user_active() and not kodi_utils.service_shutting_down(monitor):
					from indexers.tmdb_lists import tmdb_sync_lists, tmdb_poll_lists
					if _tmdb_sync_due(tmdb_list_sync_hours()):
						# The safety net. Compares actual contents rather than trusting a
						# timestamp, so a marker that stops moving cannot silently freeze
						# the sync the way MDBList's did.
						status = tmdb_sync_lists(silent=True)
						if status == 'success':
							from caches.settings_cache import set_setting
							set_setting('tmdb.list_sync_last_run', str(int(time())))
						kodi_utils.logger('Red Light', 'TMDb List Full Sync %s' % status)
					else:
						# One small request. Does nothing at all unless a list actually moved.
						tmdb_poll_lists()
			except Exception as e: kodi_utils.logger('Red Light', 'TMDb List Sync Failed: %s' % str(e))
			wait_for_abort(wait_time)
		try: del player
		except: pass
		return kodi_utils.logger('Red Light', 'TMDbListSyncMonitor Service Finished')

def _tmdb_sync_due(interval_hours):
	from caches.settings_cache import get_setting
	last = get_setting('redlight.tmdb.list_sync_last_run', 'empty_setting')
	if last in (None, '', 'empty_setting'): return True
	try: return (time() - int(last)) >= (interval_hours * 3600)
	except: return True

class CloudBackupMonitor:
	# Seconds without any remote or keyboard input before a due backup may start.
	idle_needed = 600

	def run(self, monitor):
		kodi_utils.logger('Red Light', 'CloudBackupMonitor Service Starting')
		from xbmc import getGlobalIdleTime
		from modules.cloud_backup import backup_due, run_backup
		player = kodi_utils.kodi_player()
		wait_for_abort, is_playing = monitor.waitForAbort, player.isPlayingVideo
		# Last of the daemons to start: keeps a multi-megabyte upload clear of the boot
		# storm, and gives wifi time to associate on a cold start.
		wait_for_abort(180)
		while not monitor.abortRequested():
			try:
				if backup_due() and not kodi_utils.service_shutting_down(monitor):
					# Once a day, but only while nobody is using Kodi: never during or right
					# after playback, and never while browsing, so it cannot slow the menus.
					if is_playing() or getGlobalIdleTime() < self.idle_needed:
						wait_for_abort(60)
						continue
					status, message = run_backup(silent=True)
					kodi_utils.logger('Red Light', 'Cloud Backup %s - %s' % (status, message))
			except Exception as e: kodi_utils.logger('Red Light', 'Cloud Backup Failed: %s' % str(e))
			# Tick often, but the stored last_run decides when work actually happens - so a
			# device that was unplugged for days catches up instead of missing those days.
			wait_for_abort(1800)
		try: del player
		except: pass
		return kodi_utils.logger('Red Light', 'CloudBackupMonitor Service Finished')

class WatchedSyncMonitor:
	# Seconds after playback stops before a check for other devices' changes.
	after_playback = 10
	# This device's own changes go sooner: at least this many seconds after the stop (the
	# watched mark and resume point are written within about one), and only once the
	# widget update that follows a stop has finished, so the two never compete for the
	# CPU (on a Fire TV that update takes a few seconds). Never later than send_wait_max.
	send_after_playback = 2
	send_wait_max = 15
	# Seconds after Kodi starts before the first check: the start-up load is done in
	# about 30.
	start_delay = 45
	# Seconds after a wake before the check, so wifi can reconnect first.
	wake_delay = 5
	# The remote untouched this long and then pressed: someone just sat down, maybe after
	# watching on another device. Check at once, then every burst_every seconds for
	# burst_seconds, so a change still on its way from the other device lands too.
	quiet_seconds = 60
	burst_seconds = 120
	burst_every = 5
	# A start, wake or remote check is skipped when a check ran this recently.
	repull_seconds = 10
	step = 2
	# A step that takes this long means the device was asleep: a Fire TV suspends Kodi
	# without always sending a wake notice.
	sleep_gap = 120

	def run(self, monitor):
		kodi_utils.logger('Red Light', 'WatchedSyncMonitor Service Starting')
		from xbmc import getGlobalIdleTime
		from modules import watched_sync, widget_snapshot
		player = kodi_utils.kodi_player()
		wait_for_abort, is_playing = monitor.waitForAbort, player.isPlayingVideo
		wait_for_abort(self.start_delay)
		last_playing, burst_until, previous_idle = 0, 0, 0
		# Someone who just started or woke the device is about to look at the lists, so
		# both check straight away instead of waiting for the next minute.
		pull_reason = 'startup'
		while not monitor.abortRequested():
			try:
				now = time()
				try: idle = getGlobalIdleTime()
				except Exception: idle = 0
				if previous_idle >= self.quiet_seconds and idle < previous_idle:
					# The first key press after a quiet spell (the TV left on Home included).
					pull_reason, burst_until = 'remote', now + self.burst_seconds
				previous_idle = idle
				if is_playing():
					last_playing = now
				elif kodi_utils.get_property(pause_services_prop) != 'true' and not kodi_utils.service_shutting_down(monitor) \
						and now - last_playing >= self.send_after_playback and watched_sync.enabled():
					since_playing = now - last_playing
					checks_allowed = since_playing >= self.after_playback
					reason = None
					if pull_reason and checks_allowed:
						# Asked for by the user's own action: not held back by an earlier failure.
						if now - watched_sync.last_check() >= self.repull_seconds: reason = pull_reason
						pull_reason = None
					if not reason:
						reason = watched_sync.sync_due(now, self.burst_every if now < burst_until else watched_sync.CHECK_SECONDS)
						if reason and reason != 'pending' and not checks_allowed: reason = None
						if reason == 'pending' and since_playing < self.send_wait_max and widget_snapshot.rebuild_running(): reason = None
					if reason:
						status, message = watched_sync.run_sync(silent=True, reason=reason)
						if status != 'unchanged': kodi_utils.logger('Red Light', 'Watched Sync %s - %s' % (status, message))
			except Exception as e: kodi_utils.logger('Red Light', 'Watched Sync Failed: %s' % str(e))
			started = time()
			if wait_for_abort(self.step): break
			if kodi_utils.get_property(watched_sync_wake_prop) or time() - started > self.sleep_gap:
				kodi_utils.clear_property(watched_sync_wake_prop)
				pull_reason, burst_until = 'wake', time() + self.burst_seconds
				wait_for_abort(self.wake_delay)
		try: del player
		except: pass
		return kodi_utils.logger('Red Light', 'WatchedSyncMonitor Service Finished')

class CloudTempMonitor:
	"""Removes what playback stored in TorBox / Premiumize in 24-hour mode (modules.cloud_temp)."""
	start_delay = 150
	interval = 3600
	tick = 60
	# A tick that takes this long means the device was asleep: sweep soon after the wake.
	sleep_gap = 180

	def run(self, monitor):
		kodi_utils.logger('Red Light', 'CloudTempMonitor Service Starting')
		from modules import cloud_temp
		player = kodi_utils.kodi_player()
		wait_for_abort, is_playing = monitor.waitForAbort, player.isPlayingVideo
		try: cloud_temp.apply_default_once()
		except Exception as e: kodi_utils.logger('Red Light', 'Cloud 24h default: %s' % str(e))
		wait_for_abort(self.start_delay)
		last_run = 0
		while not monitor.abortRequested():
			try:
				# Never during playback: a TorBox link dies with its torrent.
				if time() - last_run >= self.interval and not is_playing() and not kodi_utils.service_shutting_down(monitor) \
						and kodi_utils.get_property(pause_services_prop) != 'true':
					last_run = time()
					if cloud_temp.has_work():
						removed = cloud_temp.sweep()
						if removed: kodi_utils.logger('Red Light', 'Cloud 24h: removed %s item(s)' % removed)
			except Exception as e: kodi_utils.logger('Red Light', 'Cloud 24h Failed: %s' % str(e))
			started = time()
			if wait_for_abort(self.tick): break
			if time() - started > self.sleep_gap: last_run = 0
		try: del player
		except: pass
		return kodi_utils.logger('Red Light', 'CloudTempMonitor Service Finished')

def _apply_tmdbhelper_patches():
	try:
		from modules.tmdbhelper_patch import apply_tmdbhelper_patches
		apply_tmdbhelper_patches()
	except Exception as e: kodi_utils.logger('TMDbHelperPatch', str(e))

def _apply_arcticfuse_patches():
	try:
		from modules.arcticfuse_patch import apply_arcticfuse_patches
		apply_arcticfuse_patches()
	except Exception as e: kodi_utils.logger('ArcticFusePatch', str(e))

class AddonXMLCheck:
	def run(self):
		kodi_utils.logger('Red Light', 'AddonXMLCheck Service Starting')
		try: kodi_utils.reuse_language_invoker_check()
		except Exception as e: kodi_utils.logger('AddonXMLCheck', str(e))
		return kodi_utils.logger('Red Light', 'AddonXMLCheck Service Finished')

class RedLightMonitor(Monitor):
	def __init__ (self):
		Monitor.__init__(self)
		self.startServices()

	def startServices(self):
		# Seen by plugin calls that start in the same seconds: the service owns the settings sync.
		kodi_utils.set_property('redlight.service_started', str(time()))
		try: SetAddonConstants().run()
		except Exception as e: kodi_utils.logger('SetAddonConstants', str(e))
		try: DatabaseMaintenance().run()
		except Exception as e: kodi_utils.logger('DatabaseMaintenance', str(e))
		try: SyncSettings().run()
		except Exception as e: kodi_utils.logger('SyncSettings', str(e))
		try: AddonXMLCheck().run()
		except Exception as e: kodi_utils.logger('AddonXMLCheck', str(e))
		_apply_tmdbhelper_patches()
		_apply_arcticfuse_patches()
		try:
			from caches.settings_cache import service_bootstrap_needed
			if service_bootstrap_needed():
				_start_daemon(lambda: BootstrapSettings().run(self))
		except Exception as e: kodi_utils.logger('BootstrapSettings', str(e))
		start_custom_windows_prepare(self)
		# TMDb is the only background sync. Trakt, Simkl, MDBList and PunchPlay no longer
		# run on a timer: they woke up together after every playback and slowed the menus.
		_start_daemon(lambda: WidgetRefresher().run(self))
		try: AutoStart().run(self)
		except Exception as e: kodi_utils.logger('AutoStart', str(e))
		_start_daemon(lambda: ServiceExpiryAlerts().run(self))
		_start_daemon(lambda: TMDbListSyncMonitor().run(self))
		_start_daemon(lambda: WatchedSyncMonitor().run(self))
		_start_daemon(lambda: CloudBackupMonitor().run(self))
		_start_daemon(lambda: CloudTempMonitor().run(self))

	def onNotification(self, sender, method, data):
		if method in ('GUI.OnScreensaverActivated', 'System.OnSleep'):
			kodi_utils.set_property(pause_services_prop, 'true')
			kodi_utils.logger('OnNotificationActions', 'PAUSING Red Light Services Due to Device Sleep')
		elif method in ('GUI.OnScreensaverDeactivated', 'System.OnWake'):
			kodi_utils.clear_property(pause_services_prop)
			kodi_utils.set_property(watched_sync_wake_prop, 'true')
			kodi_utils.logger('OnNotificationActions', 'UNPAUSING Red Light Services Due to Device Awake')
		elif method in ('Addon.OnInstalled', 'Addon.OnEnabled'):
			# A TMDb Helper or Arctic Fuse 3 install or update replaces its files: put Red Light's fixes back at once.
			try:
				addon_id = json.loads(data).get('id')
				if addon_id == 'plugin.video.themoviedb.helper': _start_daemon(_apply_tmdbhelper_patches)
				elif addon_id == 'skin.arctic.fuse.3': _start_daemon(_apply_arcticfuse_patches)
			except: pass
		elif method in ('Addon.OnDisabled', 'Addon.OnUninstalled'):
			try:
				info = json.loads(data)
				if info.get('id') == 'plugin.video.redlight':
					kodi_utils.prepare_service_shutdown()
					kodi_utils.logger('Red Light', 'Service shutdown - addon disabled for update or uninstall')
			except: pass

if __name__ == '__main__':
	# ----- AM Lite Trakt startup sync patch BEGIN -----
	def wait_for_am_trakt(timeout=120, max_age=180):
		import time
		import xbmc
		import xbmcaddon

		if not xbmc.getCondVisibility('System.HasAddon(script.module.acctmgr)'):
			return False

		waited = 0
		while waited < timeout:
			try:
				am = xbmcaddon.Addon('script.module.acctmgr')
				ready = am.getSetting('am_trakt_ready')
				last_prepare = am.getSetting('am_last_prepare')
				if ready == 'true' and last_prepare:
					age = int(time.time()) - int(last_prepare)
					if 0 <= age <= max_age:
						return True
			except Exception:
				pass
			xbmc.sleep(1000)
			waited += 1
		return False

	def _am_trakt_startup():
		try:
			wait_for_am_trakt()
		except Exception:
			pass

	Thread(target=_am_trakt_startup, daemon=True).start()
	# ----- AM Lite Trakt startup sync patch END -----
	kodi_utils.logger('Red Light', 'Main Monitor Service Starting')
	RedLightMonitor().waitForAbort()
	kodi_utils.logger('Red Light', 'Main Monitor Service Finished')