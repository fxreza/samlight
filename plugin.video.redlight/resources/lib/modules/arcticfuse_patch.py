# -*- coding: utf-8 -*-
"""Voter counts on the Arctic Fuse 3 ratings line, kept applied by Red Light.

After the score of IMDb, Letterboxd, Trakt and Rotten Tomatoes audience the skin shows how many
people voted (24.5K, 170K), smaller and faded so the score reads first. The short counts come from
TMDb Helper through tmdbhelper_patch (short_<name>_votes).

Skin updates replace its files, so the change is checked at every Kodi start and after every
Arctic Fuse 3 install or update, and written again when it is missing; the skin is then reloaded.
Every piece only goes in where the exact stock text it expects is found. If the skin changed any
of it, nothing is written and the skin keeps working as shipped.
"""
import os

SKIN_ID = 'skin.arctic.fuse.3'
INFO_FILE = ('1080i', 'Includes_Info.xml')
MARKER = 'Info_Meta_Object_Votes'

VOTES_INCLUDE = '''
    <!-- Voter count after a rating's score: smaller and faded, so the score reads first. votes is the infolabel of the count -->
    <include name="Info_Meta_Object_Votes">
        <param name="suffix" />
        <definition>
            <!-- Pulls the count closer to its score: the line's item gap (12) applies twice around this spacer -->
            <control type="group">
                <visible>$PARAM[visible] + !String.IsEmpty($PARAM[votes])</visible>
                <width>-16</width>
            </control>
            <control type="label">
                <top>3</top>
                <aligny>center</aligny>
                <label>$INFO[$PARAM[votes],,$PARAM[suffix]]</label>
                <textcolor>$PARAM[colordiffuse]_30</textcolor>
                <font>font_tiny</font>
                <visible>$PARAM[visible] + !String.IsEmpty($PARAM[votes])</visible>
                <width max="200">auto</width>
                <textoffsetx>0</textoffsetx>
                <texturefocus />
                <texturenofocus />
            </control>
            <!-- Keeps the space after the count as it was (the label used to pad 10 on its right) -->
            <control type="group">
                <visible>$PARAM[visible] + !String.IsEmpty($PARAM[votes])</visible>
                <width>-2</width>
            </control>
        </definition>
    </include>
'''

# (rating include, TMDb Helper property for its short count, text after the count)
VOTED_RATINGS = (
    ('RottenTomatoes_UserMeter', 'Popcorn', '+'),  # MDbList gives audience counts as tiers: 2.5K means 2,500 or more
    ('Trakt_Rating', 'Trakt', ''),
    ('IMDb_Rating', 'IMDb', ''),
    ('Letterboxd_Rating', 'Letterboxd', ''),
)

OBJECT_START = '    <include name="Info_Meta_Object">\n'
OBJECT_END = '\n    </include>\n'
PARAMS_STOCK = '        <param name="max_width">680</param>\n        <definition>\n'
PARAMS_NEW = ('        <param name="max_width">680</param>\n'
    '        <param name="has_votes">false</param>\n'
    '        <param name="votes_suffix" />\n'
    '        <definition>\n')
LABEL_END_STOCK = ('                <texturefocus />\n                <texturenofocus />\n            </control>\n'
    '            <control type="group">\n')
LABEL_END_NEW = ('                <texturefocus />\n                <texturenofocus />\n            </control>\n'
    '            <include content="Info_Meta_Object_Votes" condition="$PARAM[has_votes]">\n'
    '                <param name="votes">$PARAM[votes]</param>\n'
    '                <param name="suffix">$PARAM[votes_suffix]</param>\n'
    '                <param name="visible">$PARAM[visible]</param>\n'
    '                <param name="colordiffuse">$PARAM[colordiffuse]</param>\n'
    '            </include>\n'
    '            <control type="group">\n')
RATING_PARAM_STOCK = '            <param name="colordiffuse">$PARAM[colordiffuse]</param>\n'


def patch_info_text(text):
    """Return (new_text, status). status is 'patched', 'already' or 'not_found: <piece>'."""
    if MARKER in text: return text, 'already'
    start = text.find(OBJECT_START)
    if start < 0: return text, 'not_found: Info_Meta_Object'
    end = text.find(OBJECT_END, start)
    if end < 0: return text, 'not_found: Info_Meta_Object end'
    end += len(OBJECT_END)
    block = text[start:end]
    if block.count(PARAMS_STOCK) != 1: return text, 'not_found: Info_Meta_Object params'
    if block.count(LABEL_END_STOCK) != 1: return text, 'not_found: Info_Meta_Object label'
    block = block.replace(PARAMS_STOCK, PARAMS_NEW).replace(LABEL_END_STOCK, LABEL_END_NEW)
    text = text[:start] + block + VOTES_INCLUDE + text[end:]
    for include, prop, suffix in VOTED_RATINGS:
        head = '    <include name="Info_Meta_Ratings_%s">\n' % include
        i_start = text.find(head)
        if i_start < 0: return text, 'not_found: %s' % include
        i_end = text.find('\n    </include>\n', i_start)
        if i_end < 0: return text, 'not_found: %s end' % include
        item = text[i_start:i_end]
        if item.count(RATING_PARAM_STOCK) != 1: return text, 'not_found: %s colordiffuse' % include
        extra = ('            <param name="has_votes">true</param>\n'
            '            <param name="votes">$PARAM[source]($PARAM[source_prefix]Short_%s_Votes)</param>\n' % prop)
        if suffix: extra += '            <param name="votes_suffix">%s</param>\n' % suffix
        text = text[:i_start] + item.replace(RATING_PARAM_STOCK, RATING_PARAM_STOCK + extra) + text[i_end:]
    return text, 'patched'


def skin_path():
    import xbmc, xbmcaddon
    if not xbmc.getCondVisibility('System.HasAddon(%s)' % SKIN_ID): return None
    try: return xbmcaddon.Addon(SKIN_ID).getAddonInfo('path')
    except Exception: return None


def apply_arcticfuse_patches(addon_path=None, logger=None, reload_skin=True):
    """Apply the voter count change to Arctic Fuse 3 at addon_path (found through Kodi when not given)."""
    from modules.tmdbhelper_patch import patch_file
    if logger is None: from modules.kodi_utils import logger
    in_kodi = addon_path is None
    if in_kodi:
        from modules.kodi_utils import translate_path
        addon_path = skin_path()
        if not addon_path: return
        addon_path = translate_path(addon_path)
    status = patch_file(os.path.join(addon_path, *INFO_FILE), patch_info_text)
    if status == 'already': return
    if status != 'patched': return logger('Red Light', 'Arctic Fuse patch: voter counts not applied (%s)' % status)
    logger('Red Light', 'Arctic Fuse patch: voter counts on the ratings line applied')
    if in_kodi and reload_skin:
        import xbmc
        if xbmc.getSkinDir() == SKIN_ID: xbmc.executebuiltin('ReloadSkin()')
